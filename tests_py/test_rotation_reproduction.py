import duckdb
import pytest

from scripts.rotation_reproduction import compare_table


def write(db, path, values):
    db.execute("create or replace temp table fixture(period varchar, value integer)")
    if values:
        db.executemany("insert into fixture values (?, ?)", values)
    db.execute("copy fixture to ? (format parquet)", [str(path)])


def test_exact_multiset_and_null_partitions(tmp_path):
    with duckdb.connect() as db:
        left, right = tmp_path / "left.parquet", tmp_path / "right.parquet"
        write(db, left, [("2024-01", 1), ("2024-01", 1), (None, 2)])
        write(db, right, [(None, 2), ("2024-01", 1), ("2024-01", 1)])
        compare_table(db, left, right)
        write(db, right, [(None, 2), ("2024-01", 1)])
        with pytest.raises(ValueError, match="replay only"):
            compare_table(db, left, right)
        write(db, right, [(None, 2), ("2024-01", 1), ("2024-01", 1), ("2024-02", 4)])
        with pytest.raises(ValueError, match="reference only"):
            compare_table(db, left, right)


def test_schema_mismatch(tmp_path):
    with duckdb.connect() as db:
        left, right = tmp_path / "left.parquet", tmp_path / "right.parquet"
        write(db, left, [])
        db.execute("copy (select 1 as other) to ? (format parquet)", [str(right)])
        with pytest.raises(ValueError, match="schema differs"):
            compare_table(db, left, right)
