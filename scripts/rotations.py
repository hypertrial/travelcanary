"""Private, exploratory rotation analysis. Never publishes a candidate."""

import json
import os
import sys
from pathlib import Path

import duckdb

from aviation.archive import ROOT, filehash
from aviation.audit_sources import WINDOW, save
from scripts.rotation_history import clocks, histories
from scripts.rotation_schedule import run


def connect(work):
    db = duckdb.connect(config={"threads": 4, "memory_limit": "5GB", "temp_directory": str(work / "spill")})
    paths = []
    for m in WINDOW:
        path = work / f"{m}.parquet"
        if filehash(path) != json.loads(path.with_suffix(".json").read_bytes())[1]:
            raise ValueError(m)
        paths.append(str(path))
    db.from_parquet(paths).create_view("legs")
    if db.execute("select count(*) from legs").fetchone()[0] != 21136886:
        raise ValueError("population")
    return db


def attribution(db, out):
    db.execute(
        """copy (
    with c as (select period,csv_row,Reporting_Airline,DepDelay,ArrDelay,
    CarrierDelay,WeatherDelay,NASDelay,SecurityDelay,LateAircraftDelay,
    CarrierDelay+WeatherDelay+NASDelay+SecurityDelay+LateAircraftDelay total
    from legs where Cancelled=0 and Diverted=0 and ArrDelay>=15 and ArrDel15=1)
    select *,case when total is null then 'missing'
    when least(CarrierDelay,WeatherDelay,NASDelay,SecurityDelay,LateAircraftDelay)<0 then 'negative'
    when total=0 then 'zero' when total<>ArrDelay then 'sum'
    when DepDelay is null then 'missing_departure'
    when NASDelay<ArrDelay-greatest(0,DepDelay) then 'nas_floor'
    else 'compatible' end allocation from c) to ? (format parquet)""",
        [str(out / "allocation.parquet")],
    )


def stage_hashes(work, stage):
    if stage == "history":
        files = [
            "times.parquet",
            "pairs.parquet",
            "movement.parquet",
            "allocation.parquet",
            "zones.csv",
            "airports.csv",
        ]
    else:
        files = [
            "schedule.json",
            *[
                f"schedule_{n}.{ext}"
                for n in ("benchmarks", "observed", "standardized", "pairwise")
                for ext in ("csv", "parquet")
            ],
        ]
    paths = (
        [work / name for name in files]
        + [work / f"{m}.parquet" for m in WINDOW]
        + [Path(__file__), Path(__file__).with_name(f"rotation_{stage}.py")]
    )
    return {f.name: filehash(f) for f in paths}


def validate_stage(work, stage):
    if json.loads((work / f"{stage}.stamp").read_bytes()) != stage_hashes(work, stage):
        raise ValueError(f"Stale {stage} outputs")


def analyze(work, stage):
    if work.is_relative_to(ROOT) or work.stat().st_mode & 0o077:
        raise ValueError("private directory required")
    with connect(work) as db:
        if stage == "schedule":
            summary = run(db, work)
            save(work / "schedule.json", summary)
            print(summary)
        elif stage == "history":
            attribution(db, work)
            clocks(db, work)
            print("UTC table ready", flush=True)
            histories(db, work)
        else:
            raise ValueError(stage)
        save(work / f"{stage}.stamp", stage_hashes(work, stage))


if __name__ == "__main__":
    os.umask(0o077)
    analyze(Path(sys.argv[1]).resolve(), sys.argv[2])
