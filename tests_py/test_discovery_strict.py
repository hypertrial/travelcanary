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


@pytest.mark.parametrize("fast", ["true", "false"])
def test_missing_interior_month_does_not_advance_discovery(tmp_path, monkeypatch, fast):
    monkeypatch.setenv("TRAVELCANARY_FAST_DISCOVERY", fast)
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


def test_direct_reports_require_reviewed_url_and_combined_periods_agree(monkeypatch):
    direct = archive.REGISTRY["2024-01"]
    index = (
        f'<a href="{direct}">March 2024 Air Travel Consumer Report</a>'
        '<a href="/detail">Air Travel Consumer Report</a>'
    )
    period = "June and January - June 2026"

    def get(url, limit):
        assert not url.endswith(".pdf")
        if url.endswith("/detail"):
            return f'Flight Delays: {period} <a href="/atcr.pdf">report</a>'.encode()
        return index.encode()

    monkeypatch.setattr(sources, "_get", get)
    found = sources.discover(strict=True)
    assert found["2024-01"] == direct
    assert found["2026-06"].endswith("/atcr.pdf")
    period = "December/January-December 2024"
    assert "2024-12" in sources.discover(strict=True)
    period = "March and January - June 2026"
    assert sources.discover(strict=True) == {"2024-01": direct}
    index = index.replace(direct, direct.replace(".pdf", "-edited.pdf"))
    with pytest.raises(ValueError, match="Unreviewed"):
        sources.discover(strict=True)
    with pytest.raises(ValueError, match="Unreviewed"):
        sources.discover()


def test_older_index_does_not_block_current_direct_report(monkeypatch):
    from datetime import date

    class FixedDate(date):
        @classmethod
        def today(cls):
            return cls(2026, 12, 18)

    def get(url, limit):
        link = "/older.pdf" if url.endswith("-2022") else archive.REGISTRY["2024-01"]
        return (
            f'<a href="{link}">Air Travel Consumer Report</a>'
            '<a href="/old.pdf">September 2023 Air Travel Consumer Report</a>'
        ).encode()

    monkeypatch.setattr(sources, "date", FixedDate)
    monkeypatch.setattr(sources, "_get", get)
    assert sources.discover(strict=True) == {"2024-01": archive.REGISTRY["2024-01"]}


@pytest.mark.parametrize("strict", [False, True])
def test_direct_and_detail_disagreement_never_selects_last_link(monkeypatch, strict):
    def get(url, limit):
        if url.endswith("/detail"):
            return b'Flight Delays: January 2024 <a href="/atcr-revised.pdf">report</a>'
        return (
            f'<a href="{archive.REGISTRY["2024-01"]}">March 2024 Air Travel Consumer Report</a>'
            '<a href="/detail">Air Travel Consumer Report</a>'
        ).encode()

    monkeypatch.setattr(sources, "_get", get)
    with pytest.raises(ValueError, match="Conflicting"):
        sources.discover(strict=strict)
