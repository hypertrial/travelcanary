import json

import duckdb

from scripts.rotation_order import run


def test_exact_orders_and_unresolved(tmp_path):
    source, out = tmp_path / "times.parquet", tmp_path / "out"
    with duckdb.connect() as db:
        db.execute(
            """copy (select '2025-01' period, csv_row, tail, 'AAA' Origin, dest,
          0 Cancelled, 0 Diverted, st, latest, fin, lastfin, elapsed ActualElapsedTime
          from (values
            (1,'N1','AAA',0,0,10,10,10), (2,'N1','BBB',10,10,20,20,10),
            (3,'N2','AAA',0,0,20,20,20), (4,'N2','AAA',10,10,30,30,20),
            (5,'N3','AAA',0,20,10,30,10), (6,'N3','AAA',10,10,20,20,10),
            (7,'N4','AAA',null,null,null,null,null),
            (8,null,'AAA',0,0,10,10,10))
          v(csv_row,tail,dest,st,latest,fin,lastfin,elapsed)) to ? (format parquet)""",
            [str(source)],
        )
    run(source, out)
    with duckdb.connect() as db:
        statuses = dict(
            db.execute("select tail,status from read_parquet(?)", [str(out / "tails.parquet")]).fetchall()
        )
        assert statuses == {"N1": "feasible", "N2": "inconsistent", "N3": "feasible", "N4": "unresolved"}
        assert (
            db.execute(
                "select count(*) from read_parquet(?) where tail='N3'", [str(out / "links.parquet")]
            ).fetchone()[0]
            == 4
        )
        assert (
            db.execute(
                "select count(*) from read_parquet(?) where tail='N2'", [str(out / "links.parquet")]
            ).fetchone()[0]
            == 0
        )
    summary = json.loads((out / "summary.json").read_text())
    assert summary["global_status"] == "unresolved"
    assert summary["missing_or_invalid_tail_rows"] == 1


def test_duplicate_identity_marks_both_tails_unresolved(tmp_path):
    source, out = tmp_path / "times.parquet", tmp_path / "out"
    with duckdb.connect() as db:
        db.execute(
            """copy (select '2025-01' period, 1 csv_row, tail, 'AAA' Origin,
            'AAA' Dest, 0 Cancelled, 0 Diverted, 0 st, 0 latest, 10 fin, 10 lastfin,
            10 ActualElapsedTime from (values ('N1'), ('N2')) v(tail)) to ? (format parquet)""",
            [str(source)],
        )
    run(source, out)
    with duckdb.connect() as db:
        assert (
            db.execute(
                "select count(*) from read_parquet(?) where status='unresolved'", [str(out / "tails.parquet")]
            ).fetchone()[0]
            == 2
        )
        assert (
            db.execute("select count(*) from read_parquet(?)", [str(out / "links.parquet")]).fetchone()[0]
            == 0
        )
    assert json.loads((out / "summary.json").read_text())["duplicate_identity_keys"] == 1


def test_singleton_is_one_valid_boundary(tmp_path):
    source, out = tmp_path / "times.parquet", tmp_path / "out"
    with duckdb.connect() as db:
        db.execute(
            """copy (select '2025-01' period, 1 csv_row, 'N1' tail, 'AAA' Origin,
        'BBB' Dest, 0 Cancelled, 0 Diverted, 0 st, 0 latest, 10 fin, 10 lastfin,
        10 ActualElapsedTime) to ? (format parquet)""",
            [str(source)],
        )
    run(source, out)
    with duckdb.connect() as db:
        assert db.execute(
            "select feasible_scenarios from read_parquet(?)", [str(out / "tails.parquet")]
        ).fetchall() == [(1,)]
        assert db.execute(
            "select location_screen from read_parquet(?)", [str(out / "links.parquet")]
        ).fetchall() == [("recorded_boundary",)]


def test_solver_and_enumerator_agree_on_ties_nested_intervals_and_fold():
    from scripts.rotation_order_check import evaluate

    fixed = ("2025-11", 2, 0, 0, 20)
    folded = ("2025-11", 3, 0, 20, 10)
    options = list(evaluate([fixed, folded]))
    assert [index for index, _, bad in options if not bad] == [1]
    assert options[0][2] is not None
    inner = ("2025-11", 4, 10, 10, 5)
    assert all(bad for _, _, bad in evaluate([fixed, folded, inner]))


def test_gate_certificate_rebuilds_model_before_use(tmp_path, monkeypatch):
    import pytest

    from scripts import rotation_gate_proof as gate

    path = tmp_path / "conflicts.csv"
    path.write_text("tail,scenario,start_a,finish_a,start_b,finish_b\nN1,0,1,6,2,7\n")
    receipt = {"files": {"conflicts.csv": gate.filehash(path)}, "rejected": 1}
    (tmp_path / "summary.json").write_text(json.dumps(receipt))

    def fail_build(command, **kwargs):
        assert command == [gate.ROOT / "scripts/build-orders"]
        assert kwargs["check"]
        raise RuntimeError("model rejected")

    monkeypatch.setattr(gate.subprocess, "run", fail_build)
    with pytest.raises(RuntimeError, match="model rejected"):
        gate.run(tmp_path, tmp_path / "out")
    assert not (tmp_path / "out").exists()
