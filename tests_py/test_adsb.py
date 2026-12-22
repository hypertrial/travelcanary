"""Synthetic offline tests. No flight archive or network access required."""

import gzip
import hashlib
import io
import json
import tarfile
from pathlib import Path

import pytest

from aviation.adsb.__main__ import compare, data_root
from aviation.adsb.archive import indexed, read_range, rows, scan
from aviation.adsb.reconstruct import analyze, write
from aviation.adsb.source import address, events, flagged
from aviation.adsb.summary import summarize

CASE = dict(
    FlightDate="2026-03-10",
    Flight_Number_Reporting_Airline="9911",
    Origin="LAS",
    Dest="SNA",
    WheelsOff="0900",
    Div1WheelsOn="0930",
    Div1WheelsOff="1030",
    WheelsOn="1130",
    CRSDepTime="0900",
    DepDelay="0",
    TaxiOut="0",
    ArrDelay="85",
    Tail_Number="N2",
    Div1TailNum="N1",
)


def test_explicit_zero_only():
    r = dict(
        Reporting_Airline="WN",
        ArrDel15="1",
        ArrDelay="15",
        Cancelled="0",
        Diverted="0",
        CarrierDelay="0",
        WeatherDelay="0",
        NASDelay="0",
        SecurityDelay="0",
        LateAircraftDelay="0.0",
    )
    assert flagged(r)
    for k in ("ArrDel15", "WeatherDelay", "Cancelled"):
        assert not flagged({**r, k: ""})
    assert not flagged(dict(r, NASDelay="1"))


def test_rollover_and_registration():
    ts = events(dict(CASE, Origin="HNL", Dest="OGG", CRSDepTime="2350", WheelsOff="0010", DepDelay="20"))
    assert ts[0].isoformat() == "2026-03-11T10:10:00+00:00"
    assert ts == sorted(ts)
    assert address("N1") == "a00001"
    with pytest.raises(ValueError):
        address("N0")


def trace(reg, points):
    return gzip.compress(json.dumps(dict(r=reg, icao=address(reg), timestamp=0, trace=points)).encode())


@pytest.mark.parametrize("missing", [False, True])
def test_reconstruct_legs(tmp_path, missing):
    ts = events(CASE)
    data = {}
    for i, reg in enumerate(["N1", "N2"]):
        if missing and not i:
            continue
        start, end = [t.timestamp() for t in ts[2 * i : 2 * i + 2]]
        points = [
            [t, x, x, alt, 0, 0, 0, 0, {"flight": "SWA9911"}, "adsb_icao"]
            for t, x, alt in [
                (start - 1, 1, "ground"),
                (start, 1, 100),
                (end - 1, i + 1, 100),
                (end, i + 1, "ground"),
            ]
        ]
        data[address(reg)] = trace(reg, points)
    args = ([CASE], {"0310": data}, {"LAS": (1, 1), "SNA": (2, 2)}, tmp_path)
    analyze(*args)
    summarize(*args)
    (row,) = rows(tmp_path / "summary.csv")
    assert row["first_track"] == ("?" if missing else "N1")
    assert row["second_track"] == "N2"
    assert row["aircraft_change"] == ("Unknown" if missing else "Changed")
    assert row["return_evidence"] == ("Missing first track" if missing else "Transition")
    assert len(rows(tmp_path / "comparison.csv")) == 4


def test_split_scan_and_tamper(tmp_path):
    data = trace("N1", [])
    buf = io.BytesIO()
    with tarfile.open(fileobj=buf, mode="w") as tar:
        for name, value in [("good", data), ("bad", data[:-4])]:
            member = tarfile.TarInfo(f"traces/{name}.json")
            member.size = len(value)
            tar.addfile(member, io.BytesIO(value))
    parts = [tmp_path / "a", tmp_path / "b"]
    parts[0].write_bytes(buf.getvalue()[:520])
    parts[1].write_bytes(buf.getvalue()[520:])
    found, count, bad = scan(parts, [CASE])
    assert (count, bad) == (2, ["traces/bad.json"])
    assert found == {"a00001": data}
    write(
        tmp_path / "matches",
        "icao registration points offset size sha256",
        [["a00001", "N1", 0, 512, len(data), hashlib.sha256(data).hexdigest()]],
    )
    copy = tmp_path / "a00001.json.gz"
    copy.write_bytes(data)
    assert indexed(tmp_path, parts) == found
    copy.write_bytes(data[:-1])
    with pytest.raises(ValueError, match="disagrees"):
        indexed(tmp_path, parts)
    with pytest.raises(ValueError, match="Truncated"):
        read_range(parts, len(buf.getvalue()), 1)


def test_reject_checkout_and_changed_results(tmp_path):
    with pytest.raises(ValueError):
        data_root(Path(__file__).resolve().parents[1])
    baseline = tmp_path / "baseline"
    baseline.mkdir()
    write(tmp_path / "summary", "flight", [["A"]])
    write(baseline / "summary", "flight", [["A"], ["B"]])
    with pytest.raises(ValueError, match="row 2"):
        compare(tmp_path, baseline)
