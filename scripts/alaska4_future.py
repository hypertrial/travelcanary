"""Synthetic-only prospective persistence rehearsal; never reads flight outcomes.

This rehearsal is not a clearance mechanism or a future-data ingestion tool.
"""

import argparse
import hashlib
import json
import os
import re
import sqlite3
import subprocess
import sys
from collections import Counter
from datetime import UTC, date, datetime
from pathlib import Path

from aviation.archive import ROOT, filehash

MONTHS = ("2027-01", "2027-02", "2027-03")
CRITERIA = {
    "prediction": "independently confirmed HA aircraft reported with full HA registration",
    "cohorts": ["mainland", "interisland"],
    "months": MONTHS,
    "december": "secondary only, December 1-23, complete windows, after both clearances",
    "exclusions": ["cancelled", "diverted", "missing endpoint", "incomplete window", "ambiguous identity"],
    "contradiction": "one confirmed mismatch refutes universal agreement",
    "empty": "inconclusive",
}
CRITERIA_SHA256 = hashlib.sha256(json.dumps(CRITERIA, sort_keys=True).encode()).hexdigest()


def classify(row):
    """Classify a synthetic record, retaining the first explicit exclusion reason."""
    if row.get("cohort") not in CRITERIA["cohorts"]:
        raise ValueError("unknown cohort")
    if row.get("cancelled") is not False:
        return "cancelled or unknown"
    if row.get("diverted") is not False:
        return "diverted or unknown"
    if row.get("endpoints_complete") is not True:
        return "missing endpoint"
    if row.get("window_complete") is not True:
        return "incomplete window"
    if any(
        row.get(field) is not True
        for field in ("identity_unique_confirmed", "dated_registry", "independent_operation", "dual_review")
    ):
        return "ambiguous identity"
    if not isinstance(row.get("expected"), str) or not re.fullmatch(r"N[1-9][0-9]{0,2}HA", row["expected"]):
        return "unmatched expected registration"
    if not isinstance(row.get("reported"), str) or not row["reported"]:
        return "unmatched reported registration"
    return "agreement" if row["expected"] == row["reported"] else "contradiction"


def evaluate(rows, gates):
    """Evaluate only labelled synthetic rows, with frozen gates and calendar ordering."""
    if gates.get("criteria_sha256") != CRITERIA_SHA256:
        raise ValueError("criteria changed or not frozen")
    if any(gates.get(k) is not True for k in ("original_rotation_locked", "original_rotation_evaluated")):
        raise ValueError("original rotation must be locked and evaluated first")
    if gates.get("schema_reviewed") is not True:
        raise ValueError("unreviewed schema")
    if gates.get("synthetic") is not True:
        raise ValueError("synthetic data only")
    seen, counts, records = set(), Counter(), []
    last = ""
    for row in rows:
        day = row.get("day", "")
        try:
            if date.fromisoformat(day).isoformat() != day:
                raise ValueError
        except (ValueError, TypeError):
            raise ValueError("invalid ISO date") from None
        month = day[:7]
        if day < last:
            raise ValueError("records must follow calendar order")
        last = day
        if month == "2026-12":
            if day > "2026-12-23" or any(
                gates.get(k) is not True
                for k in (
                    "rotation_clearance",
                    "alaska_clearance",
                    "exposure_review",
                    "dated_predictions",
                    "matching_bts",
                )
            ):
                raise ValueError("December secondary gate closed")
            kind = "secondary exploratory" if row.get("exposed") is not False else "secondary"
        elif month in MONTHS:
            if row.get("exposed") is not False:
                raise ValueError("exposure unresolved")
            kind = "prospective rehearsal"
        else:
            raise ValueError("outside frozen dates")
        key = row.get("key")
        if not isinstance(key, str) or not key or key in seen:
            raise ValueError("missing or duplicate key")
        seen.add(key)
        status = classify(row)
        if month == "2026-12" and status in {"agreement", "contradiction"}:
            start, end = row.get("takeoff_utc"), row.get("landing_utc")
            if (
                type(start) is not int
                or type(end) is not int
                or not (
                    datetime(2026, 12, 1, tzinfo=UTC).timestamp()
                    <= start - 300
                    < start
                    < end
                    < end + 300
                    < datetime(2026, 12, 24, tzinfo=UTC).timestamp()
                )
                or abs((datetime.fromtimestamp(start, UTC).date() - date.fromisoformat(day)).days) > 1
            ):
                status = "incomplete window"
        counts[(kind, month, row["cohort"], status)] += 1
        records.append(
            {"key": key, "month": month, "cohort": row["cohort"], "status": status, "analysis": kind}
        )
    # Months must arrive in order, and missing months never produce a success.
    output = []
    for kind, month in sorted(
        {(r["analysis"], r["month"]) for r in records} | {("prospective rehearsal", m) for m in MONTHS}
    ):
        for cohort in CRITERIA["cohorts"]:
            c = {
                status: count
                for (analysis, m, group, status), count in sorted(counts.items())
                if analysis == kind and m == month and group == cohort
            }
            eligible = c.get("agreement", 0) + c.get("contradiction", 0)
            result = (
                "refuted"
                if c.get("contradiction", 0)
                else "inconclusive"
                if not eligible
                else "agreement observed"
            )
            output.append(
                {
                    "analysis": kind,
                    "month": month,
                    "cohort": cohort,
                    "counts": c,
                    "eligible": eligible,
                    "result": result,
                }
            )
    return {"criteria_sha256": CRITERIA_SHA256, "records": records, "groups": output}


