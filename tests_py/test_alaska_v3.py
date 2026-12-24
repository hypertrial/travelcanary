import pytest

from scripts.alaska_v3_replay import changes
from scripts.alaska_v3_sources import compare, key


def test_bts_product_join_keeps_missing_ambiguous_and_blank():
    row = dict(
        leg_id="one",
        date="2026-04-01",
        reporting_carrier="AS",
        flight="1",
        origin="A",
        destination="B",
        tail="N1",
        cohort="interisland",
    )
    k = key(row)
    for tails, expected in [
        ([], "missing"),
        (["N1", "N1"], "ambiguous"),
        ([""], "blank"),
        (["N1"], "same"),
        (["N2"], "different"),
    ]:
        assert next(compare([row], {k: [dict(tail=x) for x in tails]}))["result"] == expected
    assert all(
        r["result"] == "ambiguous" for r in compare([row, dict(row, leg_id="two")], {k: [dict(tail="N1")]})
    )


def test_tracking_reassessment():
    old = {"a": dict(tracked="N1", label="same")}
    new = {"a": dict(tracked="N2", label="same"), "b": dict(tracked="N3", label="old")}
    flags = {k: dict(dual="False", flag="True") for k in new}
    assert [r["change"] for r in changes(old, new, flags)] == ["changed", "added"]
    with pytest.raises(ValueError, match="lost"):
        changes(new, old, flags)


def test_interim_requires_locks_and_checks(tmp_path):
    from scripts.alaska_v3 import LOCK, RECEIPTS
    from scripts.alaska_v3_replay import verify_interim

    m = dict(protocol="stale", receipts=RECEIPTS, files={"protocol.json": LOCK, "receipts.json": RECEIPTS})
    with pytest.raises(ValueError, match="stale"):
        verify_interim(tmp_path, m)
    m["protocol"] = LOCK
    with pytest.raises(ValueError, match="missing pins"):
        verify_interim(tmp_path, m)


def test_mixed_bounds(tmp_path):
    from scripts.alaska_v3 import certify

    result = certify(tmp_path, dict(dual_eligible=dict(confirmed=23, wrong=2, unknown=5), periods={}))
    assert result["possible_dual_errors"] == [2, 7]


def test_replay_rejects_different_flags_even_with_rehashed_manifest():
    from scripts.alaska_v3_replay import checked_markers

    leg = "2026-04_1"
    models = {leg: dict(restored="True", both_listed="False", reported="N123AS", date="2026-04-01")}
    rows = {leg: dict(flag="True", dual="False", reported="N123AS", day="2026-04-01")}
    assert checked_markers(rows, models) == rows
    rows[leg]["dual"] = "True"
    with pytest.raises(ValueError, match="dual mismatch"):
        checked_markers(rows, models)
    with pytest.raises(ValueError, match="keys differ"):
        checked_markers({}, models)


def test_replay_rejects_old_columns_before_wait_or_output(tmp_path, monkeypatch):
    from scripts import alaska_v3_replay as replay

    (tmp_path / "manifest.json").write_text("{}")
    (tmp_path / "checks.csv").write_text("leg_id,day,flag,dual\n2026-04_1,2026-04-01,True,False\n")
    models = tmp_path / "fixed-2026-04-21"
    models.mkdir()
    (models / "models.csv").write_text(
        "leg_id,date,restored,both_listed,reported\n2026-04_1,2026-04-01,True,False,N123AS\n"
    )
    monkeypatch.setattr(replay, "check", lambda data: tmp_path)
    monkeypatch.setattr(replay, "verify_interim", lambda *_: None)
    monkeypatch.setattr(replay, "plan", lambda *_: pytest.fail("unexpected collection planning"))
    monkeypatch.setattr(replay, "rebuild", lambda *_: pytest.fail("unexpected rebuild"))
    out = tmp_path / "expanded"
    with pytest.raises(ValueError, match="reported mismatch"):
        replay.run(tmp_path, tmp_path, out, wait=True)
    assert not out.exists()
