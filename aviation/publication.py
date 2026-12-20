"""Build and check a reviewed, offline publication from qualified source data."""

import argparse
import csv
import datetime
import hashlib
import io
import json
import re
from decimal import Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
INPUTS = tuple(
    f"aviation/{name}.py"
    for name in (
        "frozen",
        "study",
        "independent",
        "verify",
        "analysis",
        "archive",
        "flights",
        "record",
        "reproduce",
        "reports",
        "sources",
        "policy",
        "publish",
        "gap",
        "publication",
        "cli",
        "demo",
        "search",
        "probe",
    )
) + (
    "docs/protocol.md",
    "docs/protocol.sha256",
    "proofs/TravelCanary.lean",
    "proofs/Main.lean",
    "proofs/lakefile.lean",
    "proofs/lake-manifest.json",
    "proofs/lean-toolchain",
    "pyproject.toml",
    "uv.lock",
    "aviation/releases.json",
)
OUTPUTS = ("publication/figure.png", "publication/evidence.csv")
TEXT = ("title", "period", "interpretation", "limitation")
REVIEW = ("result", "example", "reviewedDate", "figureAlt")


def _path(root, name):
    if (
        not isinstance(name, str)
        or not name
        or Path(name).is_absolute()
        or any(p in ("", ".", "..") for p in name.split("/"))
    ):
        raise ValueError("Invalid publication path")
    path = root / name
    if not path.resolve().is_relative_to(root.resolve()) or path.is_symlink():
        raise ValueError("Publication path escapes repository")
    return path


