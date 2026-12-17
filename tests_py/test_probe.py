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
