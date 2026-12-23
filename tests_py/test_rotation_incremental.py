import json

import duckdb
import pytest

from scripts.rotation_incremental import run


def fixture(root):
    root.mkdir()
    with duckdb.connect() as db:
        for month, rows in [
            ("2025-01", "(1, DATE '2025-01-31', 100), (2, DATE '2025-01-31', 120)"),
            ("2025-02", "(3, DATE '2025-02-01', 200)"),
        ]:
            db.execute(
                f"""copy (select '{month}' period, csv_row, FlightDate,
                'AA' Reporting_Airline, 'AAA' Origin, 'BBB' Dest, 900 CRSDepTime,
                duration CRSElapsedTime, 0 Cancelled, 0 Diverted, 0 DepDelay,
                duration ActualElapsedTime, 0 ArrDelay
                from (values {rows}) v(csv_row,FlightDate,duration)) to ? (format parquet)""",
                [str(root / f"{month}.parquet")],
            )
        db.execute(
            """copy (select * from (values
            ('2025-01',1,'N1',28972780,0,0), ('2025-01',2,'N1',28972790,0,0),
            ('2025-02',3,'N1',28972810,0,0), ('2025-02',4,'N2',28972811,0,0))
            v(period,csv_row,tail,st,Cancelled,Diverted)) to ? (format parquet)""",
            [str(root / "times.parquet")],
        )


def test_cross_month_and_rebuild_after_revision(tmp_path):
    root = tmp_path / "input"
    fixture(root)
    result = run(root, tmp_path / "first", expected_months=2)
    assert result["status"] == "passed"
    assert result["cross_source_month_edges"] == 1
    assert result["edge_rows"] == 4
    assert result["edge_difference_rows"] == result["schedule_difference_rows"] == 0
    # Rebuild after a late revision to both the start and a schedule duration.
    with duckdb.connect() as db:
        db.execute(
            """copy (select * replace (case when csv_row=2 then 28972820 else st end as st)
            from read_parquet(?)) to ? (format parquet)""",
            [str(root / "new.parquet"), str(root / "times.parquet")],
        )
    (root / "new.parquet").replace(root / "times.parquet")
    with duckdb.connect() as db:
        db.execute(
            """copy (select * replace (case when csv_row=1 then 140 else CRSElapsedTime end
            as CRSElapsedTime) from read_parquet(?)) to ? (format parquet)""",
            [str(root / "new.parquet"), str(root / "2025-01.parquet")],
        )
    (root / "new.parquet").replace(root / "2025-01.parquet")
    second = run(root, tmp_path / "second", expected_months=2)
    assert second["status"] == "passed"
    with duckdb.connect(str(tmp_path / "second" / "work.duckdb"), read_only=True) as db:
        assert db.execute("select previous_row from full_edges where csv_row=3").fetchone() == (1,)
        assert db.execute("select median_minutes from full_cells where month=1").fetchone() == (130,)
    assert (
        json.loads((tmp_path / "second" / "summary.json").read_text())["input_sha256"]
        != result["input_sha256"]
    )


def test_requires_consecutive_months_and_fresh_output(tmp_path):
    root = tmp_path / "input"
    fixture(root)
    (root / "2025-02.parquet").rename(root / "2025-03.parquet")
    with pytest.raises(ValueError, match="consecutive"):
        run(root, tmp_path / "out", expected_months=2)
    (root / "2025-03.parquet").rename(root / "2025-02.parquet")
    with pytest.raises(ValueError, match="fresh"):
        run(root, root / "out", expected_months=2)
