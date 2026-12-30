"""Reconstruct local Table 7A and flight aggregates for an independent delay audit."""

import argparse
import csv
import json
import math
import shutil
import tempfile
import zipfile
from pathlib import Path

import duckdb

from . import audit_sources, reports, verify
from .archive import CAUSES, FIELDS, ROOT, months
from .flights import NAMES
from .independent import CAUSES as MINUTES
from .policy import accepted

COLUMNS = (*FIELDS, *CAUSES, *(f"{name}_pct" for name in CAUSES))
NUMERIC = ("Cancelled", "Diverted", "ArrDelay", "ArrDel15", "DivAirportLandings", *MINUTES)


def recount(path, month):
    """Count each archive row once, retaining ambiguous outcomes outside late arrivals."""
    months(month, 1)
    if accepted(month).causes != CAUSES:
        raise ValueError("Unsupported cause layout")
    with tempfile.TemporaryDirectory() as tmp, zipfile.ZipFile(path) as archive:
        members = archive.infolist()
        files = [m for m in members if m.filename.lower().endswith(".csv") and not m.is_dir()]
        if len(members) > 100 or len(files) != 1:
            raise ValueError("Expected one monthly CSV")
        member = files[0]
        if member.flag_bits & 1 or member.file_size > min(
            3_000_000_000, max(100_000_000, member.compress_size * 300)
        ):
            raise ValueError("Unsafe BTS input")
        target = Path(tmp) / "flights.csv"
        with archive.open(member) as src, target.open("wb") as stream:
            shutil.copyfileobj(src, stream)
        with target.open(encoding="utf-8-sig", newline="") as stream:
            header = next(csv.reader(stream), [])
        if len(set(header)) != len(header) or not {"FlightDate", "Reporting_Airline", *NUMERIC} <= set(
            header
        ):
            raise ValueError("Invalid BTS columns")
        with duckdb.connect(config={"threads": 2, "temp_directory": str(Path(tmp) / "spill")}) as db:
            db.read_csv(str(target), header=True, all_varchar=True, strict_mode=True).create_view("raw")
            return aggregate(db, month)


def aggregate(db, month):
    invalid = " OR ".join(
        f'("{key}" IS NOT NULL AND (NOT regexp_full_match(trim("{key}"), \'[+-]?[0-9]+([.]0+)?\') '
        f'OR try_cast("{key}" AS INTEGER) IS NULL))'
        for key in NUMERIC
    )
    casts = ", ".join(f'TRY_CAST("{key}" AS DOUBLE) AS "{key}"' for key in NUMERIC)
    db.execute(f"""CREATE TEMP TABLE flights AS SELECT
        FlightDate, Reporting_Airline AS carrier, {casts}, ({invalid}) AS malformed FROM raw""")
    if db.execute(
        """SELECT count(*) FROM flights WHERE malformed
        OR try_cast(FlightDate AS DATE) IS NULL OR left(FlightDate, 7) <> ?
        OR carrier IS NULL OR carrier NOT IN (SELECT unnest(?))""",
        [month, list(NAMES)],
    ).fetchone()[0]:
        raise ValueError("Invalid BTS value, carrier or month")
    missing = " OR ".join(f"{c} IS NULL" for c in MINUTES)
    negative = " OR ".join(f"{c} < 0" for c in MINUTES)
    zero = " AND ".join(f"{c} = 0" for c in MINUTES)
    total = " + ".join(MINUTES)
    allocations = ", ".join(
        f"sum(CASE WHEN conserving THEN {c}/ArrDelay ELSE 0 END) AS prorated_{c}" for c in MINUTES
    )
    result = db.execute(
        f"""
        WITH flags AS (SELECT *,
            (Cancelled=0 AND Diverted=0 AND ArrDelay>=15 AND ArrDel15=1) IS TRUE AS late,
            Cancelled IS NULL OR Diverted IS NULL OR Cancelled NOT IN (0,1)
                OR Diverted NOT IN (0,1) OR (Cancelled=1 AND Diverted=1)
                OR (Cancelled=0 AND Diverted=0 AND (ArrDelay IS NULL OR ArrDel15 IS NULL
                    OR ArrDel15 NOT IN (0,1) OR (ArrDelay>=15)<>(ArrDel15=1))) AS ambiguous,
            ({missing}) AS missing, ({negative}) AS negative, ({zero}) AS five_zero,
            ({total}) AS cause_sum FROM flights),
        classified AS (SELECT *, late AND NOT missing AND NOT negative AND cause_sum=ArrDelay AS conserving
                       FROM flags)
        SELECT ? AS month, carrier, count(*) AS rows, countif(ambiguous) AS ambiguous_outcome,
            countif(Cancelled=1 AND Diverted=0) AS cancelled, countif(Diverted=1 AND Cancelled=0) AS diverted,
            countif(late) AS late_arrivals, countif(late AND five_zero) AS late_five_zero,
            coalesce(sum(ArrDelay) FILTER (WHERE late AND five_zero), 0) AS five_zero_arrival_delay_minutes,
            countif(late AND DivAirportLandings=9) AS late_code_9,
            countif(late AND five_zero AND DivAirportLandings=9) AS late_five_zero_code_9,
            countif(late AND missing) AS late_missing_any_cause,
            countif(late AND NOT missing AND negative) AS late_negative_cause,
            countif(conserving) AS late_cause_conserving,
            countif(late AND NOT missing AND NOT negative AND cause_sum<>ArrDelay) AS late_cause_nonconserving,
            {allocations} FROM classified GROUP BY carrier ORDER BY carrier""",
        [month],
    )
    names = [col[0] for col in result.description]
    rows = [dict(zip(names, values, strict=True)) for values in result.fetchall()]
    if not rows:
        raise ValueError("Empty flight month")
    for row in rows:
        complete = row["late_cause_conserving"]
        if (
            row["late_arrivals"]
            != complete
            + row["late_cause_nonconserving"]
            + row["late_missing_any_cause"]
            + row["late_negative_cause"]
        ):
            raise ValueError("Invalid cause partition")
        if not math.isclose(sum(row[f"prorated_{c}"] for c in MINUTES), complete, rel_tol=0, abs_tol=1e-6):
            raise ValueError("Fractional contributions do not conserve flights")
    return rows


