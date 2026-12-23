import pytest

from scripts.rotation_confirm import aggregate, all_dates


def test_normalized_counts_and_paired_thresholds():
    day = "2026-11-01"
    records = [
        dict(
            date=day,
            kind="cap",
            id="1",
            completed=True,
            late_minutes=10,
            caps=[1, 9],
            locations=["continuous", "continuous"],
        ),
        dict(
            date=day,
            kind="cap",
            id="2",
            completed=True,
            late_minutes=10,
            caps=[1, 10],
            locations=["continuous", "gap"],
        ),
        dict(date=day, kind="cap", id="3", completed=True, late_minutes=10, caps=[], locations=[]),
        dict(
            date=day,
            kind="flight",
            id="1",
            status="completed",
            observed_delay=14,
            departure_delay=5,
            actual_duration=110,
            prior_n=20,
            benchmarks=dict(prior_median=100, p10=90, p90=120, peer_median=None, prior_actual_median=105),
        ),
        dict(
            date=day,
            kind="flight",
            id="2",
            status="completed",
            observed_delay=15,
            departure_delay=0,
            actual_duration=110,
            prior_n=20,
            benchmarks=dict(prior_median=100, p10=90, p90=120, peer_median=100, prior_actual_median=105),
        ),
        dict(
            date=day,
            kind="flight",
            id="3",
            status="completed",
            observed_delay=15,
            departure_delay=0,
            actual_duration=110,
            prior_n=19,
            benchmarks=dict(prior_median=100, p10=90, p90=120, peer_median=100, prior_actual_median=105),
        ),
        dict(
            date=day,
            kind="flight",
            id="4",
            status="completed",
            observed_delay=0,
            departure_delay=0,
            actual_duration=100,
            prior_n=0,
        ),
        dict(date=day, kind="flight", id="5", status="cancelled"),
        dict(
            date=day,
            kind="tracking",
            id="1",
            cohort="primary",
            status="matched_suffix",
            reported_registration="N123AS",
            observed_registration="N123HA",
        ),
        dict(
            date=day,
            kind="tracking",
            id="2",
            cohort="primary",
            status="unmatched_callsign",
            reported_registration="N123AS",
        ),
        dict(
            date=day,
            kind="tracking",
            id="3",
            cohort="control",
            status="matched_other",
            reported_registration="N123AS",
            observed_registration="N124HA",
        ),
    ]
    records.extend(dict(date=day, kind="calendar", id="coverage") for day in all_dates())
    records.sort(key=lambda r: (r["date"], r["kind"], r["id"]))
    result = aggregate(iter(records), draws=10)
    assert result["calendar_dates"] == len(all_dates()) == 365
    assert [(x["numerator"], x["denominator"]) for x in result["primary_intervals"]] == [
        (1, 1),
        (1, 1),
        (0, 2),
    ]
    assert result["tracking"]["primary"]["unmatched_callsign"] == 1
    assert result["tracking"]["control"]["matched_other"] == 1
    assert result["cap"]["sensitivity_denominator"] == 2
    assert result["cap"]["sensitivity_numerator"] == 1
    assert result["cap"]["incomplete_range"] == 1
    assert result["scenarios"]["primary"]["became_late"] == 1
    assert result["scenarios"]["primary"]["became_on_time"] == 1
    assert result["scenarios"]["all_cell"]["denominator"] == 3
    assert result["flights"]["no_match"] == 1
    assert result["scenarios"]["peer_median"]["missing_benchmark"] == 1
    assert result["status"] == "synthetic_only_not_confirmation"


def test_rejects_duplicate_out_of_period_or_bad_cap():
    row = dict(
        date="2026-11-01",
        kind="cap",
        id="1",
        completed=True,
        late_minutes=1,
        caps=[1],
        locations=["continuous"],
    )
    with pytest.raises(ValueError, match="strictly ordered"):
        aggregate([row, row], draws=1)
    with pytest.raises(ValueError, match="invalid date"):
        aggregate([{**row, "date": "2026-10-31"}], draws=1)
    with pytest.raises(ValueError, match="cap choices"):
        aggregate([{**row, "locations": []}], draws=1)
    with pytest.raises(ValueError, match="invalid cap"):
        aggregate([{**row, "caps": [float("nan")]}], draws=1)


