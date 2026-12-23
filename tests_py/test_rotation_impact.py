import duckdb
import pytest

from scripts.rotation_impact import analyze


def fixture(db):
    db.execute("""create table times(period varchar, csv_row integer, tail varchar, carrier varchar,
        Origin varchar, Dest varchar, FlightDate date, st integer, latest integer, fin integer,
        TaxiOut integer, TaxiIn integer, AirTime integer, ActualElapsedTime integer, Cancelled integer,
        Diverted integer, DivAirportLandings integer, ArrDelay integer, LateAircraftDelay integer,
        sched integer, CRSElapsedTime integer, lastfin integer)""")
    db.executemany(
        "insert into times values (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
        [
            (
                "2026-01",
                1,
                "N1HA",
                "HA",
                "HNL",
                "OGG",
                "2026-01-01",
                0,
                0,
                10,
                0,
                0,
                10,
                10,
                0,
                0,
                0,
                20,
                0,
                0,
                10,
                10,
            ),
            (
                "2026-01",
                2,
                "N1AS",
                "AS",
                "OGG",
                "HNL",
                "2026-01-01",
                20,
                20,
                30,
                0,
                0,
                10,
                10,
                0,
                0,
                0,
                10,
                15,
                20,
                10,
                30,
            ),
        ],
    )
    db.execute("""create table mapping(registration varchar, period varchar, row integer,
        start integer, "end" integer, changed boolean)""")
    db.executemany(
        "insert into mapping values (?,?,?,?,?,?)",
        [("N1HA", "2026-01", 1, 0, 10, False), ("N1HA", "2026-01", 2, 20, 30, True)],
    )


def test_scenario_changes_predecessor_and_conditional_arithmetic():
    with duckdb.connect() as db:
        fixture(db)
        analyze(db)
        assert db.execute(
            "select before_screen,after_screen,after_cap,after_min_turn from comparison"
        ).fetchone() == ("boundary", "conditional", 20, 5)


def test_unmapped_intervening_record_becomes_predecessor():
    with duckdb.connect() as db:
        fixture(db)
        db.execute("""insert into times select period,3,tail,carrier,Origin,Dest,FlightDate,
            15,15,19,TaxiOut,TaxiIn,4,4,Cancelled,Diverted,DivAirportLandings,
            ArrDelay,0,15,4,19 from times where csv_row=1""")
        analyze(db)
        assert db.execute("select after_screen,after_previous_row from comparison").fetchone() == (
            "conditional",
            3,
        )


def test_duplicate_mapping_rejected():
    with duckdb.connect() as db:
        fixture(db)
        db.execute("insert into mapping select * from mapping where row=1")
        with pytest.raises(ValueError, match="duplicate"):
            analyze(db)


def test_location_gap_does_not_get_a_cap():
    with duckdb.connect() as db:
        fixture(db)
        db.execute("update times set Origin='KOA' where csv_row=2")
        analyze(db)
        assert db.execute("select after_screen,after_cap from comparison").fetchone() == (
            "location_gap",
            None,
        )


def test_overlap_does_not_get_a_cap():
    with duckdb.connect() as db:
        fixture(db)
        db.execute("update times set st=5,latest=5,fin=15,lastfin=15 where csv_row=2")
        db.execute('update mapping set start=5,"end"=15 where row=2')
        analyze(db)
        assert db.execute("select after_screen,after_cap from comparison").fetchone() == ("overlap", None)


def test_unchanged_as_only_leg_is_in_before_population():
    with duckdb.connect() as db:
        fixture(db)
        db.execute("""insert into times select period,3,tail,carrier,'HNL','OGG','2025-12-31',
            1,1,11,TaxiOut,TaxiIn,10,10,Cancelled,Diverted,DivAirportLandings,
            25,0,1,10,11 from times where csv_row=2""")
        analyze(db)
        assert db.execute(
            "select before_screen,before_previous_row,before_cap from comparison"
        ).fetchone() == ("conditional", 3, 25)


def test_cancelled_positive_target_remains_in_coverage():
    with duckdb.connect() as db:
        fixture(db)
        db.execute("""insert into times select period,3,tail,carrier,Origin,Dest,FlightDate,
            40,40,50,TaxiOut,TaxiIn,10,10,1,Diverted,DivAirportLandings,
            ArrDelay,5,40,10,50 from times where csv_row=1""")
        analyze(db)
        assert db.execute("select before_screen,after_screen from comparison where csv_row=3").fetchone() == (
            "target_unknown_or_cancelled",
            "target_unknown_or_cancelled",
        )


def test_unknown_arrival_is_not_silently_skipped():
    with duckdb.connect() as db:
        fixture(db)
        db.execute("""insert into times select period,3,tail,carrier,Origin,Dest,FlightDate,
            15,15,null,TaxiOut,TaxiIn,null,null,Cancelled,Diverted,DivAirportLandings,
            ArrDelay,0,15,4,null from times where csv_row=1""")
        analyze(db)
        assert db.execute("select after_screen from comparison").fetchone()[0] == "incomplete_prior_interval"
