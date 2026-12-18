from email.message import Message
from urllib.error import HTTPError

import pytest

from aviation import probe


def test_probe_requires_complete_window_and_two_validators(monkeypatch):
    end = "2026-10"
    catalog = {m: "https://www.transportation.gov/" + m for m in probe.months(end, 36)}
    latest = {
        "report": [catalog[end], "a" * 64, '"x"'],
        "flights": [probe.sources.flight_url(end), "b" * 64, '"y"'],
    }
    data = dict(end=end, reports=catalog, latest=latest, sweep=probe.datetime.now(probe.UTC).isoformat())
    monkeypatch.setattr(probe, "REGISTRY", catalog)
    monkeypatch.setattr(probe, "unchanged", lambda url, tag: True)
    assert probe.matches(data, catalog)
    assert not probe.matches({**data, "sweep": "2020-01-01T00:00:00Z"}, catalog)
    assert not probe.matches(data, {**catalog, "2027-01": "new"})
    assert not probe.matches(data, {end: catalog[end]})
    assert not probe.matches(data, {**catalog, "2026-01": "revision"})
    monkeypatch.setattr(probe, "unchanged", lambda url, tag: tag == '"x"')
    assert not probe.matches(data, catalog)
    for invalid in (None, "", "*", 'W/"weak"', '"a"\n'):
        assert not probe.strong(invalid)


@pytest.mark.parametrize(
    ("status", "response_url", "etag", "expected"),
    [
        (304, "https://www.transportation.gov/report.pdf", '"same"', True),
        (304, "https://www.transportation.gov/other.pdf", '"same"', False),
        (304, "https://www.transportation.gov/report.pdf", '"changed"', False),
        (500, "https://www.transportation.gov/report.pdf", '"same"', False),
    ],
)
def test_unchanged_requires_direct_matching_304(monkeypatch, status, response_url, etag, expected):
    headers = Message()
    headers["ETag"] = etag

    class Opener:
        def open(self, request, timeout):
            assert request.get_header("If-none-match") == '"same"'
            assert request.get_header("Accept") == "application/pdf"
            raise HTTPError(response_url, status, "response", headers, None)

    monkeypatch.setattr(probe, "build_opener", lambda *args: Opener())
    assert probe.unchanged("https://www.transportation.gov/report.pdf", '"same"') is expected
    assert not probe.unchanged("https://www.transportation.gov/report.pdf", 'W/"weak"')
