import csv
import json
import zipfile
from pathlib import Path

import pytest

from scripts.rotation_registry import compare, digest, run


def test_compare_reports_missing_and_incomplete():
    assert compare(None, {}) == "missing_record"
    assert compare({"serial": "1"}, {"serial": "2"}) == "incomplete_record"


def test_snapshot_matches_addresses_and_preserves_temporal_limit(tmp_path):
    evidence, match = tmp_path / "evidence", tmp_path / "match"
    evidence.mkdir()
    match.mkdir()
    for name, headers, records in [
        ("cases.csv", ["case_id", "leg_a", "leg_b", "clocks_agree"], [["c", "a", "b", "true"]]),
        ("legs.csv", ["leg_id", "FlightDate"], [["a", "2026-01-01"], ["b", "2026-01-01"]]),
    ]:
        with (match / name).open("w", newline="") as f:
            writer = csv.writer(f)
            writer.writerow(headers)
            writer.writerows(records)
    (evidence / "associations.json").write_text(
        json.dumps(
            {
                "a": {"status": "same", "registration": "N123AS", "icao": "aaaaaa"},
                "b": {"status": "suffix", "registration": "N123HA", "icao": "bbbbbb"},
            }
        )
    )
    (evidence / "witnesses.json").write_text(json.dumps([{"case": {"case_id": "c"}}]))
    (evidence / "sources.json").write_text(
        json.dumps(
            {
                "inputs": {n: digest(match / n) for n in ("cases.csv", "legs.csv")},
                "outputs": {n: digest(evidence / n) for n in ("associations.json", "witnesses.json")},
            }
        )
    )
    archive = tmp_path / "faa.zip"
    with zipfile.ZipFile(archive, "w") as z:
        z.writestr(
            "MASTER.txt",
            "N-NUMBER,SERIAL NUMBER,MFR MDL CODE,MODE S CODE HEX\n123AS,1,1,AAAAAA\n123HA,2,2,CCCCCC\n",
        )
        z.writestr("ACFTREF.txt", "CODE,MFR,MODEL\n1,BOEING,737\n2,BOEING,717\n")
    out = tmp_path / "out"
    summary = run(evidence, match, out, [("2026-10-01", archive, "https://registry.faa.gov/example")])
    assert out.stat().st_mode & 0o077 == 0
    with pytest.raises(ValueError, match="private output"):
        run(evidence, match, Path(__file__).parent / "invalid", [])
    item = json.loads((out / "comparisons.json").read_text())[0]
    assert summary["comparisons"] == {"distinct_serial": 1}
    assert item["icao_a_matches"] is True and item["icao_b_matches"] is False
    assert item["snapshot_date"] != item["date_a"]
    empty = tmp_path / "empty"
    assert run(evidence, match, empty, [])["comparisons"] == {"missing_record": 1}
    (match / "legs.csv").write_text("changed")
    with pytest.raises(ValueError, match="input digest mismatch"):
        run(evidence, match, tmp_path / "bad", [])
