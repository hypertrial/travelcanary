"""Recovery, trust boundaries and publication atomicity."""

import json
from urllib.error import HTTPError

import pytest
from test_models import row

from aviation import archive, publish

MONTH = "2026-01"
URL = "https://www.transportation.gov/study.pdf"


@pytest.fixture
def workspace(tmp_path, monkeypatch):
    path = tmp_path / "sample.pdf"
    path.write_bytes(b"A")
    monkeypatch.setattr(archive.reports, "parse", lambda *args: [row()])
    with archive.Store(tmp_path.resolve() / "research") as store:
        yield store, path


def reviewed(store, path):
    return store.ingest(path, MONTH, URL, origin="operator-reviewed")


def test_month_sequence():
    window = archive.months("2026-10", 36)
    assert window[0] == "2023-11" and window[-1] == "2026-10"
    assert len(set(window)) == 36


def test_edition_reversion_and_repeated_import(workspace):
    store, path = workspace
    with pytest.raises(ValueError, match="reviewed"):
        store.ingest(path, MONTH, URL)
    a = reviewed(store, path)
    reviewed(store, path)
    path.write_bytes(b"B")
    b = reviewed(store, path)
    path.write_bytes(b"A")
    reviewed(store, path)
    assert [e["sha"] for e in store.editions(MONTH, "report")] == [a, b, a]
    assert len(list(store.objects.iterdir())) == 2
    with store.db:
        store.db.execute("update timeline set origin='baseline'")
    assert not store.editions(MONTH, "report")
    assert not publish.inputs(store)[1]
    reviewed(store, path)
    assert len(store.editions(MONTH, "report")) == 1


def test_cached_original_repair_and_reviewed_renormalization(workspace, monkeypatch):
    store, path = workspace
    sha = reviewed(store, path)
    store.original(sha).write_bytes(b"corrupt")
    with pytest.raises(ValueError, match="corrupt"):
        publish.inputs(store)
    reviewed(store, path)
    assert store.original(sha).read_bytes() == b"A"
    monkeypatch.setattr(archive.reports, "parse", lambda *args: [{**row(), "page": 2}])
    with pytest.raises(ValueError, match="extraction"):
        store.ingest(path, MONTH, URL, origin="download")
    reviewed(store, path)
    assert [json.loads(e["normalized"])[0]["page"] for e in store.editions(MONTH, "report")] == [2, 1]
    assert publish.inputs(store)[1][0]["input"]["page"] == 2


def test_failure_does_not_supersede_available_edition(workspace, monkeypatch):
    store, path = workspace
    reviewed(store, path)

    def unavailable(*args):
        raise HTTPError(URL, 403, "not available", {}, None)

    monkeypatch.setattr(archive.sources, "download", unavailable)
    assert store.acquire(MONTH, "report", [URL]) == "HTTP 403"
    coverage, items = publish.inputs(store)
    month = next(c for c in coverage if c["month"] == MONTH)
    assert len(items) == 1 and month["report"] == "available" and "retained" in month["note"]


def test_limits_and_links_reject_before_writing(workspace, monkeypatch):
    store, path = workspace
    link = path.with_name("alias.pdf")
    link.symlink_to(path)
    with pytest.raises(ValueError):
        reviewed(store, link)
    monkeypatch.setattr(archive, "LIMIT", 1)
    with pytest.raises(OSError, match="budget"):
        reviewed(store, path)
    assert not list(store.objects.iterdir())
    assert not store.editions(MONTH, "report")


def test_interrupted_publish_preserves_complete_snapshot(workspace, monkeypatch):
    store, path = workspace
    reviewed(store, path)
    previous = publish.publish(store)
    path.write_bytes(b"B")
    reviewed(store, path)

    def failure(*args):
        raise OSError("interrupted")

    monkeypatch.setattr(publish, "kit", failure)
    with pytest.raises(OSError, match="interrupted"):
        publish.publish(store)
    assert publish.latest(store) == previous


def test_content_address_never_masks_corruption(workspace):
    store, _ = workspace
    key = publish.write_artifact(store, b"example", "json").split("/")[-1]
    (store.public / "assets" / key).write_bytes(b"modified")
    with pytest.raises(ValueError, match="Corrupt immutable"):
        publish.write_artifact(store, b"example", "json")


@pytest.mark.parametrize("status", ["UNKNOWN", "TIMEOUT", "ERROR"])
def test_inconclusive_solver_keeps_previous_publication(workspace, monkeypatch, status):
    store, path = workspace
    reviewed(store, path)
    previous = publish.publish(store)
    monkeypatch.setattr(publish.verify, "evaluate", lambda rows: [{"counts": {"status": status}}])
    with pytest.raises(ValueError, match=status):
        publish.publish(store)
    assert publish.latest(store) == previous
    assert status in store.setting("last_inconclusive")


def test_flight_only_archive_requires_intact_original(workspace, monkeypatch):
    store, path = workspace
    flights = path.with_suffix(".zip")
    flights.write_bytes(b"synthetic archive")
    monkeypatch.setattr(archive.flights, "parse", lambda *args: {"EXAMPLE AIR": {"scheduled": 1}})
    sha = store.ingest(flights, MONTH, origin="operator-reviewed")
    store.original(sha).write_bytes(b"broken")
    with pytest.raises(ValueError, match="corrupt"):
        publish.inputs(store)


def test_baseline_metadata_cannot_move_study_window(workspace):
    store, path = workspace
    csv = path.with_suffix(".csv")
    csv.write_bytes(b"baseline")
    with pytest.raises(ValueError, match="supplies its own"):
        store.ingest(csv, "2099-12")
    assert store.setting("end") is None


def test_backfill_ignores_unreviewed_future_releases(workspace, monkeypatch):
    store, _ = workspace
    monkeypatch.setattr(archive.sources, "discover", lambda: {"2027-01": URL})
    calls = []
    monkeypatch.setattr(store, "acquire", lambda m, k, urls: calls.append((m, k)))
    store.backfill(1)
    assert store.setting("end") == max(archive.REGISTRY)
    assert calls == [(max(archive.REGISTRY), k) for k in archive.KINDS]
    calls.clear()
    store.backfill(120)
    assert min(m for m, _ in calls) == "2023-01"
    assert (
        store.db.execute("SELECT result FROM attempts WHERE month='2022-12'").fetchone()[0]
        == "outside reviewed reporting rules"
    )


def test_later_import_and_discovery_gaps_keep_launch_months(workspace, monkeypatch):
    store, _ = workspace
    store.extend_window("2026-11")
    coverage, _ = publish.inputs(store)
    assert [r["month"] for r in coverage] == archive.months("2026-11", 37)
    # An earlier installation may have advanced the end without extending the count.
    store.set("count", 36)
    monkeypatch.setattr(archive.sources, "discover", lambda: {"2026-12": URL})
    monkeypatch.setattr(store, "acquire", lambda *args: "available")
    store.backfill(1)
    coverage, _ = publish.inputs(store)
    assert [r["month"] for r in coverage] == archive.months("2026-12", 38)
    store.backfill(1)
    assert int(store.setting("count")) == 38
