from datetime import UTC, datetime
from zoneinfo import ZoneInfo

import pytest

from scripts.rotation_original import check_leg, integer


def test_integer_rejects_fraction_and_blank():
    assert integer("42.00") == 42
    for value in ("1.5", "", "NaN"):
        with pytest.raises(ValueError):
            integer(value)


def test_original_clock_and_identity():
    start = int(datetime(2026, 1, 1, 0, 10, tzinfo=UTC).timestamp())
    leg = dict(
        FlightDate="2025-12-31",
        flight="123",
        Origin="AAA",
        Dest="BBB",
        tail="N1",
        takeoff=str(start),
        landing=str(start + 3600),
    )
    row = dict(
        FlightDate="2025-12-31",
        Flight_Number_Reporting_Airline="123",
        Origin="AAA",
        Dest="BBB",
        Tail_Number="N1",
        Reporting_Airline="AS",
        Cancelled="0.00",
        Diverted="0.00",
        DivAirportLandings="0.00",
        TaxiOut="10.00",
        AirTime="60.00",
        TaxiIn="5.00",
        ActualElapsedTime="75.00",
        CRSDepTime="1830.00",
        DepDelay="30.00",
        DepTime="1900.00",
        WheelsOff="1910.00",
        WheelsOn="1710.00",
        ArrTime="1715.00",
    )
    zones = {"AAA": ZoneInfo("America/New_York"), "BBB": ZoneInfo("America/Los_Angeles")}
    check_leg(leg, row, zones)
    row["WheelsOn"] = "1711.00"
    with pytest.raises(ValueError, match="WheelsOn"):
        check_leg(leg, row, zones)


def test_departure_date_rollover():
    start = int(datetime(2026, 1, 2, 0, 25, tzinfo=UTC).timestamp())
    leg = dict(
        FlightDate="2026-01-01",
        flight="1",
        Origin="AAA",
        Dest="BBB",
        tail="N1",
        takeoff=str(start),
        landing=str(start + 3600),
    )
    row = dict(
        FlightDate="2026-01-01",
        Flight_Number_Reporting_Airline="1",
        Origin="AAA",
        Dest="BBB",
        Tail_Number="N1",
        Reporting_Airline="AS",
        Cancelled="0",
        Diverted="0",
        DivAirportLandings="0",
        TaxiOut="10",
        AirTime="60",
        TaxiIn="5",
        ActualElapsedTime="75",
        CRSDepTime="2350",
        DepDelay="25",
        DepTime="0015",
        WheelsOff="0025",
        WheelsOn="0125",
        ArrTime="0130",
    )
    zones = {"AAA": UTC, "BBB": UTC}
    check_leg(leg, row, zones)
    row["DepDelay"] = "24"
    with pytest.raises(ValueError, match="scheduled departure"):
        check_leg(leg, row, zones)


def test_spring_gap():
    start = int(datetime(2026, 3, 8, 7, 40, tzinfo=UTC).timestamp())
    leg = dict(
        FlightDate="2026-03-08",
        flight="1",
        Origin="AAA",
        Dest="BBB",
        tail="N1",
        takeoff=str(start),
        landing=str(start + 3600),
    )
    row = dict(
        FlightDate=leg["FlightDate"],
        Flight_Number_Reporting_Airline="1",
        Origin="AAA",
        Dest="BBB",
        Tail_Number="N1",
        Reporting_Airline="AS",
        Cancelled="0",
        Diverted="0",
        DivAirportLandings="0",
        TaxiOut="10",
        AirTime="60",
        TaxiIn="5",
        ActualElapsedTime="75",
        CRSDepTime="0230",
        DepDelay="0",
        DepTime="0330",
        WheelsOff="0340",
        WheelsOn="0440",
        ArrTime="0445",
    )
    with pytest.raises(ValueError, match="scheduled departure"):
        check_leg(leg, row, dict.fromkeys(["AAA", "BBB"], ZoneInfo("America/New_York")))
