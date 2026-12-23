"""Independently check schedule medians, flight classifications and crude rates.

This reconstructs continuous quantiles from sorted integer order statistics,
not DuckDB's quantile function. It compares rebuilt analysis and frozen outputs;
it does not certify source correctness, eligibility choices, standardization,
peer benchmarks, causal interpretation, or DuckDB itself.
"""

import argparse
import json
import os
import tempfile
from pathlib import Path

import duckdb

from aviation.archive import filehash
from aviation.audit_sources import WINDOW
from scripts.rotation_schedule import run

KEY = "Reporting_Airline, Origin, Dest, year, month, weekday_class, departure_window"


def verify(db, scratch, frozen=None):
    summary = run(db, scratch)
    # p10/p90/median are reconstructed as integer tenths of a minute.
    db.execute(f"""CREATE OR REPLACE TEMP TABLE independent_cells AS
        WITH ordered AS (SELECT {KEY}, list(CRSElapsedTime ORDER BY CRSElapsedTime) xs,
                            count(*)::BIGINT n FROM schedule_legs GROUP BY ALL),
        positions AS (SELECT *, (n-1) // 2 AS mid,
                        (n-1) // 10 AS lo10, ((n-1)*9) // 10 AS lo90,
                        (n-1) % 10 AS r10, ((n-1)*9) % 10 AS r90 FROM ordered)
        SELECT {KEY}, n,
          5 * (xs[mid+1] + xs[n // 2+1]) AS median10,
          (10-r10)*xs[lo10+1]+r10*xs[least(lo10+2,n)] AS p10_10,
          (10-r90)*xs[lo90+1]+r90*xs[least(lo90+2,n)] AS p90_10
        FROM positions""")
    mismatches = db.execute(f"""SELECT count(*) FROM schedule_cells c
        FULL OUTER JOIN independent_cells i USING ({KEY})
        WHERE c.n IS DISTINCT FROM i.n OR c.median_minutes*10 IS DISTINCT FROM i.median10
           OR abs(c.p10_minutes*10-i.p10_10)>0.000001
           OR abs(c.p90_minutes*10-i.p90_10)>0.000001""").fetchone()[0]
    if mismatches:
        raise ValueError(f"Quantile mismatch in {mismatches} cells")
    db.execute("""CREATE OR REPLACE TEMP TABLE independent_matched AS
        SELECT l.*, (l.ArrDelay >= 15)::INTEGER observed,
          (10*(l.DepDelay+l.ActualElapsedTime) >= i.median10+150)::INTEGER adjusted,
          (10*(l.DepDelay+l.ActualElapsedTime) >= i.p10_10+150)::INTEGER low,
          (10*(l.DepDelay+l.ActualElapsedTime) >= i.p90_10+150)::INTEGER high
        FROM schedule_legs l JOIN independent_cells i
          ON l.Reporting_Airline=i.Reporting_Airline AND l.Origin=i.Origin AND l.Dest=i.Dest
          AND l.year=i.year+1 AND l.month=i.month AND l.weekday_class=i.weekday_class
          AND l.departure_window=i.departure_window""")
    # Compare multisets: preserve repeated, otherwise identical flights.
    left = (
        "SELECT FlightDate, "
        + KEY
        + ", CRSElapsedTime, DepDelay, ActualElapsedTime, ArrDelay, observed_late, prior_median_late, prior_p10_late, prior_p90_late FROM schedule_matched"
    )
    right = (
        "SELECT FlightDate, "
        + KEY
        + ", CRSElapsedTime, DepDelay, ActualElapsedTime, ArrDelay, observed, adjusted, low, high FROM independent_matched"
    )
    differences = db.execute(
        f"SELECT (SELECT count(*) FROM (({left}) EXCEPT ALL ({right}))) + (SELECT count(*) FROM (({right}) EXCEPT ALL ({left})))"
    ).fetchone()[0]
    if differences:
        examples = db.execute("""SELECT m.DepDelay, m.ActualElapsedTime,
            m.prior_median_minutes, m.prior_p10_minutes, m.prior_p90_minutes,
            i.median10, i.p10_10, i.p90_10, m.prior_median_late, m.prior_p10_late, m.prior_p90_late
            FROM schedule_matched m JOIN independent_cells i
            ON m.Reporting_Airline=i.Reporting_Airline AND m.Origin=i.Origin AND m.Dest=i.Dest
             AND m.year=i.year+1 AND m.month=i.month AND m.weekday_class=i.weekday_class
             AND m.departure_window=i.departure_window
            WHERE m.prior_median_late <> (10*(m.DepDelay+m.ActualElapsedTime)>=i.median10+150)::INT
               OR m.prior_p10_late <> (10*(m.DepDelay+m.ActualElapsedTime)>=i.p10_10+150)::INT
               OR m.prior_p90_late <> (10*(m.DepDelay+m.ActualElapsedTime)>=i.p90_10+150)::INT
            LIMIT 3""").fetchall()
        raise ValueError(f"Matched population/classification mismatch: {differences}; examples: {examples}")
    errors = db.execute("""WITH counts AS (SELECT year, Reporting_Airline, count(*) n,
          sum(observed) observed, sum(adjusted) adjusted, sum(low) low, sum(high) high,
          countif(observed=0 AND adjusted=1) newly_late,
          countif(observed=1 AND adjusted=0) newly_on_time
          FROM independent_matched GROUP BY ALL)
        SELECT count(*) FROM counts c FULL JOIN schedule_observed o USING(year,Reporting_Airline)
        WHERE c.n IS DISTINCT FROM o.flights OR c.adjusted-c.observed <> c.newly_late-c.newly_on_time
          OR abs(c.observed::DOUBLE/c.n-o.observed_late_rate)>1e-12
          OR abs(c.adjusted::DOUBLE/c.n-o.prior_median_late_rate)>1e-12
          OR abs(c.low::DOUBLE/c.n-o.prior_p10_late_rate)>1e-12
          OR abs(c.high::DOUBLE/c.n-o.prior_p90_late_rate)>1e-12""").fetchone()[0]
    if errors:
        raise ValueError(f"Aggregate mismatch in {errors} carrier-years")
    if frozen is not None:
        for name in ("benchmarks", "observed"):
            path = str(Path(frozen) / f"schedule_{name}.parquet")
            # Cluster standard errors sum floating-point terms in parallel and
            # may vary in the last bits. They are outside this validation.
            columns = (
                "*"
                if name == "benchmarks"
                else "year, Reporting_Airline, flights, observed_late_rate, prior_median_late_rate, prior_p10_late_rate, prior_p90_late_rate"
            )
            actual = f"SELECT {columns} FROM schedule_{name}"
            saved = f"SELECT {columns} FROM read_parquet(?)"
            query = f"SELECT (SELECT count(*) FROM (({actual}) EXCEPT ALL ({saved}))) + (SELECT count(*) FROM (({saved}) EXCEPT ALL ({actual})))"
            n = db.execute(query, [path, path]).fetchone()[0]
            if n:
                raise ValueError(f"Frozen {name} differs in {n} rows")
    return {
        "cells": db.execute("SELECT count(*) FROM independent_cells").fetchone()[0],
        "matched_flights": summary["matched_flights"],
        "carrier_years": db.execute("SELECT count(*) FROM schedule_observed").fetchone()[0],
        "frozen_compared": frozen is not None,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("data", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    os.umask(0o077)
    data, output = args.data.resolve(), args.output.resolve()
    if (
        output.is_relative_to(Path(__file__).resolve().parents[1])
        or output == data
        or output.is_relative_to(data)
    ):
        raise ValueError("Output must be a separate private directory")
    output.mkdir(parents=True, exist_ok=True, mode=0o700)
    if output.stat().st_mode & 0o077:
        raise ValueError("Private output directory required")
    with tempfile.TemporaryDirectory(dir=output) as temp:
        scratch = Path(temp)
        paths = []
        for month in WINDOW:
            path = data / f"{month}.parquet"
            if filehash(path) != json.loads(path.with_suffix(".json").read_bytes())[1]:
                raise ValueError(f"Source hash mismatch: {month}")
            paths.append(str(path))
        with duckdb.connect(
            config={"threads": 4, "memory_limit": "5GB", "temp_directory": str(scratch / "spill")}
        ) as db:
            db.from_parquet(paths).create_view("legs")
            if db.execute("SELECT count(*) FROM legs").fetchone()[0] != 21136886:
                raise ValueError("Source population mismatch")
            result = verify(db, scratch, data)
    (output / "schedule-proof.json").write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps(result))


if __name__ == "__main__":
    main()
