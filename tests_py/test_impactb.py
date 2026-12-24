import duckdb
import pytest

from scripts.impactb import classify


def setup(db):
    db.execute("""create table times(period varchar,csv_row int,carrier varchar,FlightDate date,
      Origin varchar,Dest varchar,tail varchar,LateAircraftDelay int,Cancelled int,Diverted int)""")
    db.execute("""create table bounds(period varchar,csv_row int,tail varchar,LateAircraftDelay int,
      tail_status varchar,candidates int,boundaries int,location_gaps int,location_unknown int,
      missing_cap int,cap_min int,cap_max int,turn_min int,turn_max int)""")
    db.execute("""insert into times values ('2025-01',1,'AS','2025-01-01','A','B','N1',20,0,0),
      ('2025-01',2,'AS','2025-01-01','A','B','N2',20,0,0),
      ('2025-01',3,'AS','2025-01-01','A','B','N3',null,0,0),
      ('2025-01',4,'AS','2025-01-01','A','B','N4',0,0,0)""")
    db.execute("""insert into bounds values ('2025-01',1,'N1',20,'feasible',2,0,0,0,0,5,10,1,2),
      ('2025-01',2,'N2',20,'feasible',1,0,1,0,0,5,5,1,1)""")


def test_conditional_ranges_and_incomplete_screen():
    with duckdb.connect() as db:
        setup(db)
        classify(db)
        assert db.execute(
            "select screen,unsupported_min,unsupported_max from results order by csv_row"
        ).fetchall() == [
            ("positive_exceeds_all_caps", 10, 15),
            ("positive_incomplete", None, None),
            ("delay_missing", None, None),
            ("nonpositive", None, None),
        ]


def test_mismatched_bounds_rejected():
    with duckdb.connect() as db:
        setup(db)
        db.execute("update bounds set LateAircraftDelay=1 where csv_row=1")
        with pytest.raises(ValueError, match="mismatch"):
            classify(db)


def test_full_run_writes_sample_and_matches_control(tmp_path):
    from scripts.impactb import run

    data = tmp_path / "data"
    for folder in ("rotations-v1", "rotation-bounds-checked", "impact-v1"):
        (data / folder).mkdir(parents=True)
    with duckdb.connect() as db:
        setup(db)
        db.execute("copy times to ? (format parquet)", [str(data / "rotations-v1/times.parquet")])
        db.execute(
            "copy bounds to ? (format parquet)", [str(data / "rotation-bounds-checked/bounds.parquet")]
        )
        db.execute(
            "copy bounds to ? (format parquet)", [str(data / "rotation-bounds-checked/candidates.parquet")]
        )
    (data / "rotation-bounds-checked/summary.json").write_text("{}")
    (data / "impact-v1/protocol.txt").write_text("test")
    out = tmp_path / "out"
    result = run(data, out)
    assert result["rows"] == 4
    assert result["conditional_recorded_positive_screen_bounds"]["lower_count"] == 1
    with duckdb.connect() as db:
        assert (
            db.execute("select count(*) from read_parquet(?)", [str(out / "sample.parquet")]).fetchone()[0]
            == 4
        )
        assert db.execute(
            "select case_row,control_row from read_parquet(?)", [str(out / "priority_controls.parquet")]
        ).fetchall() == [(1, 4)]
