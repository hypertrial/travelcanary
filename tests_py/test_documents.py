"""Exercise the actual PDF extractors and the local publication pipeline."""

import json
import textwrap

import pytest
from pypdf import PdfWriter
from pypdf.generic import DecodedStreamObject, DictionaryObject, NameObject

from aviation import publish, reports, verify
from aviation.archive import Store, filehash

NAMES = ["ALASKA AIRLINES", "ALLEGIANT AIR", "AMERICAN AIRLINES", "DELTA AIR LINES", "SOUTHWEST AIRLINES"]
VALUES = "100 80 80.00 1 1.00 1 1.00 4 4.00 4 4.00 4 4.00 3 3.00 3 3.00"
TOTAL = "500 400 80.00 5 1.00 5 1.00 20 4.00 20 4.00 20 4.00 15 3.00 15 3.00"


def make_pdf(path, rankings=True):
    writer = PdfWriter()
    pages = []
    if rankings:
        pages += [
            [
                "TABLE 1A. REPORTING OPERATING CARRIER",
                "SEPTEMBER 2026",
                "CARRIER1 NUMBER OF AIRPORTS REPORTED PERCENT OF ON-TIME ARRIVALS RANK",
            ]
            + [f"{name} 1 80.0 {i}" for i, name in enumerate(NAMES, 1)],
            [
                "TABLE 6A. REPORTING OPERATING CARRIER",
                "SEPTEMBER 2026",
                "CARRIER1 NUMBER OF AIRPORTS REPORTED FLIGHT OPERATIONS SCHEDULED FLIGHT OPERATIONS CANCELLED PERCENT OF OPERATIONS CANCELLED RANK",
            ]
            + [f"{name} 1 100 1 1.0 {i}" for i, name in enumerate(NAMES, 1)],
        ]
    pages += [
        ["TABLE 7A. CAUSES OF DELAY BY REPORTING OPERATING CARRIER", "SEPTEMBER 2026"]
        + textwrap.wrap(
            "CARRIER1 TOTAL RECORDS ON TIME % ON TIME CANCELLED % CANCELLED DIVERTED % DIVERTED AIR CARRIER DELAY % AIR CARRIER DELAY EXTREME WEATHER DELAY % EXTREME WEATHER DELAY NATIONAL AVIATION SYSTEM DELAY % NATIONAL AVIATION SYSTEM DELAY SECURITY DELAY % SECURITY DELAY LATE ARRIVING AIRCRAFT DELAY % LATE ARRIVING AIRCRAFT DELAY",
            width=95,
        )
        + [f"{name} {VALUES}" for name in NAMES]
        + ["TOTAL " + TOTAL]
    ]
    for lines in pages:
        page = writer.add_blank_page(width=1500, height=800)
        font = DictionaryObject(
            {
                NameObject("/Type"): NameObject("/Font"),
                NameObject("/Subtype"): NameObject("/Type1"),
                NameObject("/BaseFont"): NameObject("/Courier"),
            }
        )
        page[NameObject("/Resources")] = DictionaryObject(
            {NameObject("/Font"): DictionaryObject({NameObject("/F1"): writer._add_object(font)})}
        )
        commands = ["BT /F1 10 Tf 20 750 Td"]
        commands += [f"({line}) Tj 0 -18 Td" for line in lines]
        stream = DecodedStreamObject()
        stream.set_data(("\n".join(commands) + "\nET").encode())
        page[NameObject("/Contents")] = writer._add_object(stream)
    with path.open("wb") as handle:
        writer.write(handle)
    return path


def test_real_extractors_import_publish_and_replay(tmp_path):
    pdf = make_pdf(tmp_path / "report.pdf")
    parsed = reports.parse(pdf, "2026-09")
    assert len(parsed) == 5
    assert parsed[0]["page"] == 3
    assert parsed[0]["scheduled"] == 100

    with Store(tmp_path / "store") as store:
        sha = store.ingest(pdf, "2026-09", origin="operator-reviewed")
        assert sha == filehash(pdf)
        publication = publish.publish(store)
        assert publish.latest(store) == publication
        assert len(publication["rows"]) == 5
        row = publication["rows"][0]
        assert row["source"] == "report"
        assert row["sha256"] == sha
        assert row["flightStatus"] == "UNAVAILABLE"
        assert row["checks"]["counts"] == "SAT"
        evidence_path = store.public / "assets" / row["evidence"].rsplit("/", 1)[-1]
        data = json.loads(evidence_path.read_text())
        assert data["source"]["sha256"] == sha
        assert verify.replay([evidence_path]) == 1


