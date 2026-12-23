from datetime import datetime
from zoneinfo import ZoneInfo

import duckdb
import pytest

from scripts.rotation_history import histories, offsets
from scripts.rotation_verify import check_rows, solver_check


def test_local_ambiguity():
    zone = ZoneInfo("America/New_York")
    assert offsets(datetime(2025, 3, 9, 2, 30), zone) == []
    assert offsets(datetime(2025, 11, 2, 1, 30), zone) == [240, 300]
    assert offsets(datetime(2025, 11, 2, 2, 30), zone) == [300]


def test_cross_month_and_nested_overlap(tmp_path):
    with duckdb.connect() as db:
        db.execute("""create table times as select 'N123A' tail, 'AA' carrier,'ATL' Origin,'ATL' Dest,
            1.0 olat,1.0 olon,1.0 dlat,1.0 dlon,0 Cancelled,0 Diverted,0 DivAirportLandings,
            1 TaxiIn,1 TaxiOut,5 ArrDelay,10 LateAircraftDelay,st sched,st latest,fin lastfin,
            fin-st ActualElapsedTime,fin-st-5 CRSElapsedTime,*
            from (values ('2024-12',2,1,100),('2025-01',2,10,20),('2025-01',3,22,32),('2025-01',4,101,110)) v(period,csv_row,st,fin)""")
        histories(db, tmp_path)
        assert db.execute(
            "select trigger_period,trigger_row,trigger_overlap from pairs where st=22"
        ).fetchone() == ("2024-12", 2, 78)
        assert db.execute("select prev_period,screen from pairs order by st").fetchall() == [
            (None, "boundary"),
            ("2024-12", "overlap"),
            ("2025-01", "overlap"),
            ("2025-01", "above_previous"),
        ]
        assert db.execute(
            "select count(*) from read_parquet(?)", [str(tmp_path / "movement.parquet")]
        ).fetchone() == (2,)


def test_solver_and_bad_witness(tmp_path):
    solver_check()
    fake = tmp_path / "bad"
    fake.write_text("#!/bin/sh\necho '0 0 0 0'\n")
    fake.chmod(0o700)
    with duckdb.connect() as db, pytest.raises(ValueError, match="Lean disagreement"):
        check_rows(db.execute("select 10,20,20,7,10,10,10,11,10"), fake)


def test_stale_outputs_rejected(tmp_path, monkeypatch):
    from scripts import rotations

    (tmp_path / "history.stamp").write_text('{"pairs.parquet":"old"}')
    monkeypatch.setattr(rotations, "stage_hashes", lambda *_: {"pairs.parquet": "changed"})
    with pytest.raises(ValueError, match="Stale"):
        rotations.validate_stage(tmp_path, "history")


def test_air_witness_requires_both_bounds_and_checks_clocks(tmp_path):
    from scripts.rotation_witness import witnesses

    (tmp_path / "airports.csv").write_text("iata,tz\nDJT,UTC\nAAA,UTC\n")
    with duckdb.connect() as db:
        db.execute("""create table times as select '2025-01' period,'N123A' tail,0 Cancelled,0 Diverted,
                0 DivAirportLandings,0 TaxiIn,0 TaxiOut,st latest,fin-st ActualElapsedTime,fin-st AirTime,*
                from (values (2,1,100),(3,20,30),(4,98,110)) v(csv_row,st,fin)""")
        db.execute("create table movement as select * from times where csv_row>2")
        db.execute("""create table legs as select 'AAA' Origin,'AAA' Dest,period,csv_row,st WheelsOff,
        if(fin=100,140,fin) WheelsOn from times""")
        assert witnesses(db, tmp_path) == {
            "pairs": 1,
            "both_wheels_clocks_match": 1,
            "maximum_shared_minutes": 10,
        }


def test_cause_flags_are_distinct(tmp_path):
    from scripts.rotations import attribution

    with duckdb.connect() as db:
        db.execute("""create table legs as select '2024-01' period,'AA' Reporting_Airline,0 Cancelled,
        0 Diverted,20 ArrDelay,1 ArrDel15,10 DepDelay,0 WeatherDelay,0 SecurityDelay,0 LateAircraftDelay,*
        from (values (2,10,10),(3,20,0),(4,0,0),(5,null,0)) v(csv_row,CarrierDelay,NASDelay)""")
        attribution(db, tmp_path)
        assert db.execute(
            "select allocation from read_parquet(?) order by csv_row", [str(tmp_path / "allocation.parquet")]
        ).fetchall() == [("compatible",), ("nas_floor",), ("zero",), ("missing",)]
