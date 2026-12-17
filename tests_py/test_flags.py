import csv
import io
import zipfile

from aviation import flights


def test_flagged_flights_distinguish_zero_missing_and_complete(tmp_path):
    base = dict.fromkeys(flights.REQUIRED, "")
    base.update(
        FlightDate="2026-06-01",
        Flight_Number_Reporting_Airline="247",
        Origin="LAS",
        Dest="SNA",
        CRSDepTime="900",
        Reporting_Airline="WN",
        Cancelled="0",
        Diverted="0",
        ArrDelay="20",
        ArrDel15="1",
        DepDelay="10",
        ActualElapsedTime="100",
        CRSElapsedTime="90",
        AirTime="80",
        TaxiOut="15",
        TaxiIn="5",
        CarrierDelay="0",
        WeatherDelay="0",
        NASDelay="0",
        SecurityDelay="0",
        LateAircraftDelay="0",
        DivAirportLandings="9",
        Div1Airport="LAS",
        ArrTime="1300",
    )
    missing = {**base, "Flight_Number_Reporting_Airline": "248", "CarrierDelay": "", "DivAirportLandings": ""}
    complete = {
        **base,
        "Flight_Number_Reporting_Airline": "249",
        "CarrierDelay": "20",
        "DivAirportLandings": "",
    }
    buffer = io.StringIO(newline="")
    writer = csv.DictWriter(buffer, fieldnames=sorted(base))
    writer.writeheader()
    writer.writerows([base, missing, complete])
    path = tmp_path / "flights.zip"
    with zipfile.ZipFile(path, "w") as archive:
        archive.writestr("flights.csv", buffer.getvalue())
    result = flights.parse(path, "2026-06")["SOUTHWEST AIRLINES"]
    assert (result["allocation_zero"], result["allocation_missing"], result["allocation_other"]) == (1, 1, 0)
    assert result["allocation"]["CarrierDelay"] == "1"
    zero, absent = result["flagged"]
    assert zero["csvRow"] == 2 and zero["arrivalDelay"] == "20"
    assert set(zero["issues"]) == {
        "cause_minutes_zero",
        "air_return_code_9_without_cancellation_or_diversion",
    }
    assert absent["issues"] == ["cause_minutes_missing"]
    assert zero["recordId"] != absent["recordId"]
