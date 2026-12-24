import duckdb
import pytest

from scripts.impact_report import check_cohort


def test_missing_unaffected_key_and_invented_excess():
    with duckdb.connect() as db:
        db.execute("""create table baseline as select '2026-01' period, 2 csv_row, 5 LateAircraftDelay,
        2 before_cap, 2 after_cap, '2026-01' before_previous_period, 1 before_previous_row,
        '2026-01' after_previous_period, 1 after_previous_row""")
        db.execute("""create table sensitivity as select period,csv_row,5 as minutes,scenario,
        '2026-01_1' previous,2 cap,3 excess from baseline cross join
        (values ('reported'),('island'),('joint'),('tracked_mainland_only')) s(scenario)""")
        data = {
            s: dict(
                records=1,
                recorded_minutes=5,
                conditional=1,
                exceeded=1,
                excess_minutes=3,
                unresolved_minutes=0,
                changed_previous=0,
            )
            for s in ("reported", "island", "joint", "tracked_mainland_only")
        }
        check_cohort(db, data)
        db.execute("update sensitivity set excess=2 where scenario='joint'")
        with pytest.raises(ValueError, match="invalid scenario"):
            check_cohort(db, data)
        db.execute("delete from sensitivity")
        with pytest.raises(ValueError, match="cohort mismatch"):
            check_cohort(db, data)


def test_output_receipt_rejects_changed_value_and_missing_or_extra_files(tmp_path):
    from aviation.archive import filehash
    from scripts.impact_report import verify_outputs

    path = tmp_path / "strata.csv"
    path.write_text("carrier,records\nAS,10\n")
    receipt = {"outputs": {path.name: filehash(path)}}
    verify_outputs(tmp_path, receipt, {path.name})
    for invalid in [
        {},
        {"outputs": [path.name]},
        {"outputs": {}},
        {"outputs": {**receipt["outputs"], "other": "digest"}},
    ]:
        with pytest.raises(ValueError, match="inventory"):
            verify_outputs(tmp_path, invalid, {path.name})
    path.write_text("carrier,records\nAA,10\n")
    with pytest.raises(ValueError, match="digest"):
        verify_outputs(tmp_path, receipt, {path.name})
    path.unlink()
    with pytest.raises(ValueError, match="digest"):
        verify_outputs(tmp_path, receipt, {path.name})


def test_stale_registry_headlines_rejected():
    from scripts.impact_report import check_registry_counts

    with duckdb.connect() as db:
        db.execute("create table requests as select 'target' as role, 'available' as snapshot")
        db.execute("create table strata as select 2 registry_missing")
        context = {"counts": {"target_available": 1}}
        identity = {"registry_missing_rows": 2}
        check_registry_counts(db, context, identity)
        with pytest.raises(ValueError, match="dated coverage"):
            check_registry_counts(db, {"counts": {"target_available": 2}}, identity)
        with pytest.raises(ValueError, match="registry missing"):
            check_registry_counts(db, context, {"registry_missing_rows": 1})
