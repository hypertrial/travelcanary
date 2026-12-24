import hashlib
import json
import sqlite3
import zipfile

import pytest

from scripts.alaska4_mechanism import run


def test_inventory_controls_and_changed_source(tmp_path):
    data = tmp_path / "data"
    source = data / "frozen-20261220"
    source.mkdir(parents=True)
    header = "FlightDate,Reporting_Airline,Origin,Dest,OriginState,DestState,Tail_Number,Flight_Number_Reporting_Airline,Cancelled,Diverted\n"
    for month in range(1, 11):
        path = source / f"2026-{month:02d}.zip"
        day = f"2026-{month:02d}-01"
        rows = (
            f"{day},AS,HNL,LAX,HI,CA, n123as ,1,0,0\n"
            f"{day},HA,HNL,LAX,HI,CA,N123HA,2,0,0\n"
            f"{day},AS,HNL,OGG,HI,HI,,3,,0\n"
        )
        with zipfile.ZipFile(path, "w") as archive:
            archive.writestr("records.csv", header + rows)
        path.with_suffix(".zip.json").write_text(
            json.dumps({"sha": hashlib.sha256(path.read_bytes()).hexdigest(), "url": "https://example.test"})
        )
    out = tmp_path / "result"
    result = run(data, out)
    assert result["python_sql_count_match"]
    assert result["route_day_peer_controls"] == {"alaska_legs": 20, "matched_legs": 10, "pairs": 10}
    db = sqlite3.connect(out / "records.sqlite")
    assert db.execute('SELECT raw_tail,tail FROM records WHERE leg_id="2026-01_2"').fetchone() == (
        " n123as ",
        "N123AS",
    )
    assert db.execute('SELECT eligible FROM records WHERE leg_id="2026-01_4"').fetchone() == (0,)
    db.close()
    with pytest.raises(ValueError, match="fresh"):
        run(data, out)
    (source / "2026-01.zip").write_bytes(b"changed")
    with pytest.raises(ValueError, match="changed source"):
        run(data, tmp_path / "other")
    assert not (tmp_path / "other").exists()


def test_stage_witnesses_are_distinct():
    from scripts.alaska4_mechanism import stage_certificate

    witnesses = stage_certificate()["witnesses"]
    assert witnesses == [
        {"carrier_changed": True, "processor_changed": False, "public_tail": "AS"},
        {"carrier_changed": False, "processor_changed": True, "public_tail": "AS"},
    ]
