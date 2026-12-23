import duckdb
import pytest

from scripts.rotation_impact_proof import analyze, solver_check


def fixture(db):
    db.execute("""create table times(period varchar, csv_row integer, LateAircraftDelay integer,
        sched integer, ArrDelay integer, CRSElapsedTime integer)""")
    db.execute("insert into times values ('p',1,0,100,20,30), ('p',2,15,140,0,30)")
    db.execute("""create table comparison(period varchar, csv_row integer, mapped boolean, changed boolean,
        LateAircraftDelay integer, before_previous_period varchar, before_previous_row integer,
        after_previous_period varchar, after_previous_row integer, before_screen varchar, after_screen varchar,
        before_cap integer, after_cap integer, before_min_turn integer, after_min_turn integer)""")
    db.execute(
        "insert into comparison values ('p',2,true,true,15,null,null,'p',1,'boundary','conditional',null,20,null,5)"
    )


def test_conditional_arithmetic_and_changed_key():
    solver_check()
    with duckdb.connect() as db:
        fixture(db)
        counts, groups = analyze(db)
        assert counts["predecessor_changed"] == 1
        assert counts["delayed_changed"] == 1
        assert groups == []


def test_both_conditional_groups_and_missing_schedule():
    with duckdb.connect() as db:
        fixture(db)
        db.execute(
            "update comparison set before_previous_period='p',before_previous_row=1,before_screen='conditional',before_cap=20,before_min_turn=5"
        )
        counts, groups = analyze(db)
        assert counts["changed_both_conditional"] == 1
        assert counts["predecessor_changed"] == 0
        assert groups == [(True, False, False, 1, 15)]
    with duckdb.connect() as db:
        fixture(db)
        db.execute("update times set sched=null where csv_row=1")
        db.execute("update comparison set after_min_turn=null")
        analyze(db)


@pytest.mark.parametrize(
    "mutation",
    [
        "update comparison set after_cap=19",
        "update comparison set after_min_turn=null",
        "update comparison set after_previous_row=99",
        "update comparison set LateAircraftDelay=16",
        "insert into comparison select * from comparison",
        "insert into times select * from times where csv_row=1",
    ],
)
def test_rejects_bad_arithmetic_and_keys(mutation):
    with duckdb.connect() as db:
        fixture(db)
        db.execute(mutation)
        with pytest.raises(ValueError):
            analyze(db)
