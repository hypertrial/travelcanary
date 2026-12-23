import duckdb
import pytest

from scripts.rotation_bounds import calculate


def test_all_candidates_and_missing_ranges(tmp_path):
    with duckdb.connect() as db:
        db.execute("""create table times as select '2025-01' period,'N123' tail,0 Cancelled,
            0 Diverted,* from (values (1,0,10,5,10,0),(2,0,20,5,20,0),
            (3,7,30,5,30,0),(4,9,40,5,40,0))
            v(csv_row,ArrDelay,sched,CRSElapsedTime,st,LateAircraftDelay)""")
        db.execute("update times set LateAircraftDelay=7 where csv_row=3")
        db.execute("update times set LateAircraftDelay=9 where csv_row=4")
        db.execute("""create table links as select 'N123' tail,'2025-01' period,* from (values
            (0,1,10,null,null,'recorded_boundary'),(0,2,20,null,null,'recorded_boundary'),
            (0,3,30,'2025-01',1,'same_airport'),(1,1,10,null,null,'recorded_boundary'),
            (1,2,20,null,null,'recorded_boundary'),(1,3,30,'2025-01',2,'location_gap'),
            (0,4,40,'2025-01',3,'same_airport'),(1,4,40,null,null,'recorded_boundary'))
            v(scenario,csv_row,start_min,previous_period,previous_row,location_screen)""")
        db.execute("create table tails as select 'N123' tail,'feasible' status")
        calculate(db, tmp_path)
        rows = db.execute(
            """select csv_row,candidates,boundaries,location_gaps,missing_cap,
            cap_min,cap_max,turn_min,turn_max from read_parquet(?) order by csv_row""",
            [str(tmp_path / "bounds.parquet")],
        ).fetchall()
        assert rows == [(3, 2, 0, 1, 0, 0, 0, 12, 22), (4, 2, 1, 0, 1, None, None, None, None)]


def test_duplicate_record_identity_rejected(tmp_path):
    with duckdb.connect() as db:
        db.execute("create table times as select '2025-01' period, 1 csv_row from range(2)")
        with pytest.raises(ValueError, match="duplicate record identities"):
            calculate(db, tmp_path)


def test_fold_clocks_are_preserved_for_both_legs(tmp_path):
    with duckdb.connect() as db:
        db.execute("""create table times as select '2025-01' period,'N123' tail,0 Cancelled,
          0 Diverted,* from (values (1,0,10,5,10,0),(2,0,30,5,30,5))
          v(csv_row,ArrDelay,sched,CRSElapsedTime,st,LateAircraftDelay)""")
        db.execute("""create table links as select 'N123' tail,'2025-01' period,* from (values
          (0,1,10,null,null,'recorded_boundary'),(0,2,30,'2025-01',1,'same_airport'),
          (1,1,10,null,null,'recorded_boundary'),(1,2,90,'2025-01',1,'same_airport'),
          (2,1,70,null,null,'recorded_boundary'),(2,2,90,'2025-01',1,'same_airport'))
          v(scenario,csv_row,start_min,previous_period,previous_row,location_screen)""")
        db.execute("create table tails as select 'N123' tail,'feasible' status")
        calculate(db, tmp_path)
        assert db.execute(
            "select candidates,turn_min,turn_max from read_parquet(?)", [str(tmp_path / "bounds.parquet")]
        ).fetchone() == (3, 20, 80)
