import csv
import hashlib
import json
import zipfile

import pytest

from scripts.alaska_v3_mechanism import cohort, run, suffix


def fixture_data(tmp_path):
    data = tmp_path / "private"
    source_dir = data / "frozen-20261220"
    source_dir.mkdir(parents=True)
    raw = (
        "FlightDate,Reporting_Airline,Origin,Dest,OriginState,DestState,Tail_Number,Flight_Number_Reporting_Airline,Cancelled,Diverted\n"
        "2026-04-21,AS,HNL,LAX,HI,CA,N123AS,1,0,0\n"
        "2026-04-22,HA,HNL,LAX,HI,CA,N123HA,2,0,0\n"
        "2026-04-22,AS,HNL,OGG,HI,HI,,3,1,0\n"
        "2026-04-22,AS,HNL,LAX,HI,CA,N123AS,4,0,0\n"
        "2026-04-22,AS,LAX,SEA,CA,WA,N123AK,5,0,0\n"
    )
    source = source_dir / "2026-04.zip"
    with zipfile.ZipFile(source, "w") as z:
        z.writestr("data.csv", raw)
    source.with_suffix(".zip.json").write_text(
        json.dumps({"sha": hashlib.sha256(source.read_bytes()).hexdigest(), "url": "https://example.test"})
    )
    base = data / "alaska-v2/review-01"
    (base / "april").mkdir(parents=True)
    normalized = base / "april/flights.csv"
    normalized.write_text(
        "leg_id,FlightDate,Origin,Dest,flight,tail,status,both_endpoints\n2026-04_2,2026-04-21,HNL,LAX,1,N123AS,suffix,True\n"
    )
    hashes = {"april/flights.csv": hashlib.sha256(normalized.read_bytes()).hexdigest()}
    for snapshot in ("2026-04-21", "2026-04-22"):
        rel = f"fixed-{snapshot}/models.csv"
        path = base / rel
        path.parent.mkdir()
        path.write_text(
            "leg_id,direct,manufacturer,alternate,alt_manufacturer,both_listed\n2026-04_2,listed,BOEING,listed,AIRBUS,True\n"
        )
        hashes[rel] = hashlib.sha256(path.read_bytes()).hexdigest()
    (base / "manifest.json").write_text(json.dumps({"files": hashes}))
    return data


def test_run_and_integrity(tmp_path):
    data = fixture_data(tmp_path)
    out = tmp_path / "out"
    result = run(data, out)
    assert result["baseline"]["matched"] == 1
    assert result["baseline"]["difference_counts"] == {}
    assert result["source"]["operator_field"] is None
    with (out / "rows.csv").open() as f:
        rows = list(csv.DictReader(f))
    assert len(rows) == 5
    assert result["baseline"]["source_frame_unmatched_ids"] == ["2026-04_5"]
    peer = next(x for x in result["route_day_peers"] if x["date"] == "2026-04-22" and x["origin"] == "HNL")
    assert peer["peer_records"] == {"HA": 1}
    control = next(x for x in result["mainland_endpoint_controls"] if x["date"] == "2026-04-22")
    assert control["non_hawaii_records"] == 1
    cutoff = next(
        x
        for x in result["placebo_cutoffs"]
        if x["cohort"] == "hawaii_mainland" and x["cutoff"] == "2026-04-22"
    )
    assert cutoff["before_AS"] == 1 and cutoff["after_AS"] == 1
    assert rows[2]["cohort"] == "interisland"
    assert rows[2]["tail_class"] == "missing"
    assert any(x["eligibility"] == "excluded_or_unknown" for x in result["daily"])
    with pytest.raises(ValueError, match="fresh"):
        run(data, out)
    (data / "frozen-20261220/2026-04.zip").write_bytes(b"changed")
    with pytest.raises(ValueError, match="changed April"):
        run(data, tmp_path / "other")


def test_cohorts_and_suffix():
    assert cohort({"OriginState": "HI", "DestState": "HI"}) == "interisland"
    assert cohort({"OriginState": "HI", "DestState": "CA"}) == "hawaii_mainland"
    assert cohort({"OriginState": "CA", "DestState": "WA"}) == "non_hawaii"
    assert suffix("n123as") == "AS"
    assert suffix("N123HA") == "HA"
    assert suffix("N123AK") == "other"
    assert suffix("") == "missing"
