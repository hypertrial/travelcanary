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
