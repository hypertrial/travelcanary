import duckdb

from scripts.rotation_alternatives import alternatives, attribution


def test_attribution_preserves_missing_negative_and_exceptions(tmp_path):
    with duckdb.connect() as db:
        db.execute("""create table legs as select '2025-01' period,'AA' Reporting_Airline,
        0 Cancelled,0 Diverted,20 ArrDelay,1 ArrDel15,10 DepDelay,0 WeatherDelay,
        0 SecurityDelay,0 LateAircraftDelay,* from (values
        (2,10,10,0),(3,null,10,0),(4,-1,21,9),(5,20,0,null))
        v(csv_row,CarrierDelay,NASDelay,DivAirportLandings)""")
        attribution(db, tmp_path)
        rows = db.execute(
            """select conservation,CarrierDelay_screen,NASDelay_screen,
        CarrierDelay_fraction,exception_screen,nas_conditional,rule_edition
        from read_parquet(?) order by csv_row""",
            [str(tmp_path / "attribution.parquet")],
        ).fetchall()
        assert rows[0] == (
            "equal",
            "within_arrival",
            "within_arrival",
            0.5,
            "no_recorded_intermediate_landing",
            "within_conditional_floor",
            "39",
        )
        assert rows[1][0:2] == ("unknown", "unknown")
        assert rows[2][0:3] == ("negative", "negative", "above_arrival")
        assert rows[2][3:5] == (None, "possible_exception")
        assert rows[3][4:6] == ("unknown", "below_conditional_floor")


def test_scenarios_preserve_ties_gaps_and_unknown(tmp_path):
    with duckdb.connect() as db:
        db.execute("""create table times as select '2025-01' period,'N123A' tail,0 Cancelled,
        0 Diverted,10 ActualElapsedTime,0 ArrDelay,10 CRSElapsedTime,st sched,st latest,fin lastfin,*
        from (values (2,'AAA','BBB',10,20,0),(3,'CCC','AAA',20,30,0),
        (4,'BBB','AAA',20,30,5)) v(csv_row,Origin,Dest,st,fin,LateAircraftDelay)""")
        alternatives(db, tmp_path)
        rows = db.execute(
            """select candidate_rank,previous_row,candidate_screen,swap_or_unobserved_gap
        from read_parquet(?) order by candidate_rank""",
            [str(tmp_path / "predecessor_scenarios.parquet")],
        ).fetchall()
        assert rows == [
            (1, 3, "order_ambiguous", "unknown"),
            (2, 2, "recorded_candidate", "unknown"),
            (3, None, "outside_recorded_window", "unknown"),
        ]
