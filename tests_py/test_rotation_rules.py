import duckdb
import pytest

from scripts.rotation_rules import CAUSES, run, summarize


def test_population_and_cause_paths(tmp_path):
    db = duckdb.connect()
    columns = ", ".join(f"{name} integer" for name in CAUSES)
    db.execute(f"""create table input(period varchar, Cancelled integer, Diverted integer,
        ArrDelay integer, ArrDel15 integer, DepDelay integer, DivAirportLandings integer, {columns})""")
    db.executemany(
        "insert into input values (?,?,?,?,?,?,?,?,?,?,?,?)",
        [
            ("2024-01", 0, 0, 20, 1, 10, 0, 10, 0, 10, 0, 0),
            ("2024-01", 0, 0, 15, 1, 25, 9, 5, 5, 0, 0, 5),
            ("2024-01", 0, 0, 20, 1, None, None, None, 0, 0, 0, 0),
            ("2024-01", 0, 0, 20, 0, 10, 0, 0, 0, 0, 0, 0),
            ("2024-01", 1, 0, None, None, None, 9, None, None, None, None, None),
            ("2024-01", 0, 1, 30, 1, 0, 1, 0, 0, 30, 0, 0),
        ],
    )
    path = tmp_path / "input.parquet"
    db.execute("copy input to ? (format parquet)", [str(path)])
    population, causes = summarize(db, [path])
    assert sum(row[-1] for row in population) == 6
    assert {row[1] for row in population} == {"late", "arrival_flag_conflict", "cancelled", "diverted"}
    carrier = {row[1]: row for row in causes if row[2] == "CarrierDelay"}
    assert carrier["no_recorded_landing"][4:7] == (0, 0, 0)
    assert carrier["no_recorded_landing"][13:15] == (1, 0)
    assert carrier["code_9_review"][15] == 1
    assert carrier["unknown"][4] == 1


def test_rejects_missing_partitions(tmp_path):
    source = tmp_path / "source"
    source.mkdir()
    with pytest.raises(ValueError, match="36"):
        run(source, tmp_path / "out")
    assert not (tmp_path / "out").exists()
