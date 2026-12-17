"""Strict discovery must reject incomplete and ambiguous official listings."""

import pytest

from aviation import archive, sources


def test_strict_discovery_rejects_ambiguous_and_conflicting_urls(monkeypatch):
    annual = '<a href="/one">Air Travel Consumer Report</a>'
    detail = 'Flight Delays: January 2026 <a href="/atcr-a.pdf">a</a>'
    pages = {"one": detail}

    def get(url, limit):
        if url.endswith("/one"):
            return pages["one"].encode()
        if url.endswith("/two"):
            return pages["two"].encode()
        return annual.encode()

    monkeypatch.setattr(sources, "_get", get)
    assert sources.discover(strict=True)["2026-01"].endswith("atcr-a.pdf")
    pages["one"] += '<a href="/atcr-b.pdf">b</a>'
    with pytest.raises(ValueError, match="Ambiguous"):
        sources.discover(strict=True)
    pages["one"] = detail
    pages["two"] = detail.replace("atcr-a", "atcr-b")
    annual += '<a href="/two">Air Travel Consumer Report</a>'
    with pytest.raises(ValueError, match="Conflicting"):
        sources.discover(strict=True)


def test_missing_interior_month_does_not_advance_discovery(tmp_path, monkeypatch):
    monkeypatch.setenv("TRAVELCANARY_FAST_DISCOVERY", "true")
    end = max(archive.REGISTRY)
    catalog = {month: "https://www.transportation.gov/atcr.pdf" for month in archive.months(end, 36)}
    catalog.pop(archive.months(end, 36)[10])
    monkeypatch.setattr(archive.sources, "discover", lambda **kwargs: catalog)
    with archive.Store(tmp_path / "store") as store:
        monkeypatch.setattr(store, "acquire", lambda *args: "available")
        assert not store.backfill(36, refresh=True)
        assert store.setting("lastDiscovery") is None
        assert store.setting("lastSuccess") is None
        assert store.setting("lastRevisionSweep") is None


def test_extended_window_rechecks_oldest_revised_report(tmp_path, monkeypatch):
    monkeypatch.setenv("TRAVELCANARY_FAST_DISCOVERY", "true")
    window = archive.months("2026-11", 37)
    catalog = {month: "https://www.transportation.gov/atcr.pdf" for month in window}
    catalog[window[0]] = "https://www.transportation.gov/atcr-revised.pdf"
    monkeypatch.setattr(archive.sources, "discover", lambda **kwargs: catalog)
    calls = []

    def acquire(month, kind, urls):
        calls.append((month, kind, urls))
        return "unavailable" if month == window[0] and kind == "report" else "available"

    with archive.Store(tmp_path / "store") as store:
        monkeypatch.setattr(store, "acquire", acquire)
        assert not store.backfill(36, refresh=True)
        assert (window[0], "report", [catalog[window[0]]]) in calls
        assert store.setting("lastSuccess") is None
        assert store.setting("lastRevisionSweep") is None
