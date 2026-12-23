from pathlib import Path

import pytest

from aviation.audit_airport import _published, airport_cells


def test_missing_tables_are_rejected():
    with pytest.raises(ValueError, match="missing airport tables"):
        _published("", "2024-04")


def test_april_original_sources():
    root = Path("../travelcanary-data")
    pdf = root / "frozen-20261220/2024-04.pdf"
    archive = (
        root
        / "cutover-20261220/restored-worker/originals/d8b1e88626a7375d351962917fe5ec132660c1636dc8b91f778627c769e0e15a"
    )
    if not pdf.exists() or not archive.exists():
        pytest.skip("original sources unavailable")
    cells = airport_cells("2024-04", pdf, archive)
    assert {c["table"] for c in cells} == {"2A", "3", "4", "5"}
    cell = next(
        c
        for c in cells
        if c["table"] == "2A"
        and c["carrier"] == "ALASKA AIRLINES"
        and c["detail"]["airport"] == "ATL"
        and c["metric"] == "arrival_count"
    )
    assert (cell["published"], cell["computed"], cell["status"]) == (85, 85, "SAT")
