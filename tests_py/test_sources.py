import csv
import io
import zipfile

import pytest

from aviation import flights, reports, sources


def test_urls_restrict_sources(tmp_path):
    assert sources.flight_url("2026-09").endswith("_2026_9.zip")
    with pytest.raises(ValueError):
        sources.flight_url("2026-13")
    with pytest.raises(ValueError):
        sources.download("https://example.com/a", tmp_path / "a", 100)


def test_table_requires_full_population():
    with pytest.raises(ValueError):
        reports._read_table("TABLE 7A. CAUSES OF DELAY SEPTEMBER 2026 REPORTING OPERATING CARRIER", "2026-09")
    with pytest.raises(ValueError):
        reports._read_table("", "2027-01")


def test_flight_arithmetic_and_missing(tmp_path):
    row = {name: "" for name in flights.REQUIRED}
    row.update(
        FlightDate="2026-09-01",
        Flight_Number_Reporting_Airline="123",
        Origin="ATL",
        Dest="BOS",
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
        CarrierDelay="10",
        WeatherDelay="0",
        NASDelay="10",
        SecurityDelay="0",
        LateAircraftDelay="0",
    )
    buf = io.StringIO()
    writer = csv.DictWriter(buf, fieldnames=sorted(row))
    writer.writeheader()
    writer.writerow(row)
    path = tmp_path / "sample.zip"
    with zipfile.ZipFile(path, "w") as z:
        z.writestr("flights.csv", buf.getvalue())
    result = flights.parse(path, "2026-09")["SOUTHWEST AIRLINES"]
    assert result["scheduled"] == 1 and result["checks"]["cause_minutes"]["pass"] == 1
    assert result["allocation"]["CarrierDelay"] == "1/2"
    with pytest.raises(ValueError):
        flights.parse(path, "2026-08")


def test_dual_decoders_reliability_tables(tmp_path, monkeypatch):
    names = ["ALASKA AIRLINES", "ALLEGIANT AIR", "AMERICAN AIRLINES", "DELTA AIR LINES", "SOUTHWEST AIRLINES"]
    one = (
        "TABLE 1A. REPORTING OPERATING CARRIER\nSEPTEMBER 2026\nCARRIER1 NUMBER OF AIRPORTS REPORTED PERCENT OF ON-TIME ARRIVALS RANK\n"
        + "\n".join(f"{n} 1 80.0 {i}" for i, n in enumerate(names, 1))
    )
    six = (
        "TABLE 6A. REPORTING OPERATING CARRIER\nSEPTEMBER 2026\nCARRIER1 NUMBER OF AIRPORTS REPORTED FLIGHT OPERATIONS SCHEDULED FLIGHT OPERATIONS CANCELLED PERCENT OF OPERATIONS CANCELLED RANK\n"
        + "\n".join(f"{n} 1 100 1 1.0 {i}" for i, n in enumerate(names, 1))
    )
    values = "100 80 80.00 1 1.00 1 1.00 4 4.00 4 4.00 4 4.00 3 3.00 3 3.00"
    seven = (
        "TABLE 7A. CAUSES OF DELAY BY REPORTING OPERATING CARRIER\nSEPTEMBER 2026\nCARRIER1 TOTAL RECORDS ON TIME % ON TIME CANCELLED % CANCELLED DIVERTED % DIVERTED AIR CARRIER DELAY % AIR CARRIER DELAY EXTREME WEATHER DELAY % EXTREME WEATHER DELAY NATIONAL AVIATION SYSTEM DELAY % NATIONAL AVIATION SYSTEM DELAY SECURITY DELAY % SECURITY DELAY LATE ARRIVING AIRCRAFT DELAY % LATE ARRIVING AIRCRAFT DELAY\n"
        + "\n".join(f"{n} {values}" for n in names)
        + "\nTOTAL 500 400 80.00 5 1.00 5 1.00 20 4.00 20 4.00 20 4.00 15 3.00 15 3.00"
    )
    text = f"{one}\x0c{six}\x0c{seven}"
    rows = reports._read_all(text, "2026-09")
    assert len(rows) == 5 and rows[-1]["reliability"]["cancelled_rank"] == 5
    monkeypatch.setattr(
        reports.subprocess, "run", lambda *a, **kw: type("Result", (), {"stdout": text.encode()})()
    )
    import pdfplumber

    class Document:
        def __init__(self):
            self.pages = [
                type("Page", (), {"extract_text": lambda self, value=value: value})()
                for value in [one, six, seven]
            ]

        def __enter__(self):
            return self

        def __exit__(self, *args):
            pass

    monkeypatch.setattr(pdfplumber, "open", lambda _: Document())
    path = tmp_path / "sample.pdf"
    path.write_bytes(b"%PDF-synthetic")
    assert reports.parse(path, "2026-09") == rows
    monkeypatch.setattr(
        reports.subprocess,
        "run",
        lambda *a, **kw: type("Result", (), {"stdout": text.replace("80.00", "81.00", 1).encode()})(),
    )
    with pytest.raises(ValueError, match="disagree"):
        reports.parse(path, "2026-09")