def test_missing_calendar_date_rejected():
    with pytest.raises(ValueError, match="all local dates"):
        aggregate([], draws=1)


def test_tracking_suffix_and_literal_agreement():
    day = "2026-11-01"
    rows = [
        dict(
            date=day,
            kind="tracking",
            id="1",
            cohort="primary",
            status="matched_same",
            reported_registration="N123AS",
            observed_registration="N123AS",
        ),
        dict(
            date=day,
            kind="tracking",
            id="2",
            cohort="primary",
            status="matched_suffix",
            reported_registration="N123AS",
            observed_registration="N123HA",
        ),
        dict(
            date=day,
            kind="tracking",
            id="3",
            cohort="control",
            status="matched_suffix",
            reported_registration="N12AS",
            observed_registration="N12HA",
        ),
        dict(
            date=day,
            kind="tracking",
            id="4",
            cohort="ha",
            status="matched_same",
            reported_registration="N123HA",
            observed_registration="N123HA",
        ),
        dict(
            date=day,
            kind="tracking",
            id="5",
            cohort="ha",
            status="matched_other",
            reported_registration="N123HA",
            observed_registration="N124HA",
        ),
    ]
    rows.extend(dict(date=day, kind="calendar", id="coverage") for day in all_dates())
    rows.sort(key=lambda r: (r["date"], r["kind"], r["id"]))
    result = aggregate(rows, draws=1)
    assert (result["tracking"]["primary"]["numerator"], result["tracking"]["primary"]["denominator"]) == (
        1,
        2,
    )
    assert (result["tracking"]["control"]["numerator"], result["tracking"]["control"]["denominator"]) == (
        1,
        1,
    )
    assert (result["tracking"]["ha"]["numerator"], result["tracking"]["ha"]["denominator"]) == (1, 2)
    assert (result["primary_intervals"][0]["numerator"], result["primary_intervals"][0]["denominator"]) == (
        1,
        2,
    )


@pytest.mark.parametrize(
    "updates",
    [
        {"status": "matched_same"},
        {"status": "matched_other"},
        {"reported_registration": "N12AAS"},
        {"reported_registration": "N123HA"},
        {"reported_registration": "n123as"},
        {"observed_registration": None},
        {"status": "unmatched_callsign"},
    ],
)
def test_tracking_rejects_bad_registrations_and_status(updates):
    row = dict(
        date="2026-11-01",
        kind="tracking",
        id="1",
        cohort="primary",
        status="matched_suffix",
        reported_registration="N123AS",
        observed_registration="N123HA",
    )
    with pytest.raises(ValueError):
        aggregate([{**row, **updates}], draws=1)


def test_interpolated_benchmark_threshold_is_inclusive():
    row = dict(
        date="2026-11-01",
        kind="flight",
        id="1",
        status="completed",
        observed_delay=14,
        departure_delay=0,
        actual_duration=76,
        prior_n=20,
        benchmarks=dict(
            prior_median=61.00000000000001, p10=61.0, p90=61.1, peer_median=61.0, prior_actual_median=61.0
        ),
    )
    rows = [row] + [dict(date=day, kind="calendar", id="coverage") for day in all_dates()]
    rows.sort(key=lambda r: (r["date"], r["kind"], r["id"]))
    result = aggregate(rows, draws=1)
    assert result["scenarios"]["primary"]["became_late"] == 1
    assert result["scenarios"]["p90"]["scenario_late"] == 0


@pytest.mark.parametrize(
    "updates",
    [
        {"observed_delay": 14.5},
        {"departure_delay": 0.1},
        {"actual_duration": -1},
        {"actual_duration": True},
        {"benchmarks": dict(prior_median=61.05, p10=61, p90=61, peer_median=61, prior_actual_median=61)},
    ],
)
def test_invalid_flight_quantities_rejected(updates):
    row = dict(
        date="2026-11-01",
        kind="flight",
        id="1",
        status="completed",
        observed_delay=14,
        departure_delay=0,
        actual_duration=76,
        prior_n=20,
        benchmarks=dict(prior_median=61, p10=61, p90=61, peer_median=61, prior_actual_median=61),
    )
    with pytest.raises(ValueError):
        aggregate([{**row, **updates}], draws=1)
