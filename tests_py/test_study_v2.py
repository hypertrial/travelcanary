"""Synthetic acceptance checks for publication and source trust boundaries."""

import csv
import io
import subprocess
import zipfile
from copy import deepcopy

import pytest

from aviation import archive, demo, flights, publish, study


def test_demo_is_valid_and_cannot_qualify(tmp_path):
    with archive.Store(tmp_path / "store") as store:
        result = publish.publish(store, v2=True, demo=True)
        assert result["mode"] == "demo"
        assert result["feature"]["zero"] == 32
        assert study.current(store) == result
        with pytest.raises(ValueError, match="Production requires"):
            study.qualify(store, result)


def test_invalid_publication_keeps_previous_pointer(tmp_path, monkeypatch):
    with archive.Store(tmp_path / "store") as store:
        previous = publish.publish(store, v2=True, demo=True)
        original = demo.samples

        def malformed(store, flagged):
            coverage, observations = original(store, flagged)
            flagged[0]["flight"] = "bad flight number!"
            return coverage, observations

        monkeypatch.setattr(demo, "samples", malformed)
        with pytest.raises(subprocess.CalledProcessError):
            publish.publish(store, v2=True, demo=True)
        assert study.current(store) == previous


def test_scenario_threshold_and_tie_rejected():
    rows = [
        dict(
            month="2026-06",
            code="WN",
            matched=True,
            zero=19,
            scheduled=120933,
            cancelled=744,
            cancellationRank=2,
        ),
        dict(
            month="2026-06",
            code="UA",
            matched=True,
            zero=0,
            scheduled=72791,
            cancelled=452,
            cancellationRank=3,
        ),
        dict(
            month="2026-06",
            code="AA",
            matched=True,
            zero=0,
            scheduled=12663,
            cancelled=69,
            cancellationRank=1,
        ),
    ]
    assert study.scenario(rows)["threshold"] == 7
    tied = deepcopy(rows)
    tied[1].update(scheduled=120933, cancelled=745)
    assert study.scenario(tied) is None
    rows[0]["matched"] = False
    assert study.scenario(rows) is None


def test_missing_classification_remains_flagged(tmp_path):
    base = dict.fromkeys(flights.REQUIRED, "")
    base.update(
        FlightDate="2026-06-01",
        Flight_Number_Reporting_Airline="247",
        Origin="LAS",
        Dest="SNA",
        CRSDepTime="0700",
        Reporting_Airline="WN",
        Cancelled="",
        Diverted="0",
        ArrDelay="20",
        ArrDel15="1",
    )
    missing_arrival = {
        **base,
        "Flight_Number_Reporting_Airline": "248",
        "Cancelled": "0",
        "ArrDelay": "",
        "ArrDel15": "",
    }
    content = io.StringIO(newline="")
    writer = csv.DictWriter(content, fieldnames=sorted(base))
    writer.writeheader()
    writer.writerows([base, missing_arrival])
    path = tmp_path / "flights.zip"
    with zipfile.ZipFile(path, "w") as z:
        z.writestr("flights.csv", content.getvalue())
    group = flights.parse(path, "2026-06")["SOUTHWEST AIRLINES"]
    assert group["unknown"] == 2
    assert [f["issues"] for f in group["flagged"]] == [["status_unknown"], ["arrival_missing"]]
    assert group["flagged"][1]["arrivalDelay"] == ""


def test_failed_discovery_never_updates_success(tmp_path, monkeypatch):
    with archive.Store(tmp_path / "store") as store:
        monkeypatch.setattr(archive.sources, "discover", lambda: {})
        monkeypatch.setattr(store, "acquire", lambda *args: "HTTP 403")
        assert not store.backfill(1, daily=True)
        assert store.setting("lastSuccess") is None
        assert store.setting("lastDiscovery") is None


def test_changed_parser_rechecks_source_before_publishing(tmp_path, monkeypatch):
    path = tmp_path / "report.pdf"
    path.write_bytes(b"synthetic")
    from test_models import row

    monkeypatch.setattr(archive.reports, "parse", lambda *args: [row()])
    with archive.Store(tmp_path / "store") as store:
        store.ingest(path, "2026-01", origin="operator-reviewed")
        edition = store.editions("2026-01", "report")[0]
        monkeypatch.setattr(publish, "parser_key", lambda *args: "new-parser")
        monkeypatch.setattr(archive.reports, "parse", lambda *args: [{**row(), "page": 2}])
        with pytest.raises(ValueError, match="extraction policy"):
            publish.normalized(store, edition, reparse=False)


def test_parser_identity_tracks_locked_dependencies_and_pdf_binary(tmp_path, monkeypatch):
    (tmp_path / "aviation").mkdir()
    for name in ("policy.py", "reports.py", "flights.py"):
        (tmp_path / "aviation" / name).write_text(name)
    lock = tmp_path / "uv.lock"
    lock.write_text("first")
    binary = tmp_path / "pdftotext"
    binary.write_bytes(b"first")
    monkeypatch.setattr(archive, "ROOT", tmp_path)
    monkeypatch.setattr(archive.shutil, "which", lambda name: str(binary))
    sha = "a" * 64
    report = archive.parser_key("report", sha)
    flight = archive.parser_key("flights", sha)
    binary.write_bytes(b"upgrade")
    assert archive.parser_key("report", sha) != report
    assert archive.parser_key("flights", sha) == flight
    upgraded = archive.parser_key("report", sha)
    lock.write_text("second")
    assert archive.parser_key("report", sha) != upgraded
    assert archive.parser_key("flights", sha) != flight
    monkeypatch.setattr(archive.shutil, "which", lambda name: None)
    with pytest.raises(ValueError, match="Missing pdftotext"):
        archive.parser_key("report", sha)


def test_flagged_order_matches_canonical_cache_without_reordering_source_rows():
    import json

    fresh = {
        "SOUTHWEST AIRLINES": {"flagged": [{"csvRow": 4}, {"csvRow": 9}]},
        "DELTA AIR LINES": {"flagged": [{"csvRow": 7}]},
    }
    cached = json.loads(archive.canonical(fresh))
    edition = {"url": "https://www.transtats.bts.gov/example.zip", "sha": "a" * 64}
    flights = list(publish.flagged_records(fresh, edition))
    assert flights == list(publish.flagged_records(cached, edition))
    assert [f["csvRow"] for f in flights] == [7, 4, 9]
