from datetime import UTC, datetime

from scripts.rotation_patterns import archive_index, dst_context, utc_dates


def minute(value):
    return int(datetime.fromisoformat(value).replace(tzinfo=UTC).timestamp() // 60)


def test_utc_dates_cross_midnight_and_include_both_endpoints():
    assert utc_dates(minute("2026-03-08T23:59"), minute("2026-03-09T00:01")) == [
        "2026-03-08",
        "2026-03-09",
    ]


def test_dst_context_distinguishes_transition_and_missing_zone():
    assert dst_context(minute("2026-03-08T10:00"), "America/Los_Angeles")["transition_within_24h"]
    assert not dst_context(minute("2026-04-08T10:00"), "America/Los_Angeles")["transition_within_24h"]
    assert dst_context(0, "not/a_zone")["transition_within_24h"] is None


def test_archive_parts_are_listed_without_claiming_completeness(tmp_path):
    (tmp_path / "v2026.03.08-planes-readsb-prod-0.tar.aa").touch()
    (tmp_path / "unrelated.tar.aa").touch()
    assert archive_index(tmp_path) == {"2026-03-08": ["v2026.03.08-planes-readsb-prod-0.tar.aa"]}
