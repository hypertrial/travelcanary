import gzip
import io
import json
import tarfile

import pytest

from scripts.rotation_replay import SplitFile, check_point, members


def test_split_tar_member_seek_and_boundary(tmp_path):
    payload = b"payload across splits"
    data = io.BytesIO()
    with tarfile.open(fileobj=data, mode="w") as archive:
        item = tarfile.TarInfo("./traces/example.json")
        item.size = len(payload)
        archive.addfile(item, io.BytesIO(payload))
    raw = data.getvalue()
    parts = [tmp_path / "a", tmp_path / "b"]
    parts[0].write_bytes(raw[:520])
    parts[1].write_bytes(raw[520:])
    found = members(parts, {"./traces/example.json"})
    with SplitFile(parts) as stream:
        stream.seek(found["./traces/example.json"][0])
        assert stream.read(len(payload)) == payload
    with pytest.raises(ValueError, match="missing archive member"):
        members(parts, {"missing"})


def test_point_checks_original_identity_time_position_and_callsign():
    trace = {
        "icao": "a5dee3",
        "r": "N478AS",
        "timestamp": 1000,
        "trace": [[2.25, 20.5, -150.5, 12000, None, None, None, None, {"flight": "ASA0059 "}, "adsb_icao"]],
    }
    data = gzip.compress(json.dumps(trace).encode())
    check_point(data, "a5dee3", "N478AS", "59", "1002.250000", "20.5", "-150.5")
    with pytest.raises(ValueError, match="position/callsign"):
        check_point(data, "a5dee3", "N478AS", "60", "1002.250000", "20.5", "-150.5")
    with pytest.raises(ValueError, match="aircraft identity"):
        check_point(data, "a5dee3", "N478HA", "59", "1002.250000", "20.5", "-150.5")


def test_bts_reconstruction_checks_source_clock_and_duration(tmp_path):
    from zoneinfo import ZoneInfo

    import duckdb

    from scripts.rotation_replay import check_bts

    db = duckdb.connect()
    db.execute(
        """copy (select '2026-01' period, 4::bigint csv_row, date '2026-01-01' FlightDate,
        'AS' Reporting_Airline, 'N478AS' Tail_Number, '59' Flight_Number_Reporting_Airline,
        'SEA' Origin, 'ANC' Dest, 0 Cancelled, 0 Diverted, 0 DivAirportLandings,
        39 TaxiOut, 4 TaxiIn, 188 AirTime, 231 ActualElapsedTime,
        817 CRSDepTime, -3 DepDelay, 814 DepTime, 1105 ArrTime, 853 WheelsOff, 1101 WheelsOn)
        to ? (format parquet)""",
        [str(tmp_path / "2026-01.parquet")],
    )
    record = dict(
        period="2026-01",
        csv_row="4",
        leg_id="2026-01_4",
        FlightDate="2026-01-01",
        Origin="SEA",
        Dest="ANC",
        tail="N478AS",
        flight="59",
        takeoff="1767286380",
        landing="1767297660",
    )
    zones = {"SEA": ZoneInfo("America/Los_Angeles"), "ANC": ZoneInfo("America/Anchorage")}
    assert check_bts(db, tmp_path, record, zones) == (1767286380, 1767297660)
    record["landing"] = "1767297720"
    with pytest.raises(ValueError, match="airborne interval"):
        check_bts(db, tmp_path, record, zones)
    db.close()


def test_departure_date_is_scheduled_date_not_actual_date(tmp_path):
    from datetime import UTC, datetime
    from zoneinfo import ZoneInfo

    import duckdb

    from scripts.rotation_replay import check_bts

    db = duckdb.connect()
    db.execute(
        """copy (select '2026-01' period, 9::bigint csv_row, date '2026-01-01' FlightDate,
        'AS' Reporting_Airline, 'N478AS' Tail_Number, '59' Flight_Number_Reporting_Airline,
        'SEA' Origin, 'ANC' Dest, 0 Cancelled, 0 Diverted, 0 DivAirportLandings,
        5 TaxiOut, 5 TaxiIn, 30 AirTime, 40 ActualElapsedTime,
        2350 CRSDepTime, 20 DepDelay, 10 DepTime, 50 ArrTime, 15 WheelsOff, 45 WheelsOn)
        to ? (format parquet)""",
        [str(tmp_path / "2026-01.parquet")],
    )
    start = int(datetime(2026, 1, 2, 0, 15, tzinfo=UTC).timestamp())
    record = dict(
        period="2026-01",
        csv_row="9",
        leg_id="2026-01_9",
        FlightDate="2026-01-01",
        Origin="SEA",
        Dest="ANC",
        tail="N478AS",
        flight="59",
        takeoff=str(start),
        landing=str(start + 1800),
    )
    zones = {"SEA": ZoneInfo("UTC"), "ANC": ZoneInfo("UTC")}
    assert check_bts(db, tmp_path, record, zones) == (start, start + 1800)
    db.execute(
        "create temp table incorrect as select * replace (21 as DepDelay) from read_parquet(?)",
        [str(tmp_path / "2026-01.parquet")],
    )
    db.execute("copy incorrect to ? (format parquet)", [str(tmp_path / "incorrect.parquet")])
    (tmp_path / "incorrect.parquet").replace(tmp_path / "2026-01.parquet")
    with pytest.raises(ValueError, match="scheduled departure and delay"):
        check_bts(db, tmp_path, record, zones)
    db.close()