def _hash(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _claim_digest(manifest):
    payload = {k: v for k, v in manifest.items() if k != "claimDigest"}
    return hashlib.sha256(
        json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode()
    ).hexdigest()


def validate(manifest, root=ROOT):
    if manifest.get("schema") != 1 or manifest.get("status") not in ("draft", "candidate", "reviewed"):
        raise ValueError("Invalid publication schema or status")
    if any(not isinstance(manifest.get(k), str) or not manifest[k].strip() for k in TEXT):
        raise ValueError("Missing publication text")
    links = manifest.get("links")
    if not isinstance(links, dict) or any(not isinstance(k, str) or not k.strip() for k in links):
        raise ValueError("Invalid links")
    for name in links.values():
        if not _path(root, name).is_file():
            raise ValueError("Missing link")
    if manifest["status"] == "draft":
        if any(k in manifest for k in (*REVIEW, "files")):
            raise ValueError("Draft cannot contain reviewed claims or files")
        return
    for key in ("result", "example", "figureAlt"):
        if not isinstance(manifest.get(key), str) or not manifest[key].strip():
            raise ValueError("Missing claim text")
    if manifest["status"] == "candidate" and "reviewedDate" in manifest:
        raise ValueError("Candidate cannot have a review date")
    if manifest["status"] == "reviewed":
        try:
            date = manifest["reviewedDate"]
            datetime.date.fromisoformat(date)
            if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", date):
                raise ValueError
        except (ValueError, KeyError, TypeError):
            raise ValueError("Invalid review date") from None
    if not isinstance(manifest.get("sources"), list) or not manifest["sources"]:
        raise ValueError("Missing source provenance")
    for source in manifest["sources"]:
        if (
            not isinstance(source, dict)
            or not re.fullmatch(r"[0-9a-f]{64}", source.get("sha256", ""))
            or not source.get("url", "").startswith("https://")
        ):
            raise ValueError("Invalid source provenance")
    if manifest.get("claimDigest") != _claim_digest(manifest):
        raise ValueError("Claim digest mismatch")
    files = manifest.get("files")
    required = set(INPUTS) | set(OUTPUTS) | set(links.values())
    if not isinstance(files, dict) or not required.issubset(files):
        raise ValueError("Missing bound files")
    for name, digest in files.items():
        path = _path(root, name)
        if not re.fullmatch(r"[0-9a-f]{64}", digest or "") or not path.is_file() or _hash(path) != digest:
            raise ValueError(f"Publication digest mismatch: {name}")

    with _path(root, "publication/evidence.csv").open(newline="", encoding="utf-8") as source:
        rows = list(csv.DictReader(source))
    if [r.get("month") for r in rows] != [f"2026-{m:02d}" for m in range(3, 11)]:
        raise ValueError("Invalid evidence period")
    if (manifest["result"], manifest["example"], manifest["figureAlt"]) != _derived_full(
        rows, manifest
    ) or _path(root, "publication/figure.png").read_bytes() != _figure(rows):
        raise ValueError("Publication text or figure differs from evidence")


def _figure(rows):
    from PIL import Image, ImageDraw, ImageFont

    image = Image.new("RGB", (1000, 620), "#07121b")
    draw = ImageDraw.Draw(image)
    font = ImageFont.load_default(size=18)
    draw.text((30, 15), "Explicit-zero cause records per 1,000 late arrivals", font=font, fill="white")
    draw.text((30, 45), "Southwest (gold)  |  Reporting peers (blue)", font=font, fill="white")
    rates = [
        Decimal(r[k]) * 1000 / Decimal(r[d])
        for r in rows
        for k, d in (("wn_zero", "wn_late"), ("peer_zero", "peer_late"))
    ]
    scale = max(Decimal(1), max(rates))
    draw.text((200, 80), "0", font=font, fill="white")
    draw.text((750, 80), f"{scale:.2f} per 1,000", font=font, fill="white")
    for i, row in enumerate(rows):
        y = 115 + i * 60
        draw.text((30, y), row["month"], font=font, fill="white")
        for j, color in enumerate(("#ffda60", "#7ed9ed")):
            rate = rates[i * 2 + j]
            end = 200 + round(550 * rate / scale)
            if end > 200:
                draw.rectangle((200, y + j * 20, end, y + j * 20 + 14), fill=color)
            draw.text((760, y + j * 20), f"{rate:.3f}", font=font, fill="white")
    buffer = io.BytesIO()
    image.save(buffer, format="PNG")
    return buffer.getvalue()


def _derived(rows, example):
    wn_zero = sum(int(r["wn_zero"]) for r in rows)
    wn_late = sum(int(r["wn_late"]) for r in rows)
    peer_zero = sum(int(r["peer_zero"]) for r in rows)
    peer_late = sum(int(r["peer_late"]) for r in rows)
    rate = Decimal(wn_zero) * 100 / wn_late
    result = (
        f"Of {wn_late:,} Southwest arrivals at least 15 minutes late, {wn_zero:,} ({rate:.3f}%) "
        f"had a zero in all five delay-cause fields. Across other reporting airlines, "
        f"{peer_zero:,} of {peer_late:,} eligible late arrivals showed that pattern."
    )
    alt = (
        "Monthly explicit-zero cause records per 1,000 eligible late arrivals, Southwest and reporting peers, March through October 2026. "
        + "; ".join(
            f"{r['month']}: Southwest {Decimal(r['wn_zero']) * 1000 / Decimal(r['wn_late']):.3f}, peers {Decimal(r['peer_zero']) * 1000 / Decimal(r['peer_late']):.3f}"
            for r in rows
        )
        + "."
    )
    return result, example, alt


def _derived_full(rows, manifest):
    result, example, alt = _derived(rows, manifest["example"])

    if manifest["returnCode9"] != sum(int(row["wn_zero"]) for row in rows):
        raise ValueError("Return count differs from evidence")
    return result, example, alt


def export(store, publication, metadata, root=ROOT, approve=None):
    """Recheck originals and produce a candidate, or approve an unchanged candidate."""
    from . import independent, study

    study.qualify(store, publication)
    totals = independent.crosscheck(store, publication)
    manifest = {k: metadata[k] for k in (*TEXT, "links")}
    manifest["links"] = {k: v for k, v in manifest["links"].items() if v not in OUTPUTS}
    validate(dict(manifest, schema=1, status="draft"), root)
    if (
        not {"research/README.md", "docs/study.md"}.issubset(manifest["links"].values())
        or "return" not in manifest["limitation"].lower()
    ):
        raise ValueError("Evidence links and air-return caveat required")
    sources = []
    for coverage in publication["coverage"]:
        for kind in ("report", "flights"):
            editions = store.editions(coverage["month"], kind)
            if editions:
                entry = editions[0]
                sources.append(
                    dict(month=coverage["month"], kind=kind, sha256=entry["sha"], url=entry["url"])
                )
    rows = []
    for month in independent.PERIOD:
        group = [r for r in publication["rows"] if r["month"] == month]
        wn = [r for r in group if r["code"] == "WN"]
        peers = [r for r in group if r["code"] != "WN"]
        if len(wn) != 1 or not peers or not all(r["matched"] for r in group):
            raise ValueError("Missing matched monthly population")
        row = dict(
            month=month,
            wn_zero=wn[0]["zero"],
            wn_late=wn[0]["impliedLate"],
            peer_zero=sum(r["zero"] for r in peers),
            peer_late=sum(r["impliedLate"] for r in peers),
        )
        if row["wn_late"] <= 0 or row["peer_late"] <= 0:
            raise ValueError("Empty monthly denominator")
        rows.append(row)
    flight = publication["feature"]["flight"]
    example = (
        f"On {datetime.date.fromisoformat(flight['date']):%B %-d, %Y}, "
        f"{flight['carrier']} {flight['flight']} from {flight['origin']} to {flight['destination']} "
        f"recorded an arrival delay of {flight['arrivalDelay']} minutes. All five cause fields were zero."
    )
    result, example, alt = _derived(rows, example)

    buffer = io.StringIO(newline="")
    writer = csv.DictWriter(buffer, fieldnames=list(rows[0]), lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
    csv_bytes = buffer.getvalue().encode()
    figure = _figure(rows)
    manifest["links"]["Monthly evidence (CSV)"] = OUTPUTS[1]
    manifest.update(
        schema=1,
        status="candidate",
        result=result,
        example=example,
        figureAlt=alt,
        sources=sources,
        peerMissing=totals["peerMissing"],
        returnCode9=totals["zero"],
    )
    names = set(INPUTS) | (set(manifest["links"].values()) - set(OUTPUTS))
    manifest["files"] = {name: _hash(_path(root, name)) for name in sorted(names)}
    manifest["files"].update(
        {OUTPUTS[0]: hashlib.sha256(figure).hexdigest(), OUTPUTS[1]: hashlib.sha256(csv_bytes).hexdigest()}
    )
    manifest["claimDigest"] = _claim_digest(manifest)
    out = root / "publication"
    if approve:
        previous = json.loads((out / "manifest.json").read_text())
        validate(previous, root)
        if (
            previous["status"] != "candidate"
            or previous["claimDigest"] != manifest["claimDigest"]
            or previous["files"] != manifest["files"]
        ):
            raise ValueError("Candidate changed; review a new candidate before approval")
        datetime.date.fromisoformat(approve)
        if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", approve):
            raise ValueError("Invalid review date")
        manifest.update(status="reviewed", reviewedDate=approve)
        manifest["claimDigest"] = _claim_digest(manifest)
    out.mkdir(exist_ok=True)
    (out / "evidence.csv").write_bytes(csv_bytes)
    (out / "figure.png").write_bytes(figure)
    validate(manifest, root)
    (out / "manifest.json").write_text(
        json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )


def main():
    parser = argparse.ArgumentParser(description="Verify the offline publication manifest")
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--candidate", action="store_true")
    group.add_argument("--approve", metavar="YYYY-MM-DD")
    args = parser.parse_args()
    manifest = json.loads((ROOT / "publication/manifest.json").read_text(encoding="utf-8"))
    if args.candidate or args.approve:
        from .archive import Store
        from .study import current

        with Store() as store:
            export(store, current(store), manifest, approve=args.approve)
        print("Publication", "reviewed" if args.approve else "candidate")
    else:
        validate(manifest)
        print("Publication manifest valid")


if __name__ == "__main__":
    main()
