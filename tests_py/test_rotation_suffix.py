import json

import duckdb

from scripts.rotation_suffix import analyze


def test_scenario_counts_resolved_new_and_changed_collisions(tmp_path):
    with duckdb.connect() as db:
        db.execute("""create table legs as select '2026-03' period, 0 Cancelled,0 Diverted,
            0 DivAirportLandings,30 ActualElapsedTime, * from (values
            (1, date '2026-03-01','AS','N492AS','HNL','OGG'),
            (2, date '2026-03-01','AS','N492AS','SEA','PDX'),
            (3, date '2026-03-01','AS','N492HA','HNL','OGG'),
            (4, date '2026-03-01','AS','N492AS','OGG','HNL'),
            (5, date '2026-10-03','AS','N492AS','HNL','OGG')
            ) v(csv_row,FlightDate,Reporting_Airline,Tail_Number,Origin,Dest)""")
        db.execute("""create table times as select period,csv_row,100 st,100 latest,130 fin,
            5 TaxiOut,5 TaxiIn,20 AirTime from legs""")
        db.execute("""create table air_evidence as select '2026-03' a_month,1 a_row,
            '2026-03' b_month,2 b_row,true clocks_agree""")
        analyze(db, tmp_path)
        result = json.loads((tmp_path / "summary.json").read_text())
        assert result["eligible_relabelled"] == 2
        assert result["resolved_pairs"] == 4
        assert result["new_pairs"] == 2
        assert result["unchanged_pairs"] == 1
        assert result["existing_evidence_resolved"] == 1
        assert result["existing_evidence_resolved_clocks_agree"] == 1
