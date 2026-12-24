from scripts.alaska_april import transition


def row(day, status, both=True):
    return {
        "utc_days_incomplete_or_missing": "",
        "FlightDate": f"2026-04-{day:02}",
        "status": status,
        "both_endpoints": both,
    }


def test_conditional_transition_includes_gaps_and_no_change():
    result = transition([row(3, "suffix"), row(7, "same"), row(4, "unresolved")])
    assert result["suffix_before_cutoffs"] == [f"2026-04-{d:02}" for d in range(4, 8)]
    assert not result["suffix_after_cutoffs"]
    assert not result["no_change_suffix_feasible"]
    assert not result["no_change_non_suffix_feasible"]


def test_reversal_simultaneous_and_missing_evidence():
    reverse = transition([row(3, "same"), row(7, "suffix")])
    assert reverse["suffix_after_cutoffs"] == [f"2026-04-{d:02}" for d in range(4, 8)]
    mixed = transition([row(4, "suffix"), row(4, "same")])
    assert not mixed["suffix_before_cutoffs"] and not mixed["suffix_after_cutoffs"]
    empty = transition([row(4, "suffix", False)])
    assert not empty["single_change_evaluated"]
    assert empty["no_change_suffix_feasible"] and empty["no_change_non_suffix_feasible"]


def test_partial_tracking_cannot_identify_the_switch():
    partial = dict(row(21, "suffix"), utc_days_incomplete_or_missing="0422")
    result = transition([row(19, "suffix"), partial, row(22, "same")])
    assert result["suffix_before_cutoffs"] == ["2026-04-20", "2026-04-21", "2026-04-22"]