def test_missing_ranking_tables_preserve_independent_7a(tmp_path):
    pdf = make_pdf(tmp_path / "report.pdf", rankings=False)
    rows = reports.parse(pdf, "2026-09")
    assert len(rows) == 5
    assert all(row["reliability"]["on_time_source_status"] == "UNAVAILABLE" for row in rows)
    with Store(tmp_path / "store") as store:
        store.ingest(pdf, "2026-09", origin="operator-reviewed")
        row = publish.publish(store)["rows"][0]
        assert row["checks"]["counts"] == "SAT"
        assert row["reliability"] in {"UNKNOWN", "UNAVAILABLE"}


def test_decoder_disagreement_does_not_publish(tmp_path, monkeypatch):
    pdf = make_pdf(tmp_path / "report.pdf")
    original = reports.subprocess.run

    def disagree(*args, **kwargs):
        result = original(*args, **kwargs)
        result.stdout = result.stdout.replace(b"80.00", b"81.00", 1)
        return result

    monkeypatch.setattr(reports.subprocess, "run", disagree)
    with Store(tmp_path / "store") as store:
        with pytest.raises(ValueError, match="disagree"):
            store.ingest(pdf, "2026-09", origin="operator-reviewed")
        assert not store.editions("2026-09", "report")


def test_missing_and_reordered_7a_headers_fail_closed(tmp_path):
    pdf = make_pdf(tmp_path / "valid.pdf", rankings=False)
    import pdfplumber

    with pdfplumber.open(pdf) as document:
        original = "\f".join(page.extract_text() or "" for page in document.pages)
    assert reports._read_table(original, "2026-09")
    missing = original.replace("CARRIER1 TOTAL RECORDS", "CARRIER1")
    reordered = original.replace(
        "EXTREME WEATHER DELAY % EXTREME WEATHER DELAY", "SECURITY DELAY % SECURITY DELAY", 1
    )
    for content in [missing, reordered]:
        with pytest.raises(ValueError, match="headers"):
            reports._read_table(content, "2026-09")


@pytest.mark.parametrize("table,field", [("1A", "on_time"), ("6A", "cancelled")])
def test_unrecognized_ranking_headers_do_not_invalidate_7a(tmp_path, table, field):
    import pdfplumber

    pdf = make_pdf(tmp_path / "sample.pdf")
    with pdfplumber.open(pdf) as document:
        pages = [page.extract_text() for page in document.pages]
    assert reports.parse(pdf, "2026-09")[0]["reliability"][field + "_source_status"] == "AVAILABLE"
    index = 0 if table == "1A" else 1
    original = pages[index]
    for header in ("", "CARRIER1 RANK NUMBER OF AIRPORTS REPORTED"):
        lines = original.splitlines()
        lines[2] = header
        pages[index] = "\n".join(lines)
        rows = reports._read_all("\f".join(pages), "2026-09")
        assert len(rows) == 5
        assert all(r["reliability"][field + "_source_status"] == "UNAVAILABLE" for r in rows)


def test_independent_field_mapping_detects_primary_mapping_error(tmp_path, monkeypatch):
    pdf = make_pdf(tmp_path / "report.pdf", rankings=False)
    original = reports._read_table

    def changed(text, month):
        rows = original(text, month)
        rows[0]["weather"], rows[0]["nas"] = 3, 5
        return rows

    monkeypatch.setattr(reports, "_read_table", changed)
    with pytest.raises(ValueError, match="Independent 7A field extractors disagree"):
        reports.parse(pdf, "2026-09")


def test_7a_cells_require_exact_column_order():
    class Table:
        rows = [type("Row", (), {"cells": [None] * 18})() for _ in range(3)]

        def extract(self, **kwargs):
            return [
                ["CARRIER", *[" ".join(c) for c in reports.HEADER_COLUMNS]],
                ["ALASKA AIRLINES", *(["100"] * 17)],
                ["TOTAL", *(["100"] * 17)],
            ]

    class Page:
        def find_tables(self):
            return [Table()]

    text, geometry, _ = reports._cell_table_page(Page(), "2025-04")
    assert "ALASKA AIRLINES" in text
    assert len(geometry) == 1

    class Reordered(Table):
        def extract(self, **kwargs):
            rows = super().extract(**kwargs)
            rows[0][2], rows[0][4] = rows[0][4], rows[0][2]
            return rows

    class BadPage:
        def find_tables(self):
            return [Reordered()]

    with pytest.raises(ValueError, match="ambiguous 7A cell headers"):
        reports._cell_table_page(BadPage(), "2025-04")
