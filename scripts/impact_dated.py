"""Look up dated registry context without using a disputed label to select a flight."""

import csv
import json
import sqlite3
import sys
from collections import Counter
from contextlib import closing
from pathlib import Path

import duckdb

from aviation.archive import ROOT, filehash
from scripts.alaska_registry import get_record, releases, snapshot_metadata, verified


def run(data, work, out):
    if out.exists() or out.is_relative_to(ROOT):
        raise ValueError("private fresh output required")
    queue = work / "impacta/evidence_queue.csv"
    src = data / "alaska-v2/sources"
    pinned = releases(src)
    out.mkdir(mode=0o700, parents=True)
    with duckdb.connect(config={"threads": 1}) as db:
        db.read_csv(str(queue), header=True).create_view("queue")
        db.from_parquet(str(data / "rotations-v1/20??-??.parquet")).create_view("source")
        rows = db.execute("""with refs as (
        select period,csv_row,'target' as role,period as m,csv_row as r from queue union all
        select period,csv_row,'before',before_previous_period,before_previous_row from queue union all
        select period,csv_row,'after',after_previous_period,after_previous_row from queue)
        select q.period,q.csv_row,q.role,q.m,q.r,s.FlightDate,s.Reporting_Airline,s.Flight_Number_Reporting_Airline,s.Origin,s.Dest,s.Tail_Number
        from refs q left join source s on s.period=q.m and s.csv_row=q.r order by 6,1,2,3""").fetchall()
    if (
        len({row[:3] for row in rows}) != 511 * 3
        or len(rows) != 511 * 3
        or any(x[4] is not None and x[5] is None for x in rows)
    ):
        raise ValueError("source keys")
    counts = Counter()
    inputs = {}
    with (out / "requests.csv").open("x", newline="") as f:
        w = csv.writer(f)
        w.writerow(
            "period csv_row role leg_period leg_row date carrier flight origin destination reported snapshot direct alternate".split()
        )
        for day in sorted({str(row[5]) for row in rows}):
            cache = {}
            path = src / f"aircraft-{day}.db"
            status = "missing"
            subset = [row for row in rows if str(row[5]) == day]
            if path.exists():
                if path.is_symlink() or not verified(path, pinned[day]):
                    raise ValueError(day)
                inputs[day] = pinned[day]["sha256"]
                with closing(sqlite3.connect(path.as_uri() + "?mode=ro&immutable=1", uri=True)) as db:
                    snapshot_metadata(db, day)
                    status = "undersized"
                    if db.execute("select count(*) from master").fetchone()[0] >= 250000:
                        status = "available"
                        for t in {row[-1] for row in subset if row[-1]}:
                            for tail in [t, t[:-2] + "HA"] if t.endswith("AS") else [t]:
                                rec = get_record(db, tail)
                                cache[tail] = (
                                    json.dumps(
                                        {k: rec[k] for k in ["registration", "manufacturer", "model", "icao"]}
                                    )
                                    if rec
                                    else "unlisted"
                                )
            for row in subset:
                t = row[-1] or ""
                w.writerow(
                    [*row, status, cache.get(t), cache.get(t[:-2] + "HA") if t.endswith("AS") else None]
                )
                counts[row[2] + "_" + status] += 1
    (out / "request.md").write_text("""# Draft for review · unsent
For each listed service date, flight and airport pair, please supply available final dispatch aircraft assignments, planned assignments and subsequent tail changes with timestamps. Include the inbound leg, scheduled and actual gate times with zones, minimum allocated turnaround, any swap or delay recovery record, and late-aircraft allocation basis. Please omit passenger and staff identifiers. The reported registration is disputed and should not restrict the search.

For BTS, please provide original and revised reporting fields and the transformation history affecting registrations and late-aircraft minutes. Mark unavailable or withheld records separately.
""")
    (out / "summary.json").write_text(
        json.dumps(
            {
                "counts": counts,
                "outputs": {name: filehash(out / name) for name in ["requests.csv", "request.md"]},
                "snapshots": inputs,
                "queue": filehash(queue),
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    run(*(Path(p).resolve() for p in sys.argv[1:]))