def test_numeric_bounds():
    for value in ["1e999999", "9" * 50, "NaN", "1000001"]:
        with pytest.raises(ValueError):
            flights.number(value)


def test_unavailable_1a_preserves_valid_7a():
    names = ["ALASKA AIRLINES", "ALLEGIANT AIR", "AMERICAN AIRLINES", "DELTA AIR LINES", "SOUTHWEST AIRLINES"]
    values = "100 80 80.00 1 1.00 1 1.00 4 4.00 4 4.00 4 4.00 3 3.00 3 3.00"
    text = (
        "TABLE 7A. CAUSES OF DELAY REPORTING OPERATING CARRIER\nSEPTEMBER 2026\nCARRIER1 TOTAL RECORDS ON TIME % ON TIME CANCELLED % CANCELLED DIVERTED % DIVERTED AIR CARRIER DELAY % AIR CARRIER DELAY EXTREME WEATHER DELAY % EXTREME WEATHER DELAY NATIONAL AVIATION SYSTEM DELAY % NATIONAL AVIATION SYSTEM DELAY SECURITY DELAY % SECURITY DELAY LATE ARRIVING AIRCRAFT DELAY % LATE ARRIVING AIRCRAFT DELAY\n"
        + "\n".join(f"{n} {values}" for n in names)
        + "\nTOTAL 500 400 80.00 5 1.00 5 1.00 20 4.00 20 4.00 20 4.00 15 3.00 15 3.00"
    )
    rows = reports._read_all(text, "2026-09")
    assert len(rows) == 5
    assert rows[0]["reliability"]["on_time_source_status"] == "UNAVAILABLE"
    assert rows[0]["reliability"]["cancelled_rank_check"] == "UNKNOWN"


def test_blank_numeric_value_is_unknown():
    assert flights.number("") is None
    assert flights.number(None) is None
    assert flights.number("0") == 0


def test_archive_rejects_unsafe_non_csv_member(tmp_path):
    path = tmp_path / "unsafe.zip"
    with zipfile.ZipFile(path, "w") as archive:
        archive.writestr("flights.csv", "header\n")
        archive.writestr("../escape.txt", "bad")
    with pytest.raises(ValueError, match="layout"):
        flights.parse(path, "2026-09")


def test_multilevel_positioned_header_and_reordering():
    headers = [" ".join(c) for c in reports.HEADER_COLUMNS]
    columns = [h.split() for h in headers]
    width = 18
    heading = []
    for line in range(max(map(len, columns))):
        cells = [(c[line] if line < len(c) else "").center(width) for c in columns]
        heading.append(("CARRIER1" if line == 0 else "").ljust(24) + "".join(cells))
    values = "100 80 80.00 1 1.00 1 1.00 4 4.00 4 4.00 4 4.00 3 3.00 3 3.00".split()
    names = ["ALASKA AIRLINES", "ALLEGIANT AIR", "AMERICAN AIRLINES", "DELTA AIR LINES", "SOUTHWEST AIRLINES"]
    rows = [n.ljust(24) + "".join(v.center(width) for v in values) for n in names]
    totals = "500 400 80.00 5 1.00 5 1.00 20 4.00 20 4.00 20 4.00 15 3.00 15 3.00".split()
    text = "\n".join(
        [
            "TABLE 7A. CAUSES OF DELAY REPORTING OPERATING CARRIER",
            "SEPTEMBER 2026",
            *heading,
            *rows,
            "TOTAL".ljust(24) + "".join(v.center(width) for v in totals),
        ]
    )
    assert len(reports._read_table(text, "2026-09")) == 5
    bad = list(columns)
    bad[7], bad[9] = bad[9], bad[7]
    bad_heading = [
        ("CARRIER1" if line == 0 else "").ljust(24)
        + "".join((c[line] if line < len(c) else "").center(width) for c in bad)
        for line in range(max(map(len, bad)))
    ]
    bad_text = text.replace("\n".join(heading), "\n".join(bad_heading))
    with pytest.raises(ValueError, match="headers"):
        reports._read_table(bad_text, "2026-09")


def test_official_requests_negotiate_index_pdf_and_archive(monkeypatch, tmp_path):
    seen = []

    class Response(io.BytesIO):
        status = 200
        headers = {}

        def geturl(self):
            return self.url

    class Opener:
        def open(self, request, timeout):
            seen.append((request.get_header("Accept"), request.get_header("User-agent")))
            reply = Response(b"test")
            reply.url = request.full_url
            return reply

    monkeypatch.setattr(sources, "build_opener", lambda *args: Opener())
    base = "https://www.transportation.gov/"
    assert sources._get(base + "reports", 100) == b"test"
    sources.download(base + "ATCR.PDF", tmp_path / "report.pdf", 100)
    sources.download(sources.flight_url("2026-10"), tmp_path / "archive.zip", 100)
    assert [kind for kind, _ in seen] == [
        "text/html,application/xhtml+xml",
        "application/pdf",
        "application/zip, application/octet-stream",
    ]
    assert all(agent == "TravelCanary/1.0 research" for _, agent in seen)
