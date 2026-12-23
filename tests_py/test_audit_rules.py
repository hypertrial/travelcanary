import csv
import io
import zipfile

from aviation.audit_rules import FIELDS, IDENTITY, extra


def test_extra_counts_rules_and_union_airports(tmp_path):
    fields = IDENTITY + FIELDS
    base = dict.fromkeys(fields, "")
    base.update(
        FlightDate="2025-01-03",
        Reporting_Airline="AA",
        Flight_Number_Reporting_Airline="1",
        Origin="JFK",
        Dest="LAX",
        Flights="1",
        Cancelled="0",
        Diverted="0",
        CRSElapsedTime="100",
        DepDelay="-16",
        DepDelayMinutes="0",
        DepDel15="0",
        DepartureDelayGroups="-2",
        ArrDelay="15",
        ArrDelayMinutes="15",
        ArrDel15="1",
        ArrivalDelayGroups="1",
    )
    bad = {
        **base,
        "Origin": "LAX",
        "Dest": "ORD",
        "DepDelay": "15",
        "DepDelayMinutes": "0",
        "DepDel15": "0",
        "DepartureDelayGroups": "0",
        "DivAirportLandings": "9",
        "TaxiOut": "-1",
        "Flights": "2",
    }
    cancelled = {
        **base,
        "Cancelled": "1",
        "CancellationCode": "A",
        "DivAirportLandings": "9",
        "DepDelay": "",
        "DepDelayMinutes": "",
        "DepDel15": "",
        "DepartureDelayGroups": "",
        "ArrDelay": "",
        "ArrDelayMinutes": "",
        "ArrDel15": "",
        "ArrivalDelayGroups": "",
    }
    text = io.StringIO(newline="")
    writer = csv.DictWriter(text, fieldnames=fields)
    writer.writeheader()
    writer.writerows((base, bad, cancelled))
    path = tmp_path / "data.zip"
    with zipfile.ZipFile(path, "w") as archive:
        archive.writestr("data.csv", text.getvalue())
    r = extra(path, "2025-01")["AMERICAN AIRLINES"]
    assert r["airports"] == 3
    for rule in (
        "departure_minutes",
        "departure_indicator",
        "departure_group",
        "nonnegative_durations",
        "flight_units",
        "code9_status",
    ):
        assert r["checks"][rule]["fail"] == 1
    assert r["checks"]["arrival_group"]["pass"] == 2
    assert r["checks"]["departure_group"]["na"] == 1
    assert r["checks"]["code9_status"]["pass"] == 1
    assert len(r["exceptions"]) == 1
    assert r["exceptions"][0]["csvRow"] == 3
    assert len(r["exceptions"][0]["rules"]) == 6
