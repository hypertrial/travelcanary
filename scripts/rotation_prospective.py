"""Freeze the prospective protocol and provide fail-closed eligibility and inference helpers.

This is not an end-to-end confirmation analysis. Receipt attestations and the
upstream extraction and review gates must be independently checked by humans.
"""

import argparse
import calendar
import hashlib
import json
import os
import random
from collections import defaultdict
from datetime import UTC, date, datetime
from pathlib import Path

from scripts.rotation_bootstrap import percentile

ROOT = Path(__file__).resolve().parents[1]
PROTOCOL = ROOT / "docs/rotation-confirmation.md"
SEED = 20261222
DRAWS = 20000
MONTHS = tuple(f"{y:04d}-{m:02d}" for y, m in [(2026, 11), (2026, 12)] + [(2027, m) for m in range(1, 11)])


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def freeze(output):
    """Record protocol and helper hashes once, without reading future outcomes."""
    output = Path(output).resolve()
    if output.is_relative_to(ROOT):
        raise ValueError("private directory outside repository required")
    output.mkdir(mode=0o700, parents=True, exist_ok=True)
    if output.stat().st_mode & 0o077:
        raise ValueError("private directory required")
    lock = {
        "protocol_sha256": digest(PROTOCOL),
        "helper_sha256": digest(Path(__file__)),
        "percentile_helper_sha256": digest(ROOT / "scripts/rotation_bootstrap.py"),
        "locked_at_utc": datetime.now(UTC).isoformat(),
        "first_twelve_months": MONTHS,
        "note": "Local timestamp and hash do not independently prove prior registration or blindness.",
    }
    with (output / "protocol-lock.json").open("x") as f:
        json.dump(lock, f, indent=2)
        f.write("\n")
    return lock


def verify_lock(lock):
    if lock.get("protocol_sha256") != digest(PROTOCOL) or lock.get("helper_sha256") != digest(Path(__file__)):
        raise ValueError("protocol or helper differs from lock")
    if lock.get("percentile_helper_sha256") != digest(ROOT / "scripts/rotation_bootstrap.py"):
        raise ValueError("percentile helper differs from lock")
    if tuple(lock.get("first_twelve_months", ())) != MONTHS:
        raise ValueError("locked months differ")


def eligibility(lock, receipts):
    """Validate blind metadata; never claim confirmation while 2027 schema is unsupported.

    Receipts are independently audited metadata, not proof that data were unseen.
    Each must attest original release, complete calendar dates and unseen status.
    """
    verify_lock(lock)
    if len(receipts) != 12 or tuple(r.get("month") for r in receipts) != MONTHS:
        raise ValueError("exactly the first 12 consecutive prospective months required")
    for r in receipts:
        year, month = map(int, r["month"].split("-"))
        expected = {
            date(year, month, day).isoformat() for day in range(1, calendar.monthrange(year, month)[1] + 1)
        }
        if set(r.get("dates", [])) != expected or len(r.get("dates", [])) != len(expected):
            raise ValueError("incomplete or duplicate calendar coverage")
        if any(
            r.get(key) is not True for key in ("original_release", "previously_unseen", "receipt_verified")
        ):
            raise ValueError("unverified source edition or blindness")
        if (
            not isinstance(r.get("sha256"), str)
            or len(r["sha256"]) != 64
            or any(c not in "0123456789abcdef" for c in r["sha256"])
        ):
            raise ValueError("invalid source digest")
    if len({r["sha256"] for r in receipts}) != 12:
        raise ValueError("duplicate source editions")
    return {
        "eligible": False,
        "reason": "2027 six-cause CSV/PDF layouts and end-to-end evidence are not reviewed and supported",
    }


def simultaneous_intervals(rows, draws=DRAWS, seed=SEED):
    """Jointly resample dates within month; rows contain three (numerator, denominator) pairs.

    For a paired difference the numerator is scenario minus observed counts; the
    denominator is the common paired count. Rows include all represented dates,
    including dates with zero eligible observations for a particular quantity.
    """
    if draws < 1:
        raise ValueError("draws must be positive")
    rows = list(rows)
    months = defaultdict(list)
    seen = set()
    for day, pairs in rows:
        parsed = date.fromisoformat(day)
        if parsed in seen or len(pairs) != 3:
            raise ValueError("duplicate date or wrong number of quantities")
        seen.add(parsed)
        for index, (numerator, denominator) in enumerate(pairs):
            if (
                not isinstance(numerator, int)
                or not isinstance(denominator, int)
                or (index < 2 and numerator < 0)
                or denominator < 0
                or abs(numerator) > denominator
            ):
                raise ValueError("invalid daily counts")
        months[parsed.strftime("%Y-%m")].append(pairs)
    totals = [(sum(row[i][0] for _, row in rows), sum(row[i][1] for _, row in rows)) for i in range(3)]
    represented = [sum(row[i][1] > 0 for _, row in rows) for i in range(3)]
    rng = random.Random(seed)
    samples = [[], [], []]
    undefined = [False] * 3
    for _ in range(draws):
        selected = [
            row for month in sorted(months) for row in rng.choices(months[month], k=len(months[month]))
        ]
        for i in range(3):
            numerator = sum(row[i][0] for row in selected)
            denominator = sum(row[i][1] for row in selected)
            if not denominator:
                undefined[i] = True
            else:
                samples[i].append(numerator / denominator)
    result = []
    for i, (numerator, denominator) in enumerate(totals):
        reason = (
            "fewer than 30 represented dates"
            if represented[i] < 30
            else "undefined resample"
            if undefined[i] or not denominator
            else "degenerate distribution"
            if len(set(samples[i])) <= 1
            else None
        )
        result.append(
            {
                "numerator": numerator,
                "denominator": denominator,
                "represented_dates": represented[i],
                "estimate": numerator / denominator if denominator else None,
                "interval": None
                if reason
                else [percentile(samples[i], 0.05 / 6), percentile(samples[i], 1 - 0.05 / 6)],
                "interval_withheld": reason,
            }
        )
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path, help="private directory for a new protocol lock")
    args = parser.parse_args()
    os.umask(0o077)
    print(json.dumps(freeze(args.output), indent=2))


if __name__ == "__main__":
    main()
