import pytest

from scripts.alaska4_future import CRITERIA_SHA256, evaluate, rehearsal, synthetic_rows


def gates(**changes):
    return {
        "synthetic": True,
        "schema_reviewed": True,
        "criteria_sha256": CRITERIA_SHA256,
        "original_rotation_locked": True,
        "original_rotation_evaluated": True,
        **changes,
    }


def test_rehearsal_and_inconclusive_groups():
    result = rehearsal()
    assert result["sql_counts_agree"] and result["incremental_replay_agrees"]
    assert any(g["result"] == "refuted" for g in result["groups"])
    assert any(g["result"] == "inconclusive" for g in result["groups"])


def test_fail_closed_gates_and_dates():
    rows = synthetic_rows()
    for key in ("original_rotation_locked", "original_rotation_evaluated", "synthetic"):
        with pytest.raises(ValueError):
            evaluate(rows, gates(**{key: False}))
    with pytest.raises(ValueError, match="criteria"):
        evaluate(rows, gates(criteria_sha256="changed"))
    with pytest.raises(ValueError, match="calendar"):
        evaluate(rows[::-1], gates())
    with pytest.raises(ValueError, match="duplicate"):
        evaluate([rows[0], rows[0]], gates())
    december = [{**rows[0], "day": "2026-12-01"}]
    with pytest.raises(ValueError, match="December"):
        evaluate(december, gates())
    allowed = gates(
        rotation_clearance=True,
        alaska_clearance=True,
        exposure_review=True,
        dated_predictions=True,
        matching_bts=True,
    )
    assert evaluate(december, allowed)["records"][0]["analysis"] == "secondary"
    with pytest.raises(ValueError, match="December"):
        evaluate([{**december[0], "day": "2026-12-24"}], allowed)


def test_exclusions_and_contradiction():
    row = synthetic_rows()[0]
    for key in ("window_complete", "endpoints_complete", "identity_unique_confirmed"):
        result = evaluate([{**row, key: False}], gates())
        assert result["groups"][0]["eligible"] == 0
    assert evaluate([{**row, "reported": "N123AS"}], gates())["groups"][0]["result"] == "refuted"


def test_december_all_clearances_and_boundary():
    row = {**synthetic_rows()[0], "day": "2026-12-23", "exposed": True}
    clearance = dict(
        rotation_clearance=True,
        alaska_clearance=True,
        exposure_review=True,
        dated_predictions=True,
        matching_bts=True,
    )
    for key in clearance:
        with pytest.raises(ValueError, match="December"):
            evaluate([row], gates(**{**clearance, key: False}))
    assert evaluate([row], gates(**clearance))["records"][0]["analysis"] == "secondary exploratory"
    with pytest.raises(ValueError, match="December"):
        evaluate([{**row, "day": "2026-12-24"}], gates(**clearance))


def test_missing_duplicate_and_changed_rows():
    rows = synthetic_rows()
    all_rows = evaluate(rows, gates())
    missing = evaluate(rows[:1], gates())
    assert len(missing["records"]) == 1
    assert all(g["result"] == "inconclusive" for g in missing["groups"] if g["month"] != "2027-01")
    with pytest.raises(ValueError, match="duplicate"):
        evaluate([rows[0], rows[0]], gates())
    changed = evaluate([{**rows[0], "reported": "N123AS"}], gates())
    assert changed["records"][0]["status"] == "contradiction"
    assert all_rows["records"][0]["status"] == "agreement"
    for day in ("2027-04-01", "2026-11-30", "2027-02-30"):
        with pytest.raises(ValueError):
            evaluate([{**rows[0], "day": day}], gates())


def test_complete_utc_window_and_schema():
    from datetime import UTC, datetime

    end = int(datetime(2026, 12, 24, tzinfo=UTC).timestamp())
    g = gates(
        rotation_clearance=True,
        alaska_clearance=True,
        exposure_review=True,
        dated_predictions=True,
        matching_bts=True,
    )
    row = dict(synthetic_rows()[0], day="2026-12-23", takeoff_utc=end - 18000, landing_utc=end - 300)
    assert evaluate([row], g)["records"][0]["status"] == "incomplete window"
    assert evaluate([dict(row, landing_utc=end - 301)], g)["records"][0]["status"] == "agreement"
    with pytest.raises(ValueError, match="schema"):
        evaluate([row], dict(g, schema_reviewed=False))
    with pytest.raises(ValueError, match="exposure"):
        evaluate([dict(synthetic_rows()[0], exposed=True)], gates())


def test_exposed_rows_cannot_refute_clean_group():
    from scripts.alaska4_future import sql_counts

    g = gates(
        rotation_clearance=True,
        alaska_clearance=True,
        exposure_review=True,
        dated_predictions=True,
        matching_bts=True,
    )
    a = dict(synthetic_rows()[0], day="2026-12-23", takeoff_utc=1798041600, landing_utc=1798063200)
    b = dict(a, key="exposed", exposed=True, reported="N123AS")
    result = evaluate([a, b], g)
    assert {r["analysis"]: r["result"] for r in result["groups"] if r["eligible"]} == {
        "secondary": "agreement observed",
        "secondary exploratory": "refuted",
    }
    assert sql_counts(result["records"])[("secondary", "2026-12", "mainland", "agreement")] == 1


def test_suffix_alone_cannot_confirm():
    row = dict(synthetic_rows()[0], expected="HA", reported="HA")
    assert evaluate([row], gates())["groups"][0]["eligible"] == 0