def sql_counts(records):
    with sqlite3.connect(":memory:") as db:
        db.execute("create table records (analysis text,month text, cohort text, status text)")
        db.executemany("insert into records values (:analysis,:month, :cohort, :status)", records)
        return {
            (a, m, c, s): n
            for a, m, c, s, n in db.execute(
                "select analysis,month, cohort, status, count(*) from records group by analysis,month, cohort, status"
            )
        }


def synthetic_rows():
    base = dict(
        cancelled=False,
        diverted=False,
        endpoints_complete=True,
        window_complete=True,
        identity_unique_confirmed=True,
        dated_registry=True,
        independent_operation=True,
        dual_review=True,
        expected="N123HA",
        reported="N123HA",
        exposed=False,
    )
    return [
        dict(base, key="a", day="2027-01-03", cohort="mainland"),
        dict(base, key="b", day="2027-02-04", cohort="interisland", reported="N123AS"),
        dict(base, key="c", day="2027-03-05", cohort="mainland", window_complete=False),
    ]


def rehearsal():
    rows = synthetic_rows()
    gates = {
        "synthetic": True,
        "schema_reviewed": True,
        "criteria_sha256": CRITERIA_SHA256,
        "original_rotation_locked": True,
        "original_rotation_evaluated": True,
    }
    result = evaluate(rows, gates)
    counts = {
        (g["analysis"], g["month"], g["cohort"], s): n
        for g in result["groups"]
        for s, n in g["counts"].items()
    }
    if counts != sql_counts(result["records"]):
        raise ValueError("Python and SQL disagree")
    # Cumulative append replay must exactly reproduce a full replay at each checkpoint.
    accumulated = Counter()
    for end in range(len(rows) + 1):
        if end:
            one = evaluate([rows[end - 1]], gates)["records"][0]
            accumulated[(one["analysis"], one["month"], one["cohort"], one["status"])] += 1
        prefix = evaluate(rows[:end], gates)
        full = {
            (g["analysis"], g["month"], g["cohort"], s): n
            for g in prefix["groups"]
            for s, n in g["counts"].items()
        }
        if dict(accumulated) != full:
            raise ValueError("incremental replay disagreement")
    dec = dict(rows[0], day="2026-12-23", takeoff_utc=1798041600, landing_utc=1798063200)
    secondary = evaluate(
        [dec],
        dict(
            gates,
            rotation_clearance=True,
            alaska_clearance=True,
            exposure_review=True,
            dated_predictions=True,
            matching_bts=True,
        ),
    )
    return {
        "synthetic_only": True,
        "secondary_example": secondary["records"],
        "real_data_evaluated": False,
        "sql_counts_agree": True,
        "incremental_replay_agrees": True,
        **result,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("out", type=Path)
    output = parser.parse_args().out.resolve()
    if output.is_relative_to(ROOT):
        raise ValueError("private output required")
    os.umask(0o077)
    output.mkdir(parents=True, mode=0o700, exist_ok=False)
    summary = output / "summary.json"
    summary.write_text(json.dumps(rehearsal(), indent=2) + "\n")
    files = {"summary": summary, "rehearsal_source": Path(__file__)}
    for key, cmd, name in [("lean", ["lean"], "Future.lean"), ("z3", [sys.executable, "-B"], "future_z3.py")]:
        source = ROOT / "proofs/alaska" / name
        log = output / (key + ".log")
        with log.open("x") as f:
            subprocess.run([*cmd, str(source)], stdout=f, stderr=subprocess.STDOUT, check=True)
        files[key + "_source"] = source
        files[key + "_log"] = log
    (output / "proof-receipt.json").write_text(
        json.dumps({"sha256": {k: filehash(p) for k, p in files.items()}}, indent=2)
    )


if __name__ == "__main__":
    main()
