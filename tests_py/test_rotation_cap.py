import duckdb

from scripts.rotation_bounds import calculate
from scripts.rotation_cap import audit, solver_check


def test_audit_reconstructs_and_detects_tampering(tmp_path):
    with duckdb.connect() as db:
        db.execute("""create table times as select '2025-01' period,'N123' tail,0 Cancelled,
          0 Diverted,* from (values (1,-4,10,5,10,0),(2,0,30,5,30,5),
          (3,0,50,5,50,9)) v(csv_row,ArrDelay,sched,CRSElapsedTime,st,LateAircraftDelay)""")
        db.execute("""create table links as select 'N123' tail,'2025-01' period,* from (values
          (0,1,10,null,null,'recorded_boundary'),(0,2,30,'2025-01',1,'same_airport'),
          (1,1,70,null,null,'recorded_boundary'),(1,2,90,'2025-01',1,'same_airport'),
          (0,3,50,null,null,'recorded_boundary'))
          v(scenario,csv_row,start_min,previous_period,previous_row,location_screen)""")
        db.execute("create table tails as select 'N123' tail,'feasible' status")
        calculate(db, tmp_path)
        db.execute(
            "create table observed_candidates as select * from read_parquet(?)",
            [str(tmp_path / "candidates.parquet")],
        )
        db.execute(
            "create table observed_bounds as select * from read_parquet(?)",
            [str(tmp_path / "bounds.parquet")],
        )
        result = audit(db)
        assert result == {
            "candidates_expected": 3,
            "candidates_missing": 0,
            "candidates_extra_or_incorrect": 0,
            "reports_expected": 2,
            "bounds_missing": 0,
            "bounds_extra_or_incorrect": 0,
        }
        db.execute("update observed_bounds set turn_max=turn_max+1 where csv_row=2")
        db.execute("delete from observed_candidates where csv_row=3")
        # Audit uses temp tables; clear them to model a fresh run.
        db.execute("drop table expected_bounds")
        db.execute("drop table expected")
        result = audit(db)
        assert result["candidates_missing"] == 1
        assert result["bounds_missing"] == result["bounds_extra_or_incorrect"] == 1


def test_solver_proves_clamp_and_range():
    assert solver_check() == {"clamp": "unsat", "range_extension": "unsat"}
