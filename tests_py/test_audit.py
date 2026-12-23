import json
from itertools import product

import pytest

from aviation import audit
from aviation.audit_airport import _published
from aviation.audit_compare import check_grid, reconcile
from aviation.audit_dashboard import render
from aviation.audit_sources import inventory


def test_missing_recovery_month_blocks_even_before_overlap_check(tmp_path):
    with pytest.raises(ValueError, match="Incomplete"):
        inventory(tmp_path)


def test_grid_requires_each_airport_and_slot_once():
    airports = {f"A{i:02}" for i in range(30)}
    slots = ["TOTAL", "2300-0559", *(f"{h:02d}00-{h:02d}59" for h in range(6, 23))]
    cells = []

    def add(table, carriers, places, times, metrics):
        for carrier, place, time, metric in product(carriers, places, times, metrics):
            cells.append(
                dict(table=table, carrier=carrier, metric=metric, detail={"airport": place, "time": time})
            )

    add("2A", ["Carrier", "TOTAL"], airports, [None], ["arrival_count", "arrival_pct"])
    add(
        "5", ["TOTAL"], airports, [None], ["arrival_count", "arrival_pct", "departure_count", "departure_pct"]
    )
    for table, direction in [("3", "arrival"), ("4", "departure")]:
        add(table, ["TOTAL"], airports | {"ALL30"}, slots, [direction + "_pct"])
    check_grid(cells, {"Carrier"}, airports)
    for broken in (cells[:-1], cells + [cells[0]], cells[:120] + cells[124:]):
        with pytest.raises(ValueError, match="Missing"):
            check_grid(broken, {"Carrier"}, airports)


def test_blank_departure_retains_arrival_and_zero_count():
    pages = [
        f"TABLE {t}. REPORTING OPERATING CARRIER JANUARY 2026\nATL SEA BOS PHX LAX" for t in ("2A", "3", "4")
    ]
    pages.append("TABLE 5. REPORTING OPERATING CARRIER JANUARY 2026\nExample (OAJ) 0.0       1   0")
    cells = _published("\f".join(pages), "2026-01")
    assert {row[-2]: row[-1] for row in cells} == {
        "arrival_pct": "0.0",
        "departure_pct": None,
        "arrival_count": "1",
        "departure_count": "0",
    }


def test_mismatched_independent_check_is_fatal():
    with pytest.raises(ValueError, match="scheduled"):
        reconcile({"A": {"scheduled": 20}}, {"A": {"scheduled": 19}})


def test_evidence_tamper_fails_before_render(tmp_path):
    (tmp_path / "hashes.json").write_text("{}")
    with pytest.raises(ValueError, match="identity"):
        audit.replay(tmp_path)


def test_dashboard_escapes_evidence():
    attack = "</script><script>alert(1)</script>"
    record = dict(month="2024-04", groups={}, extra={}, exceptions=[], cells=[{"carrier": attack}])
    text = render(record)
    assert attack not in text
    assert json.loads(text.split('id="data">')[1].split("</script>")[0])["rows"][0]["carrier"] == attack


def test_changed_checkpoint_rejected(tmp_path):
    path = tmp_path / "checked"
    path.mkdir()
    (path / "2024-04.json").write_text(
        json.dumps({"inputs": {"month": "2024-04"}, "results": {}, "digest": "bad"})
    )
    with pytest.raises(ValueError, match="checkpoint"):
        audit.read_checkpoint(tmp_path, "checked", "2024-04")


def test_changed_build_between_scan_and_report(monkeypatch):
    monkeypatch.setattr(audit, "snapshot", lambda: {"code": "unchanged"})
    monkeypatch.setattr(audit, "checked_build", lambda: {"audit": "new"})
    with pytest.raises(ValueError, match="changed during audit"):
        audit.unchanged({"code": "unchanged"}, {"audit": "original"})


def test_code9_review_is_one_event():
    result = {
        "month": "2024-04",
        "groups": {"A": {"checks": {}, "scheduled": 1}},
        "cells": [],
        "exceptions": [{"csvRow": 7, "name": "A", "issues": ["conditional_return_conflict"]}],
        "extra": {"A": {"checks": {}, "exceptions": [{"csvRow": 7, "rules": {"code9_status": "fail"}}]}},
    }
    assert render(result).count("CSV 7") == 1
