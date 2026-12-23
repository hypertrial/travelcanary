import zipfile

from scripts.audit_sensitivity import airport_counts, find_total


def test_distinct_origins_and_destinations(tmp_path):
    z = tmp_path / "test.zip"
    with zipfile.ZipFile(z, "w") as f:
        f.writestr("flights.csv", "Reporting_Airline,Origin,Dest\nAA,JFK,LAX\nAA,SEA,LAX\nDL,JFK,ATL\n")
    counts = airport_counts(z)
    assert counts["AMERICAN AIRLINES"] == {"origins": 2, "destinations": 1, "scheduled": 2}
    assert counts["TOTAL"] == {"origins": 2, "destinations": 2, "scheduled": 3}


def test_missing_or_ambiguous_totals_are_unavailable():
    row = "TOTAL AIRPORTS SERVED    332  582,205  4,035  0.7"
    assert find_total(row, "6A") == ["332", "582205", "4035", "0.7"]
    assert find_total(row, "1A") is None
    assert find_total(row + "\n" + row, "6A") is None


def test_short_total_label_in_december_report():
    assert find_total("TOTAL    343  582,304  9,001  1.5", "6A") == ["343", "582304", "9001", "1.5"]


def test_unavailable_page_does_not_prevent_other_totals(monkeypatch):
    from pathlib import Path

    from scripts import audit_sensitivity

    monkeypatch.setattr(
        audit_sensitivity.subprocess, "check_output", lambda *a, **kw: b"TOTAL  2  10  1  10.0"
    )
    result = {
        "groups": {"A": {"scheduled": 10, "cancelled": 1, "unknown": 0}},
        "cells": [
            dict(table="1A", metric="on_time_pct", detail={"page": None}),
            dict(table="6A", metric="cancelled_pct", detail={"page": 1}),
        ],
    }
    counts = {"A": {"scheduled": 10}, "TOTAL": {"scheduled": 10, "origins": 2, "destinations": 2}}
    rows = audit_sensitivity.check_month(Path("dummy.pdf"), result, counts)
    assert rows[0]["metric"] == "unavailable"
    assert rows[-1]["status"] == "SAT"


def test_unknown_outcome_bounds_total_cancellations(monkeypatch):
    from scripts import audit_sensitivity

    monkeypatch.setattr(
        audit_sensitivity.subprocess, "check_output", lambda *a, **kw: b"TOTAL  2  10  2  20.0"
    )
    result = {
        "groups": {"A": {"scheduled": 10, "cancelled": 1, "unknown": 1}},
        "cells": [dict(table="6A", metric="cancelled_pct", detail={"page": 1})],
    }
    counts = {"A": {"scheduled": 10}, "TOTAL": {"scheduled": 10, "origins": 2, "destinations": 2}}
    rows = audit_sensitivity.check_month("dummy.pdf", result, counts)
    assert rows[-3]["status"] == "SAT"
    assert rows[-2]["computed"] is None
    assert rows[-2]["bounds"] == [1, 2]
    assert rows[-2]["status"] == rows[-1]["status"] == "UNKNOWN"
    result["groups"]["A"]["cancelled"] = 0
    assert audit_sensitivity.check_month("dummy.pdf", result, counts)[-2]["status"] == "UNSAT"
