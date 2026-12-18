import csv
import io
import zipfile

import pytest

from aviation.independent import CAUSES, inspect_archive


def test_independent_counts_and_missing_values(tmp_path):
    base = dict(
        FlightDate="2026-06-01",
        Reporting_Airline="WN",
        Flight_Number_Reporting_Airline="247",
        Origin="LAS",
        Dest="SNA",
        ArrDelay="127.00",
        ArrDel15="1.00",
        Cancelled="0.00",
        Diverted="0.00",
        DivAirportLandings="9.00",
        **dict.fromkeys(CAUSES, "0.00"),
    )

    def write(rows):
        stream = io.StringIO(newline="")
        writer = csv.DictWriter(stream, fieldnames=list(base))
        writer.writeheader()
        writer.writerows(rows)
        path = tmp_path / "flight.zip"
        with zipfile.ZipFile(path, "w") as archive:
            archive.writestr("rows.csv", stream.getvalue())
        return path

    other = {**base, "Flight_Number_Reporting_Airline": "248", "CarrierDelay": ""}
    groups, featured = inspect_archive(write([base, other]), "2026-06")
    assert groups["WN"][:4] == (2, 1, 1, 1)
    assert featured[0][0] == "127.00"
    with pytest.raises(ValueError, match="classification"):
        inspect_archive(write([{**base, "ArrDel15": "0"}]), "2026-06")
    with pytest.raises(ValueError, match="Negative"):
        inspect_archive(write([{**base, "CarrierDelay": "-1"}]), "2026-06")
