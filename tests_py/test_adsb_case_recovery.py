import csv
import hashlib
import json

import pytest

from scripts.adsb_case_recovery import compare_day, compare_historical, island_evidence, subset_evidence


def write_day(path, data=b"trace"):
    path.mkdir()
    item = {"icao": "a12345", "member": "traces/a.json", "sha256": "hash", "bytes": 5}
    receipt = dict(
        day="0421",
        release="url",
        source_parts={},
        trace_count=1,
        unreadable=[],
        selection="selection",
        tails=["N1"],
        selected=[item],
    )
    (path / "receipt.json").write_text(json.dumps(receipt))
    (path / "a12345.json.gz").write_bytes(data)


def test_day_requires_same_receipt_and_trace(tmp_path):
    old, new = tmp_path / "old", tmp_path / "new"
    write_day(old)
    write_day(new)
    compare_day(old, new)
    (new / "a12345.json.gz").write_bytes(b"other")
    with pytest.raises(ValueError, match="selected trace mismatch"):
        compare_day(old, new)


def test_subset_requires_all_sources_recovered(tmp_path):
    source, dest = tmp_path / "source", tmp_path / "dest"
    source.mkdir()
    witnesses = [
        {"case": {"case_id": "a"}, "first": {"sources": {"0421": "x"}}, "second": {"sources": {"0422": "y"}}},
        {"case": {"case_id": "b"}, "first": {"sources": {"0421": "x"}}, "second": {"sources": {"0501": "y"}}},
    ]
    (source / "witnesses.json").write_text(json.dumps(witnesses))
    (source / "observations.csv").write_text("case_id,value\na,1\nb,2\n")
    assert subset_evidence(source, dest) == 1
    with (dest / "observations.csv").open() as f:
        assert list(csv.DictReader(f)) == [{"case_id": "a", "value": "1"}]


def test_historical_rejects_classification_or_observation_change(tmp_path):
    old, new = tmp_path / "old", tmp_path / "new"
    for path in (old, new):
        path.mkdir()
        (path / "details.json").write_text('{"results": {"a": "separated"}}')
        (path / "summary.json").write_text("{}")
        (path / "Positions.lean").write_text("proof")
        (path / "observations.csv").write_text("case_id\n" + "".join(f"{i}\n" for i in range(2)))
    compare_historical(old, new, 2)
    (new / "details.json").write_text('{"results": {"a": "distinct"}}')
    with pytest.raises(ValueError, match="details.json mismatch"):
        compare_historical(old, new, 2)


def test_island_uses_reference_bound_april_evidence(tmp_path):
    april = tmp_path / "rotation-april-island"
    april.mkdir()
    (april / "results.json").write_bytes(b"april")
    extended = tmp_path / "rotation-extended/island"
    extended.mkdir(parents=True)
    (extended / "results.json").write_bytes(b"other dates")
    reference = {"results_sha256": hashlib.sha256(b"april").hexdigest()}
    assert island_evidence(tmp_path, reference) == april
    (april / "results.json").write_bytes(b"changed")
    with pytest.raises(ValueError, match="island evidence hash mismatch"):
        island_evidence(tmp_path, reference)
