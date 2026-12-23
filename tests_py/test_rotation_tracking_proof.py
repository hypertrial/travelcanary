import csv

import pytest

from scripts.rotation_tracking_proof import FIELDS, certify, read_rows


def write(path, **changes):
    row = dict(
        zip(FIELDS, ["case-1", "abcdef", "123456", "1000", "1060", "40", "-70", "42", "-71"], strict=True)
    )
    row.update(changes)
    with path.open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS)
        w.writeheader()
        w.writerow(row)


def test_lean_certificate_and_rejected_pairs(tmp_path):
    source, output = tmp_path / "pairs.csv", tmp_path / "certificate.lean"
    write(source)
    assert certify(source, output) == 1
    assert "theorem checked0" in output.read_text()
    before = output.read_text()
    for changes in ({"icao_b": "ABCDEF"}, {"time_b": "1060.000001"}, {"lat_b": "40.00001"}):
        write(source, **changes)
        with pytest.raises(ValueError, match="Lean certificate rejected"):
            certify(source, output)
        assert output.read_text() == before


def test_invalid_inputs(tmp_path):
    source = tmp_path / "pairs.csv"
    for changes in (
        {"lat_a": "90.1"},
        {"lon_b": "181"},
        {"icao_a": "bad"},
        {"time_a": "1.0000001"},
        {"lat_a": "NaN"},
        {"case_id": ""},
    ):
        write(source, **changes)
        with pytest.raises(ValueError):
            read_rows(source)
