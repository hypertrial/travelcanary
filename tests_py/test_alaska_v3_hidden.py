import pytest

from scripts.alaska_v3_hidden import category, match_controls


def row(key, date, category_name, route="HNL-LAX", period="before", dual=False, exclusion="eligible"):
    return dict(
        leg_id=key,
        date=date,
        category=category_name,
        route=route,
        period=period,
        dual=dual,
        exclusion=exclusion,
    )


def test_classification_preserves_dual_and_missing():
    assert (
        category(dict(dual=True, reported="N123AS", fixed21_restored=False, fixed21_direct="listed"))
        == "dual"
    )
    assert (
        category(dict(dual=False, reported="N123AS", fixed21_restored=True, fixed21_direct="missing"))
        == "mismatch-proxy"
    )
    assert (
        category(dict(dual=False, reported="N123AS", fixed21_restored=False, fixed21_direct="missing"))
        == "other"
    )
    assert (
        category(dict(dual=False, reported="N123HA", fixed21_restored=False, fixed21_direct="missing"))
        == "HA"
    )


def test_control_matching_exact_nearest_era_and_unmatched():
    rows = [
        row("candidate", "2026-04-20", "dual", dual=True),
        row("later", "2026-04-21", "AS-only"),
        row("earlier", "2026-04-19", "AS-only"),
        row("same", "2026-04-20", "HA"),
        row("excluded", "2026-04-20", "mismatch-proxy", exclusion="cancelled"),
        row("other-era", "2026-04-22", "mismatch-proxy", period="after"),
        row("other-route", "2026-04-20", "mismatch-proxy", route="LAX-HNL"),
    ]
    result = {r["group"]: r for r in match_controls(rows)}
    assert result["AS-only"]["control_leg_id"] == "earlier"
    assert result["AS-only"]["distance_days"] == 1
    assert result["HA"]["match"] == "same_day"
    assert result["mismatch-proxy"]["match"] == "unmatched"
    assert result["mismatch-proxy"]["control_leg_id"] == ""


def test_all_month_matching_is_separate():
    rows = [
        row("may", "2026-05-01", "dual", dual=True, period="after"),
        row("control", "2026-05-01", "HA", period="after"),
    ]
    assert match_controls(rows) == []
    result = match_controls(rows, april_only=False)
    assert len(result) == 3
    assert next(x for x in result if x["group"] == "HA")["control_leg_id"] == "control"


def test_tracking_evidence_distinguishes_accepted_from_partial():
    from scripts.alaska_v3_hidden import tracking_evidence

    rows = [
        dict(leg_id="a", date="2026-04-20", route="HNL-LAX", period="before", dual=True, reported="N123AS"),
        dict(leg_id="b", date="2026-04-23", route="HNL-LAX", period="after", dual=True, reported="N123HA"),
    ]
    population = [dict(leg_id="a", exclusion="eligible"), dict(leg_id="b", exclusion="eligible")]
    flights = [
        dict(
            **population[0],
            both_endpoints="True",
            associated_registration="N123HA",
            associated_icao="abcdef",
            status="suffix",
            available_days="0421",
        ),
        dict(
            **population[1],
            both_endpoints="False",
            associated_registration="N123HA",
            associated_icao="abcdef",
            status="same",
            available_days="0423",
        ),
    ]
    reviews = [
        dict(leg_id="a", era="before", screen="accepted"),
        dict(leg_id="b", era="after", screen="coverage_gap"),
    ]
    baseline = {
        "periods": {
            "before": dict(records=1, accepted=1, suffix=1, same=0, other=0),
            "after": dict(records=1, accepted=0, suffix=0, same=0, other=0),
        }
    }
    evidence, summary = tracking_evidence(rows, population, flights, reviews, baseline)
    assert [r["transformation"] for r in evidence] == ["AS-to-HA", "unresolved"]
    assert evidence[1]["associated_registration"] == "N123HA"
    assert summary["after"]["dual_association_screen"] == {"unresolved": 1}
    flights[0]["both_endpoints"] = "False"
    import pytest

    with pytest.raises(ValueError, match="invalid accepted"):
        tracking_evidence(rows, population, flights, reviews, baseline)


def test_reviewed_editions_ignore_additions_and_reject_drift(tmp_path, monkeypatch):
    import json

    from scripts import alaska_v3_hidden as hidden

    day = "2026-04-21"
    entry = dict(date=day, sha256="hash", size=12, url="url", metadata_sha256="metadata")
    (tmp_path / "registry").mkdir()
    (tmp_path / "registry/summary.json").write_text(json.dumps({"snapshots": {day: entry}}))
    (tmp_path / "model-sources.json").write_text(json.dumps({day: entry}))
    monkeypatch.setattr(hidden, "releases", lambda _: {day: entry, "2026-05-01": {}})
    with pytest.raises(ValueError, match="missing reviewed"):
        hidden.reviewed_editions(tmp_path, tmp_path)
    (tmp_path / f"aircraft-{day}.db").touch()
    assert hidden.reviewed_editions(tmp_path, tmp_path) == {day: entry}
    entry["sha256"] = "replaced"
    with pytest.raises(ValueError, match="differs"):
        hidden.reviewed_editions(tmp_path, tmp_path)