def tables(observations, groups):
    """Require the same carrier-month frame, but allow measures to disagree across editions."""
    rows = sorted(observations, key=lambda r: (r["month"], r["carrier"]))
    frame = {(r["month"], r["carrier"]) for r in rows}
    if (
        not rows
        or len(frame) != len(rows)
        or len(frame) != len(groups)
        or frame != {(r["month"], NAMES[r["carrier"]]) for r in groups}
    ):
        raise ValueError("Duplicate or unmatched carrier-month")
    operands, checks = [], []
    for row, answers in zip(rows, verify.evaluate(rows), strict=True):
        unit = row["month"] + "-" + row["carrier"].lower().replace(" ", "-")
        operands.append({"unit_ref": unit, **{c: row[c] for c in COLUMNS}})
        check = {"unit_ref": unit, "carrier": row["carrier"], "page": row["page"]}
        for policy in verify.POLICIES:
            decision = answers[policy]
            if decision["status"] not in ("SAT", "UNSAT") or any(
                decision[engine] != decision["status"] for engine in ("python", "z3", "lean")
            ):
                raise ValueError(f"Unresolved decision for {unit} under {policy}")
            check[policy] = decision["status"]
        checks.append(check)
    return operands, checks


def export(recovery, output):
    if output.resolve().is_relative_to(ROOT) or output.exists() or output.is_symlink():
        raise ValueError("Use a fresh output directory outside this repository")
    sources = audit_sources.inventory(recovery)
    reports_rows, groups, archives = [], [], []
    for month, pair in sorted(sources.items()):
        reports_rows.extend(reports.parse(audit_sources.original(recovery, pair["report"]), month))
        source = pair["flights"]
        monthly = recount(audit_sources.original(recovery, source), month)
        groups.extend(monthly)
        archives.append(
            dict(
                month=month, sha256=source["sha256"], url=source["url"], rows=sum(r["rows"] for r in monthly)
            )
        )
    operands, checks = tables(reports_rows, groups)
    with tempfile.TemporaryDirectory(dir=output.parent) as tmp:
        stage = Path(tmp)
        for name, records in (
            ("table7a", operands),
            ("source-check", checks),
            ("carrier_month", groups),
            ("sources", archives),
        ):
            with (stage / f"{name}.csv").open("x", encoding="utf-8", newline="") as stream:
                writer = csv.DictWriter(stream, fieldnames=records[0])
                writer.writeheader()
                writer.writerows(records)
        (stage / "sources.json").write_text(json.dumps({"sources": sources}, sort_keys=True, indent=2) + "\n")
        stage.rename(output)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("recovery", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    export(args.recovery, args.output)
