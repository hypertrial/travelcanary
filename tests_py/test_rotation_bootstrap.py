import csv
import datetime

import duckdb

from scripts.rotation_bootstrap import analyze, paired_bootstrap
from scripts.rotation_schedule import run


def test_paired_resampling_and_single_date():
    days = [(1, 0, 1, 1, 0), (3, 3, 0, 0, 3)]
    assert paired_bootstrap(days, draws=100, seed=7) == (-1.0, 1.0)
    assert paired_bootstrap(days, draws=100, seed=7) == paired_bootstrap(days, draws=100, seed=7)
    assert paired_bootstrap(days[:1]) == (None, None)


def test_matched_denominators_crossings_and_disruptions(tmp_path):
    db = duckdb.connect()
    db.execute("""CREATE TABLE legs(FlightDate DATE, Reporting_Airline VARCHAR, Origin VARCHAR,
        Dest VARCHAR, CRSDepTime INTEGER, CRSElapsedTime INTEGER, Cancelled INTEGER,
        Diverted INTEGER, DepDelay INTEGER, ActualElapsedTime INTEGER, ArrDelay INTEGER,
        TaxiOut INTEGER, TaxiIn INTEGER, AirTime INTEGER)""")
    db.executemany(
        "INSERT INTO legs VALUES (?, 'AA', 'JFK', 'LAX', 900, ?, ?, ?, 0, ?, ?, ?, 5, 90)",
        [
            (datetime.date(2023, 1, 2), 100, 0, 0, 100, 0, 5),
            (datetime.date(2024, 1, 1), 120, 0, 0, 119, -1, 10),
            (datetime.date(2024, 1, 8), 90, 0, 0, 104, 15, None),
            (datetime.date(2024, 1, 8), 90, 1, 0, 104, 15, 5),
            (datetime.date(2024, 1, 8), 90, 0, 1, 104, 15, 5),
        ],
    )
    run(db, tmp_path / "scratch")
    analyze(db, tmp_path / "out", draws=50, seed=1)
    with (tmp_path / "out/scenario_rates.csv").open() as f:
        rates = list(csv.DictReader(f))
    row = next(r for r in rates if r["scenario"] == "prior_median")
    assert (row["flights"], row["observed_late"], row["scenario_late"]) == ("2", "1", "1")
    assert (row["newly_late"], row["newly_on_time"]) == ("1", "1")
    assert not any(r["scenario"] == "peer_median" for r in rates)
    with (tmp_path / "out/duration_changes.csv").open() as f:
        change = next(csv.DictReader(f))
    assert change["taxi_flights"] == "1"
    assert float(change["taxi_change_minutes"]) == 5
    with (tmp_path / "out/disruptions.csv").open() as f:
        disruptions = list(csv.DictReader(f))
    current = next(r for r in disruptions if r["year"] == "2024")
    assert (current["cancelled"], current["diverted"], current["both"]) == ("1", "1", "0")
