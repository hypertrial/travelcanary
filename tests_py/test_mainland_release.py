import gzip
import io
import tarfile

import pytest

from aviation.adsb.source import address
from scripts.mainland_provider import compare
from scripts.mainland_release import days, independently_match, proof, totals
from scripts.mainland_rescan import inspect_parts


def test_archive_gap(tmp_path):
    p = tmp_path / "bulk"
    with tarfile.open(p, "w") as f:
        for i, b in enumerate([gzip.compress(b'{"flight":"ASA123"}'), b"corrupt"]):
            m = tarfile.TarInfo(f"traces/{i}.json")
            m.size = len(b)
            f.addfile(m, io.BytesIO(b))
    result = inspect_parts([p], dict(selected=[], trace_count=2))
    assert not result["complete"] and len(result["gaps"]) == 2
    with pytest.raises(ValueError):
        inspect_parts([p], dict(selected=[], trace_count=3))


def test_cross_midnight_and_ambiguity():
    assert days(dict(takeoff=1767225600, landing=1767226200)) == {"20251231", "20260101"}
    r = dict(
        flight="42",
        tail="N204AS",
        status="suffix",
        associated_registration="N204HA",
        associated_icao=address("N204HA"),
    )
    a = dict(icao=address("N204HA"), tail="N204HA", calls={"ASA42": 2}, origin=True, destination=False)
    b = dict(a, origin=False, destination=True)
    assert independently_match(r, [a, b])
    assert not independently_match(r, [a, b, dict(b, tail="N204AS", icao=address("N204AS"))])
    assert not independently_match(r, [a])


def test_cross_feed_event_reuse():
    leg = dict(
        flight="42", Origin="ABC", Dest="XYZ", takeoff=10, landing=50, leg_id="a", FlightDate="2026-03-04"
    )
    events = {("ASA42", "KABC", "KXYZ"): [dict(takeoff=10, landing=50, key="abc")]}
    assert [
        r["classification"]
        for r in compare([leg, dict(leg, leg_id="b")], events, dict(ABC="KABC", XYZ="KXYZ"), 30)
    ] == ["ambiguous"] * 2


def test_accounting(tmp_path):
    g = totals([dict(screen="accepted", status="suffix"), dict(screen="coverage_gap", status="same")])
    assert g["conditional_suffix_range"] == [1, 2]
    proof(tmp_path, dict(periods={"before": g}, gate=dict(population=1, upper_wrong=1, eligible=False)))


def test_report_rejects_stale_challenge(tmp_path):
    from scripts.mainland_report import verify_summary

    (tmp_path / "challenge").mkdir()
    (tmp_path / "challenge/summary.json").write_text('{"script_sha256":"old"}')
    with pytest.raises(ValueError, match="stale challenge"):
        verify_summary(tmp_path)


@pytest.mark.parametrize(
    "change",
    [
        {"complete": "false"},
        {"gaps": ["missing"]},
        {"tag": "other"},
        {"selected": 2},
        {"traces": 1},
        {"day": "0102"},
    ],
)
def test_cached_rescan_requires_consistent_edition_and_coverage(tmp_path, change):
    import json

    from scripts.mainland_rescan import checked_rescan

    receipt = dict(day="0101", release="https://example.org/tag/edition", selected=[{}], trace_count=12)
    record = dict(day="0101", tag="edition", selected=1, traces=12, receipt="pin", gaps=[], complete=True)
    target = tmp_path / "0101.json"
    target.write_text(json.dumps(record))
    assert checked_rescan(target, "0101", receipt, "pin") == record
    target.write_text(json.dumps(record | change))
    with pytest.raises(ValueError, match="inconsistent rescan"):
        checked_rescan(target, "0101", receipt, "pin")


@pytest.mark.parametrize(
    "changed",
    [
        "routes/flights.csv",
        "rescans/0101.json",
        "review/routes.csv",
        "review/Accounting.lean",
        "scripts/mainland_bound.py",
        "paired_replacement",
    ],
)
def test_report_rejects_mixed_editions_before_writing(tmp_path, changed):
    import json

    from scripts.mainland_release import review_pins
    from scripts.mainland_report import render

    out = tmp_path / "review"
    for name in (
        "protocol.json",
        "challenge/certificates.csv",
        "challenge/perturbation_hits.json",
        "challenge/summary.json",
        "recurring/summary.json",
        "recurring/services.csv",
        "original/summary.json",
        "original/discrepancies.json",
        "routes/flights.csv",
        "rescans/0101.json",
        "review/Accounting.lean",
        "review/summary.json",
        "review/review.csv",
        "review/routes.csv",
        "review/reassessment.csv",
    ):
        path = tmp_path / name
        path.parent.mkdir(exist_ok=True)
        path.write_text("original")
    pins = review_pins(tmp_path, out)
    if changed == "paired_replacement":
        for path in ("challenge/perturbation_hits.json", "recurring/summary.json", "recurring/services.csv"):
            (tmp_path / path).write_text("earlier edition")
    elif changed.startswith("scripts/"):
        assert changed in pins["code"]
        pins["code"][changed] = "earlier edition"
    else:
        (tmp_path / changed).write_text("different")
    (out / "review-pins.json").write_text(json.dumps(pins))
    with pytest.raises(ValueError, match="stale review evidence"):
        render(tmp_path)
    assert not (out / "manifest.json").exists()


def test_rescan_rejects_changed_protocol_before_network(tmp_path):
    from scripts.mainland_rescan import run

    (tmp_path / "mainland-v1").mkdir()
    (tmp_path / "mainland-v1/protocol.json").write_text("{}")
    with pytest.raises(ValueError, match="protocol changed"):
        run(tmp_path)
