"""Preserve original traces for other carriers and route controls."""

import concurrent.futures
import json
import os
import sys
import threading
from collections import defaultdict
from datetime import UTC, datetime
from pathlib import Path

import duckdb

from aviation.archive import ROOT
from scripts.rotation_raw import extract_day

PREFIX = {"F9": "FFT", "NK": "NKS", "DL": "DAL", "UA": "UAL", "YX": "RPA"}


def select(patterns, work):
    available = {
        r["utc_date"]
        for r in json.loads((patterns / "archive_dates.json").read_bytes())
        if r["archive_parts"]
    }
    days = defaultdict(list)
    with duckdb.connect() as db:
        db.from_parquet(str(patterns / "legs.parquet")).create_view("flagged")
        db.from_parquet(str(patterns / "controls.parquet")).create_view("ctrl")
        db.from_parquet(str(work / "times.parquet")).create_view("times")
        db.from_parquet(str(work / "2026-??.parquet")).create_view("legs")
        result = db.execute("""with population as (select period,csv_row from flagged union select control_period,control_row from ctrl)
        select t.period,t.csv_row,t.tail,t.carrier,l.Flight_Number_Reporting_Airline flight,t.Origin,t.Dest,
        (t.st+t.TaxiOut)*60 takeoff,(t.fin-t.TaxiIn)*60 landing,t.olat,t.olon,t.dlat,t.dlon
        from population join times t using(period,csv_row) join legs l using(period,csv_row)
        where t.st=t.latest and t.AirTime>0 and t.TaxiIn>=0 and t.TaxiOut>=0 order by 1,2""")
        keys = [r[0] for r in result.description]
        for values in result.fetchall():
            leg = dict(zip(keys, values, strict=True))
            for date in {
                datetime.fromtimestamp(leg[k], UTC).date().isoformat() for k in ("takeoff", "landing")
            } & available:
                leg["call"] = PREFIX[leg["carrier"]] + str(int(leg["flight"]))
                days[date[5:].replace("-", "")].append(leg)
    return days


def run(patterns, work, archive, out):
    if out.is_relative_to(ROOT):
        raise ValueError("private output required")
    days = select(patterns, work)
    out.mkdir(mode=0o700)
    (out / "selection.json").write_text(json.dumps(days, sort_keys=True))
    budget = [0]
    lock = threading.Lock()
    with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
        tasks = [
            pool.submit(
                extract_day,
                archive,
                out,
                k,
                {r["tail"] for r in legs if r["tail"]},
                budget,
                lock,
                callsigns={r["call"] for r in legs},
            )
            for k, legs in days.items()
        ]
        for task in tasks:
            task.result()


if __name__ == "__main__":
    os.umask(0o077)
    run(*(Path(x).resolve() for x in sys.argv[1:]))
