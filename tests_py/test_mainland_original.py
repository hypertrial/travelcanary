from datetime import datetime
from zoneinfo import ZoneInfo

from scripts.mainland_original import clock_candidates, compare, region


def test_regions():
    assert region("HI") == "HI"
    assert region("CA") == "mainland"
    assert region("AK") == region("PR") == "other"


def test_clock_dst_fold_and_nonexistent():
    zone = ZoneInfo("America/Los_Angeles")
    assert (
        len(clock_candidates({"FlightDate": "2026-11-01", "CRSDepTime": "0130", "DepDelay": "0"}, zone)) == 2
    )
    assert not clock_candidates({"FlightDate": "2026-03-08", "CRSDepTime": "0230", "DepDelay": "0"}, zone)
    assert (
        len(clock_candidates({"FlightDate": "2026-01-01", "CRSDepTime": "2400", "DepDelay": "0"}, zone)) == 1
    )
    assert (
        datetime.fromtimestamp(
            next(
                iter(
                    clock_candidates(
                        {"FlightDate": "2026-01-01", "CRSDepTime": "2400", "DepDelay": "0"}, zone
                    )
                )
            ),
            zone,
        ).day
        == 2
    )


def test_identity_mismatch_for_excluded_row():
    row = {
        "FlightDate": "2026-01-01",
        "Flight_Number_Reporting_Airline": "1",
        "Origin": "LAX",
        "Dest": "HNL",
        "Tail_Number": " N123AA ",
        "Reporting_Airline": "AS",
    }
    leg = {
        "FlightDate": "2026-01-01",
        "flight": "1",
        "Origin": "LAX",
        "Dest": "HNL",
        "tail": "N123AA",
        "exclusion": "cancelled_or_unknown",
    }
    assert compare(row, leg, {}) == []
    assert compare({**row, "Tail_Number": "N124AA"}, leg, {}) == ["identity:tail"]
