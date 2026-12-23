"""Compare a fresh private rotation run with its validated reference stages.

Usage: python -m scripts.rotation_reproduction REPLAY HISTORY_REFERENCE SCHEDULE_REFERENCE
The comparison is exact and duplicate-sensitive. Table row order is not meaningful.
DuckDB scratch is limited to 1 GB; exceeding it fails the check rather than weakening it.
"""

import json
import sys
import tempfile
from pathlib import Path

import duckdb

from aviation.audit_sources import WINDOW
from scripts.rotations import validate_stage

HISTORY = (
    "allocation.parquet",
    "times.parquet",
    "pairs.parquet",
    "movement.parquet",
    "zones.csv",
    "airports.csv",
)
SCHEDULE = tuple(
    f"schedule_{name}.{ext}"
    for name in ("benchmarks", "observed", "standardized", "pairwise")
    for ext in ("parquet", "csv")
)


def relation(path):
    quoted = "'" + str(path).replace("'", "''") + "'"
    if path.suffix == ".parquet":
        return f"read_parquet({quoted})"
    return f"read_csv({quoted}, header=true, all_varchar=true)"


def compare_table(db, left, right):
    """Compare complete row multisets, in bounded partitions and without hash-only equality."""
    a, b = relation(left), relation(right)
    schemas = [db.execute(f"describe select * from {x}").fetchall() for x in (a, b)]
    if schemas[0] != schemas[1]:
        raise ValueError(f"{left.name}: schema differs: {schemas}")
    columns = {row[0].lower(): row[0] for row in schemas[0]}
    if "period" in columns:
        keys = [columns["period"]]
    elif left.name.startswith("schedule_benchmarks."):
        keys = [columns["year"], columns["month"]]
    else:
        keys = []
    # Quote identifiers even when they coincide with SQL keywords.
    fields = [f'"{key.replace(chr(34), chr(34) * 2)}"' for key in keys]
    if fields:
        select = ", ".join(fields)
        partitions = db.execute(
            f"select distinct {select} from {a} union select distinct {select} from {b}"
        ).fetchall()
    else:
        partitions = [()]
    predicate = " and ".join(f"{field} is not distinct from ?" for field in fields) or "true"
    for partition in partitions:
        for source, target, label in ((a, b, "replay only"), (b, a, "reference only")):
            query = f"select * from (select * from {source} where {predicate} except all select * from {target} where {predicate}) limit 1"
            row = db.execute(query, list(partition) * 2).fetchone()
            if row is not None:
                raise ValueError(f"{left.name}: {label} in partition {partition}: {row!r}")
    print(f"matched {left.name} ({len(partitions)} partitions)", flush=True)


def run(replay, history, schedule):
    for path, stage in (
        (replay, "history"),
        (replay, "schedule"),
        (history, "history"),
        (schedule, "schedule"),
    ):
        validate_stage(path, stage)
        print(f"validated {stage}: {path}", flush=True)
    for reference, stage in ((history, "history"), (schedule, "schedule")):
        fresh_stamp = json.loads((replay / f"{stage}.stamp").read_bytes())
        reference_stamp = json.loads((reference / f"{stage}.stamp").read_bytes())
        for month in WINDOW:
            name = f"{month}.parquet"
            if fresh_stamp[name] != reference_stamp[name]:
                raise ValueError(f"{stage}: input {name} differs from reference")
    if json.loads((replay / "schedule.json").read_bytes()) != json.loads(
        (schedule / "schedule.json").read_bytes()
    ):
        raise ValueError("schedule.json differs")
    with tempfile.TemporaryDirectory(prefix="rotation-compare-") as temp:
        with duckdb.connect(
            config={
                "threads": 1,
                "memory_limit": "768MB",
                "temp_directory": temp,
                "max_temp_directory_size": "1GB",
            }
        ) as db:
            for name in HISTORY:
                compare_table(db, replay / name, history / name)
            for name in SCHEDULE:
                compare_table(db, replay / name, schedule / name)
    print("all rotation outputs match exactly", flush=True)


if __name__ == "__main__":
    if len(sys.argv) != 4:
        raise SystemExit(__doc__)
    run(*(Path(arg).resolve() for arg in sys.argv[1:]))
