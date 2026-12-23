import csv
import gzip
import hashlib
import json
from datetime import UTC, datetime

import duckdb

from scripts.rotation_tracking import run


def test_selective_index_coverage_and_one_to_one_controls(tmp_path):
    out = tmp_path / "rotations"
    out.mkdir()
    folder = tmp_path / "adsb" / "2026-03-10" / "0401"
    folder.mkdir(parents=True)
    t = int(datetime(2026, 4, 1, 12, tzinfo=UTC).timestamp())
    trace = {
        "icao": "abcdef",
        "r": "N123",
        "timestamp": t,
        "trace": [[0, 40, -70, 1000], [120, 41, -71, 2000]],
    }
    raw = gzip.compress(json.dumps(trace).encode())
    (folder / "abcdef.json.gz").write_bytes(raw)
    with (folder / "matches.csv").open("w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=["icao", "registration", "sha256"])
        writer.writeheader()
        writer.writerow({"icao": "abcdef", "registration": "N123", "sha256": hashlib.sha256(raw).hexdigest()})
    db = duckdb.connect()
    db.execute("""create table times(period varchar,csv_row int,tail varchar,st bigint,latest bigint,fin bigint,
        lastfin bigint,carrier varchar,Origin varchar,FlightDate date,Cancelled int,Diverted int)""")
    for row, tail, origin in [(1, "N123", "JFK"), (2, "N234", "JFK"), (3, "N345", "JFK"), (4, "N456", "LAX")]:
        db.execute(
            "insert into times values ('2026-04',?,?,?, ?, ?, ?, 'WN',?, '2026-04-01',0,0)",
            [row, tail, t // 60, t // 60, t // 60 + 10, t // 60 + 10, origin],
        )
    db.execute(
        "copy (select period,csv_row from times where csv_row in (1,4)) to ? (format parquet)",
        [str(out / "movement.parquet")],
    )
    summary = run(db, out)
    assert (summary["conflicts"], summary["matched_controls"], summary["unmatched_conflicts"]) == (2, 1, 1)
    with (out / "tracking_coverage.csv").open() as f:
        rows = list(csv.DictReader(f))
    assert [(r["cohort"], r["csv_row"], r["coverage"], r["position_observations"]) for r in rows] == [
        ("conflict", "1", "indexed_observations", "2"),
        ("control", "2", "no_indexed_observations", "0"),
        ("conflict", "4", "no_indexed_observations", "0"),
    ]
    (folder / "abcdef.json.gz").write_bytes(b"corrupt")
    import pytest

    with pytest.raises(ValueError, match="digest mismatch"):
        run(db, out)
