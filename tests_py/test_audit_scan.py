import csv
import io
import json
import zipfile

import pytest

from aviation import audit_scan


def test_scan_compares_and_indexes_exceptions(tmp_path, monkeypatch):
    binary = tmp_path / "audit"
    binary.write_text(
        "#!/usr/bin/env python3\nimport sys\nfor line in sys.stdin:\n print('late pass pass fail', flush=True)\n"
    )
    binary.chmod(0o755)
    monkeypatch.setattr(audit_scan, "BINARY", binary)
    fields = (*audit_scan.IDENTITY, *audit_scan.FIELDS)
    values = ("2025-01-03", "AA", "42", "JFK", "LAX", 0, 0, 20, 1, 10, 110, 100, 90, 10, 10, 9, 0, 0, 0, 0, 0)
    text = io.StringIO(newline="")
    writer = csv.writer(text)
    writer.writerow(fields)
    writer.writerow(values)
    archive = tmp_path / "data.zip"
    with zipfile.ZipFile(archive, "w") as z:
        z.writestr("data.csv", text.getvalue())
    exceptions = tmp_path / "exceptions.jsonl"
    result = audit_scan.scan(archive, "2025-01", exceptions)["AMERICAN AIRLINES"]
    assert result["scheduled"] == result["late"] == 1
    assert result["checks"]["cause_minutes"]["fail"] == 1
    assert result["code9"] == result["cause_zero"] == 1
    entry = json.loads(exceptions.read_text())
    assert entry["csvRow"] == 2
    assert entry["sql"] == entry["lean"] == ["late", "pass", "pass", "fail"]
    assert entry["fields"]["DivAirportLandings"] == 9


def test_rejects_fractional_minutes(tmp_path):
    fields = (*audit_scan.IDENTITY, *audit_scan.FIELDS)
    values = (
        "2025-01-03",
        "AA",
        "42",
        "JFK",
        "LAX",
        0,
        0,
        "20.5",
        1,
        10,
        110,
        100,
        90,
        10,
        10,
        0,
        0,
        0,
        0,
        0,
        0,
    )
    text = io.StringIO(newline="")
    writer = csv.writer(text)
    writer.writerow(fields)
    writer.writerow(values)
    archive = tmp_path / "data.zip"
    with zipfile.ZipFile(archive, "w") as z:
        z.writestr("data.csv", text.getvalue())
    with pytest.raises(ValueError, match="noninteger"):
        audit_scan.scan(archive, "2025-01", tmp_path / "exceptions")


def test_wrong_checker_output_blocks_aggregation(tmp_path, monkeypatch):
    binary = tmp_path / "audit"
    binary.write_text("#!/bin/sh\necho 'on_time pass pass na'\n")
    binary.chmod(0o755)
    monkeypatch.setattr(audit_scan, "BINARY", binary)
    fields = (*audit_scan.IDENTITY, *audit_scan.FIELDS)
    values = ("2025-01-03", "AA", "42", "JFK", "LAX", 0, 0, 15, 1, 5, 110, 100, 90, 10, 10, 0, 15, 0, 0, 0, 0)
    text = io.StringIO(newline="")
    writer = csv.writer(text)
    writer.writerows((fields, values))
    archive = tmp_path / "data.zip"
    with zipfile.ZipFile(archive, "w") as z:
        z.writestr("data.csv", text.getvalue())
    with pytest.raises(ValueError, match="SQL and Lean disagree"):
        audit_scan.scan(archive, "2025-01", tmp_path / "exceptions")
