"""Compare incremental recorded edges and schedule cells with clean full recomputation.

Private exploratory check. Edges use earliest reconstructed starts, not feasible
scenario enumeration or evidence of actual aircraft movements.
"""

import hashlib
import json
import os
import re
import sys
from pathlib import Path

import duckdb


def digest(path):
    h = hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


ELIGIBLE = """Cancelled=0 and Diverted=0 and st is not null
    and period is not null and csv_row is not null
    and regexp_full_match(tail,'N[1-9][A-Z0-9]{0,4}') is true"""
SCHEDULE_FILTER = """FlightDate IS NOT NULL AND Reporting_Airline IS NOT NULL
    AND Origin IS NOT NULL AND Dest IS NOT NULL AND CRSDepTime BETWEEN 0 AND 2359
    AND CRSDepTime % 100 < 60 AND CRSElapsedTime > 0 AND Cancelled = 0 AND Diverted = 0
    AND DepDelay IS NOT NULL AND ActualElapsedTime > 0 AND ArrDelay IS NOT NULL"""
SCHEDULE = (
    """SELECT Reporting_Airline, Origin, Dest, year(FlightDate)::INTEGER AS year,
    month(FlightDate)::INTEGER AS month,
    CASE WHEN dayofweek(FlightDate) IN (0,6) THEN 'weekend' ELSE 'weekday' END AS weekday_class,
    (floor(CRSDepTime / 100 / 3) * 3)::INTEGER AS departure_window,
    count(*) AS n, median(CRSElapsedTime) AS median_minutes,
    quantile_cont(CRSElapsedTime,0.1) AS p10_minutes,
    quantile_cont(CRSElapsedTime,0.9) AS p90_minutes,
    median(ActualElapsedTime) AS actual_median_minutes
    FROM source WHERE """
    + SCHEDULE_FILTER
    + " GROUP BY ALL"
)


def difference(db, a, b):
    return db.execute(
        f"select count(*) from ((select * from {a} except all select * from {b}) "
        f"union all (select * from {b} except all select * from {a}))"
    ).fetchone()[0]


def run(root, out, expected_months=36):
    root, out = Path(root).resolve(), Path(out).resolve()
    if out.exists() or out.is_relative_to(root):
        raise ValueError("output must be a fresh directory outside the input")
    parts = sorted(p for p in root.glob("*.parquet") if re.fullmatch(r"\d{4}-\d{2}", p.stem))
    if len(parts) != expected_months:
        raise ValueError(f"expected {expected_months} monthly partitions, got {len(parts)}")
    months = [p.stem for p in parts]
    for first, second in zip(months, months[1:], strict=False):
        year, month = map(int, first.split("-"))
        if second != f"{year + (month == 12):04d}-{month % 12 + 1:02d}":
            raise ValueError("partitions must be consecutive months")
    times = root / "times.parquet"
    if not times.is_file():
        raise ValueError("missing reconstructed times.parquet")
    out.mkdir(mode=0o700, parents=True)
    hashes = {p.name: digest(p) for p in [*parts, times]}
    with duckdb.connect(
        str(out / "work.duckdb"),
        config={"threads": 2, "memory_limit": "2GB", "temp_directory": str(out / "spill")},
    ) as db:
        db.from_parquet(str(times)).create_view("times")
        duplicate = db.execute(f"""select count(*) from (select period,csv_row from times
            where {ELIGIBLE} group by 1,2 having count(*)>1)""").fetchone()[0]
        if duplicate:
            raise ValueError("duplicate eligible identities")
        # Bucket by UTC start rather than source month: UTC can cross a source-month boundary.
        db.execute(
            f"""copy (select tail,period,csv_row,st,
            strftime(to_timestamp(st*60), '%Y-%m') bucket from times where {ELIGIBLE})
            to ? (format parquet, partition_by(bucket))""",
            [str(out / "buckets")],
        )
        db.execute("create table carry(tail varchar, period varchar, csv_row bigint, st bigint)")
        db.execute(
            "create table incremental_edges(tail varchar, period varchar, csv_row bigint, st bigint, previous_period varchar, previous_row bigint)"
        )
        for bucket in sorted((out / "buckets").glob("bucket=*")):
            db.from_parquet(str(bucket / "*.parquet")).create_view("current", replace=True)
            db.execute("""create or replace temp table ordered as with combined as (
                select tail,period,csv_row,st,false is_current from carry
                union all select tail,period,csv_row,st,true from current
            ) select *, lag(period) over w previous_period, lag(csv_row) over w previous_row
              from combined window w as (partition by tail order by st,period,csv_row)""")
            db.execute(
                "insert into incremental_edges select tail,period,csv_row,st,previous_period,previous_row from ordered where is_current"
            )
            db.execute("""create or replace temp table last_rows as select tail,period,csv_row,st from ordered
                qualify row_number() over (partition by tail order by st desc,period desc,csv_row desc)=1""")
            db.execute("delete from carry")
            db.execute("insert into carry select * from last_rows")
        db.execute(f"""create table full_edges as select tail,period,csv_row,st,
            lag(period) over w previous_period, lag(csv_row) over w previous_row from times
            where {ELIGIBLE} window w as (partition by tail order by st,period,csv_row)""")
        db.from_parquet(str(parts[0])).create_view("source", replace=True)
        db.execute("create table incremental_cells as " + SCHEDULE + " limit 0")
        for part in parts:
            db.from_parquet(str(part)).create_view("source", replace=True)
            if db.execute(
                "select count(*) from source where strftime(FlightDate,'%Y-%m') is distinct from ?",
                [part.stem],
            ).fetchone()[0]:
                raise ValueError(f"flight date outside partition {part.name}")
            db.execute("insert into incremental_cells " + SCHEDULE)
        db.from_parquet([str(p) for p in parts]).create_view("source", replace=True)
        db.execute("create table full_cells as " + SCHEDULE)
        edge_diff = difference(db, "incremental_edges", "full_edges")
        cell_diff = difference(db, "incremental_cells", "full_cells")
        cross = db.execute(
            "select count(*) from full_edges where previous_period is not null and previous_period<>period"
        ).fetchone()[0]
        summary = {
            "status": "passed" if edge_diff == cell_diff == 0 else "failed",
            "months": months,
            "input_sha256": hashes,
            "duckdb_version": duckdb.__version__,
            "edge_rows": db.execute("select count(*) from full_edges").fetchone()[0],
            "cross_source_month_edges": cross,
            "edge_difference_rows": edge_diff,
            "schedule_cells": db.execute("select count(*) from full_cells").fetchone()[0],
            "schedule_difference_rows": cell_diff,
            "scope": [
                "Earliest-start deterministic recorded order; no feasible-scenario or actual-aircraft claim.",
                "Schedule count, scheduled p10/median/p90 and actual median only; excludes peer and downstream rates.",
                "Fresh batch construction only: revisions require a fresh rebuild of all inputs and reconstructed times; no online revision or checkpoint recovery tested.",
            ],
        }
        (out / "summary.json").write_text(json.dumps(summary, indent=2) + "\n")
        if edge_diff or cell_diff:
            raise ValueError("incremental and full results differ")
    return summary


if __name__ == "__main__":
    os.umask(0o077)
    run(Path(sys.argv[1]), Path(sys.argv[2]))
