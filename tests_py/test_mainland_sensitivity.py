import pytest

from scripts.mainland_sensitivity import analyze, cohorts


def leg(ident, day, origin, dest, status, reg, tail="N1AS"):
    return dict(
        leg_id=ident,
        FlightDate=day,
        Origin=origin,
        Dest=dest,
        exclusion="eligible",
        status=status,
        both_endpoints="True",
        associated_registration=reg,
        tail=tail,
    )


def test_paired_common_routes_direction_and_omission():
    trace = [
        leg("a", "2026-04-21", "HNL", "SEA", "suffix", "N1HA"),
        leg("b", "2026-04-22", "HNL", "SEA", "same", "N1AS"),
        leg("c", "2026-04-21", "SEA", "HNL", "same", "N2AS"),
        leg("d", "2026-04-22", "SEA", "HNL", "same", "N2AS"),
    ]
    provider = [
        dict(
            leg_id=x["leg_id"],
            era="before" if x["FlightDate"] < "2026-04-22" else "after",
            classification=x["status"],
            registration=x["associated_registration"],
            candidates="1",
        )
        for x in trace[:2]
    ]
    data = cohorts(trace, provider)
    results, details = analyze(data)
    rows = {(r["source"], r["scope"], r["direction"]): r for r in results}
    assert rows["trace", "source_paired", "all"]["routes"] == 2
    assert rows["trace", "common_paired", "all"]["routes"] == 1
    assert rows["trace", "common_paired", "from_hawaii"]["micro_difference"] == -1
    assert rows["trace", "common_paired", "to_hawaii"]["micro_difference"] is None
    assert len(details) == 5
    changed, _ = analyze(data, drop_field="registration", drop_value="N1HA")
    assert (
        next(
            r
            for r in changed
            if r["source"] == "trace" and r["scope"] == "common_paired" and r["direction"] == "all"
        )["routes"]
        == 0
    )


def test_missing_or_duplicate_identity_fails():
    row = leg("a", "2026-04-21", "HNL", "SEA", "suffix", "N1HA")
    with pytest.raises(ValueError, match="duplicate flight"):
        cohorts([row, row], [])
    with pytest.raises(ValueError, match="unknown provider"):
        cohorts([row], [{"leg_id": "other"}])


def test_unmatched_and_unresolved_not_counted_as_same():
    row = leg("a", "2026-04-21", "HNL", "SEA", "unresolved", "")
    p = dict(leg_id="a", era="before", classification="ambiguous", registration="", candidates="2")
    assert cohorts([row], [p]) == {"trace": [], "provider": []}
