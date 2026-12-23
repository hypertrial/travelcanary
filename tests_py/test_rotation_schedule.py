import datetime

import duckdb
import pytest

from scripts.rotation_schedule import run


def test_matched_schedule_and_sensitivity(tmp_path):
    db = duckdb.connect()
    db.execute("""CREATE TABLE legs(FlightDate DATE, Reporting_Airline VARCHAR, Origin VARCHAR,
        Dest VARCHAR, CRSDepTime INTEGER, CRSElapsedTime INTEGER, Cancelled INTEGER,
        Diverted INTEGER, DepDelay INTEGER, ActualElapsedTime INTEGER, ArrDelay INTEGER,
        TaxiOut INTEGER, TaxiIn INTEGER, AirTime INTEGER)""")
    rows = []
    # Same weekday and band across years; current schedule reduces the observed late rate.
    for carrier, past, current in (("AA", 100, 120), ("BB", 110, 110)):
        for date, scheduled in (
            (datetime.date(2023, 1, 2), past),
            (datetime.date(2024, 1, 1), current),
            (datetime.date(2024, 1, 8), current),
        ):
            rows.append(
                (date, carrier, "JFK", "LAX", 900, scheduled, 0, 0, 0, 119, 119 - scheduled, 10, 9, 100)
            )
    # A cancelled flight must not enter the matched complete-case population.
    rows.append((datetime.date(2024, 1, 1), "AA", "JFK", "LAX", 900, 120, 1, 0, 0, 119, -1, 10, 9, 100))
    db.executemany("INSERT INTO legs VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)", rows)
    summary = run(db, tmp_path)
    assert summary["eligible_flights"] == 6
    assert summary["matched_flights"] == 4
    assert summary["unmatched_flights"] == 2
    bench = db.execute(
        "SELECT prior_n, prior_median_minutes, peer_n, peer_median_minutes FROM schedule_benchmarks WHERE year=2024 AND Reporting_Airline='AA'"
    ).fetchone()
    assert bench == (1, 100, 2, 110)
    observed = db.execute(
        "SELECT observed_late_rate, prior_median_late_rate, dates, observed_date_cluster_se FROM schedule_observed WHERE Reporting_Airline='AA'"
    ).fetchone()
    assert observed == (0, 1, 2, 0)
    assert db.execute("SELECT count(*) FROM schedule_standardized").fetchone()[0] == 2
    assert (tmp_path / "schedule_benchmarks.parquet").exists()
    assert (tmp_path / "schedule_standardized.csv").exists()


def test_pairwise_support_survives_absent_all_carrier_overlap(tmp_path):
    db = duckdb.connect()
    db.execute("""CREATE TABLE legs(FlightDate DATE, Reporting_Airline VARCHAR, Origin VARCHAR,
        Dest VARCHAR, CRSDepTime INTEGER, CRSElapsedTime INTEGER, Cancelled INTEGER,
        Diverted INTEGER, DepDelay INTEGER, ActualElapsedTime INTEGER, ArrDelay INTEGER,
        TaxiOut INTEGER, TaxiIn INTEGER, AirTime INTEGER)""")
    rows = []
    for carrier, origin in (("AA", "JFK"), ("BB", "JFK"), ("CC", "BOS")):
        for date in (datetime.date(2023, 1, 2), datetime.date(2024, 1, 1)):
            rows.append((date, carrier, origin, "LAX", 900, 100, 0, 0, 0, 115, 15, 5, 10, 100))
    db.executemany("INSERT INTO legs VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)", rows)
    summary = run(db, tmp_path)
    assert summary["standardized_carrier_years"] == 0
    assert db.execute(
        "SELECT carrier_a, carrier_b, observed_a, counterfactual_b FROM schedule_pairwise"
    ).fetchall() == [("AA", "BB", 1, 1)]
    assert db.execute(
        "SELECT observed_date_cluster_se FROM schedule_observed WHERE Reporting_Airline='CC'"
    ).fetchone() == (None,)


def test_quantile_interpolation_noise_preserves_inclusive_threshold(tmp_path):
    db = duckdb.connect()
    db.execute("""CREATE TABLE legs(FlightDate DATE, Reporting_Airline VARCHAR, Origin VARCHAR,
        Dest VARCHAR, CRSDepTime INTEGER, CRSElapsedTime INTEGER, Cancelled INTEGER,
        Diverted INTEGER, DepDelay INTEGER, ActualElapsedTime INTEGER, ArrDelay INTEGER,
        TaxiOut INTEGER, TaxiIn INTEGER, AirTime INTEGER)""")
    db.executemany(
        "INSERT INTO legs VALUES (?, 'AA', 'JFK', 'LAX', 900, ?, 0, 0, 0, ?, 0, 5, 5, 20)",
        [
            (datetime.date(2023, 1, 2), 1, 30),
            (datetime.date(2023, 1, 2), 21, 30),
            (datetime.date(2024, 1, 1), 30, 34),
        ],
    )
    run(db, tmp_path)
    row = db.execute("SELECT prior_p90_minutes, prior_p90_late FROM schedule_matched").fetchone()
    assert row[0] == pytest.approx(19)
    assert row[1] == 1
