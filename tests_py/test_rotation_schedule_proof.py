import datetime

import duckdb
import pytest

from scripts.rotation_schedule_proof import verify


def test_exact_quantiles_classification_and_conservation(tmp_path):
    db = duckdb.connect()
    db.execute("""CREATE TABLE legs(FlightDate DATE, Reporting_Airline VARCHAR, Origin VARCHAR,
        Dest VARCHAR, CRSDepTime INTEGER, CRSElapsedTime INTEGER, Cancelled INTEGER,
        Diverted INTEGER, DepDelay INTEGER, ActualElapsedTime INTEGER, ArrDelay INTEGER,
        TaxiOut INTEGER, TaxiIn INTEGER, AirTime INTEGER)""")
    rows = []
    for duration in (100, 101, 105, 110):
        rows.append(
            (datetime.date(2023, 1, 2), "AA", "JFK", "LAX", 900, duration, 0, 0, 0, 115, 15, 5, 5, 105)
        )
    for elapsed in (117, 118, 119):
        rows.append(
            (datetime.date(2024, 1, 1), "AA", "JFK", "LAX", 900, 120, 0, 0, 0, elapsed, 0, 5, 5, elapsed - 10)
        )
    db.executemany("INSERT INTO legs VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)", rows)
    result = verify(db, tmp_path)
    assert result == {"cells": 2, "matched_flights": 3, "carrier_years": 1, "frozen_compared": False}
    assert db.execute(
        "SELECT median10, p10_10, p90_10 FROM independent_cells WHERE year=2023"
    ).fetchone() == (1030, 1003, 1085)
    assert db.execute("SELECT adjusted FROM independent_matched ORDER BY ActualElapsedTime").fetchall() == [
        (0,),
        (1,),
        (1,),
    ]


def test_frozen_output_disagreement_is_rejected(tmp_path):
    db = duckdb.connect()
    db.execute("""CREATE TABLE legs(FlightDate DATE, Reporting_Airline VARCHAR, Origin VARCHAR,
        Dest VARCHAR, CRSDepTime INTEGER, CRSElapsedTime INTEGER, Cancelled INTEGER,
        Diverted INTEGER, DepDelay INTEGER, ActualElapsedTime INTEGER, ArrDelay INTEGER,
        TaxiOut INTEGER, TaxiIn INTEGER, AirTime INTEGER)""")
    db.execute("INSERT INTO legs VALUES ('2023-01-02','AA','JFK','LAX',900,100,0,0,0,115,15,5,5,105)")
    frozen = tmp_path / "frozen"
    verify(db, frozen)
    db.execute(
        f"COPY (SELECT * REPLACE (current_n + 1 AS current_n) FROM schedule_benchmarks) TO '{frozen / 'schedule_benchmarks.parquet'}' (FORMAT PARQUET)"
    )
    with pytest.raises(ValueError, match="Frozen benchmarks differs"):
        verify(db, tmp_path / "new", frozen)


def test_frozen_crude_rate_disagreement_is_rejected(tmp_path):
    db = duckdb.connect()
    db.execute("""CREATE TABLE legs(FlightDate DATE, Reporting_Airline VARCHAR, Origin VARCHAR,
        Dest VARCHAR, CRSDepTime INTEGER, CRSElapsedTime INTEGER, Cancelled INTEGER,
        Diverted INTEGER, DepDelay INTEGER, ActualElapsedTime INTEGER, ArrDelay INTEGER,
        TaxiOut INTEGER, TaxiIn INTEGER, AirTime INTEGER)""")
    db.execute(
        "INSERT INTO legs VALUES ('2023-01-02','AA','JFK','LAX',900,100,0,0,0,115,15,5,5,105), ('2024-01-01','AA','JFK','LAX',900,100,0,0,0,115,15,5,5,105)"
    )
    frozen = tmp_path / "frozen"
    verify(db, frozen)
    db.execute(
        f"COPY (SELECT * REPLACE (0.5 AS prior_median_late_rate) FROM schedule_observed) TO '{frozen / 'schedule_observed.parquet'}' (FORMAT PARQUET)"
    )
    with pytest.raises(ValueError, match="Frozen observed differs"):
        verify(db, tmp_path / "new", frozen)
