import csv

import duckdb
import pytest

from scripts.rotation_exceptions import reconcile, summarize


def test_exception_dimensions_and_reconciliation(tmp_path):
    db = duckdb.connect()
    db.execute("""create table legs(period varchar, Cancelled int, Diverted int,
        ArrDelay int, ArrDel15 int, DivAirportLandings int, Tail_Number varchar,
        Div1TailNum varchar, Div2TailNum varchar, DepDelay int, ActualElapsedTime int,
        CRSElapsedTime int, TaxiOut int, TaxiIn int, AirTime int)""")
    db.executemany(
        "insert into legs values (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
        [
            ("2024-01", 0, 0, 20, 1, 9, "N123", "N456", None, 10, 70, 60, 10, 5, 55),
            ("2024-01", 0, 0, 20, 1, None, None, "N123", None, None, 70, 60, 10, 5, 54),
            ("2024-01", 1, 1, None, None, 0, "bad", None, None, None, None, None, None, None, None),
        ],
    )
    path = tmp_path / "input.parquet"
    db.execute("copy legs to ? (format parquet)", [str(path)])
    db.execute("drop table legs")
    rows = summarize(db, [path])
    assert (
        "2024-01",
        "late",
        "code_9_review",
        "eligible_format",
        "different_diversion_tail",
        "consistent",
        "consistent",
        1,
    ) in rows
    assert (
        "2024-01",
        "late",
        "unknown",
        "missing",
        "diversion_tail_main_unknown",
        "unknown",
        "mismatch",
        1,
    ) in rows
    assert (
        "2024-01",
        "unknown_status",
        "no_recorded_landing",
        "other_format",
        "no_diversion_tail",
        "unknown",
        "unknown",
        1,
    ) in rows
    rules = tmp_path / "populations.csv"
    with rules.open("w", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(["period", "population", "exception_screen", "rows"])
        writer.writerows([(r[0], r[1], r[2], r[-1]) for r in rows])
    reconcile(rows, rules)
    rules.write_text("period,population,exception_screen,rows\n2024-01,late,unknown,2\n")
    with pytest.raises(ValueError, match="differ"):
        reconcile(rows, rules)
