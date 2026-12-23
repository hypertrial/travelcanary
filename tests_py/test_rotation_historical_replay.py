import csv
import gzip
import hashlib
import io
import json
import tarfile

import duckdb
import pytest

from aviation.adsb.source import address
from scripts import rotation_historical_replay as replay
from scripts.rotation_tracking_proof import FIELDS


def fixture(tmp_path, monkeypatch):
    patterns, work, archive, evidence = [tmp_path / x for x in ("patterns", "work", "archive", "evidence")]
    for path in (patterns, work, archive, evidence):
        path.mkdir()
    (work / "airports.csv").write_text("iata,tz\nAAA,UTC\nBBB,UTC\n")
    db = duckdb.connect()
    db.execute(
        """copy (select * from (values
        ('2024-03',1,'2024-03-09','AAA','BBB','DL','N1','1',1000,2000),
        ('2024-03',2,'2024-03-09','AAA','BBB','DL','N1','2',1000,2000))
        t(period,csv_row,FlightDate,Origin,Dest,carrier,tail,Flight_Number_Reporting_Airline,st,fin)
        cross join (select 0 TaxiOut, 0 TaxiIn)) to ? (format parquet)""",
        [str(patterns / "legs.parquet")],
    )
    db.execute(
        """copy (select '2024-03' a_month, 1 a_row, '2024-03' b_month, 2 b_row,
        1000 a_start, 1000 b_start, 2000 a_end, 2000 b_end, true clocks_agree)
        to ? (format parquet)""",
        [str(patterns / "cases.parquet")],
    )
    db.close()
    monkeypatch.setattr(replay, "check_bts", lambda db, work, record, zones, carrier: (60000, 120000))
    monkeypatch.setattr(replay, "match", lambda leg, points: points)
    ids = [address("N478AS"), address("N478HA")]
    legs, selected = [], []
    for i, (ident, reg) in enumerate(zip(ids, ("N478AS", "N478HA"), strict=True), 1):
        leg = dict(
            period="2024-03",
            csv_row=i,
            tail="N1",
            carrier="DL",
            flight=str(i),
            Origin="AAA",
            Dest="BBB",
            takeoff=60000,
            landing=120000,
            call="DAL" + str(i),
        )
        legs.append(dict(leg=leg, candidates=[[ident, reg]], status="different"))
        trace = dict(
            icao=ident,
            r=reg,
            timestamp=70000,
            trace=[[0, i * 5, 0, 1000, None, None, None, None, {"flight": "DAL" + str(i)}, "adsb_icao"]],
        )
        data = gzip.compress(json.dumps(trace).encode())
        selected.append((ident, data))
    monkeypatch.setattr(replay, "selection", lambda patterns: {"2024-03-09": [hit["leg"] for hit in legs]})
    sources = {}
    for day in replay.DAYS:
        tag = "v" + day.replace("-", ".") + "-planes-readsb-prod-0"
        path = archive / (tag + ".tar")
        receipts = []
        with tarfile.open(path, "w") as tar:
            if day == "2024-03-09":
                for ident, data in selected:
                    name = f"traces/{ident}.json"
                    item = tarfile.TarInfo(name)
                    item.size = len(data)
                    tar.addfile(item, io.BytesIO(data))
                    receipts.append(dict(icao=ident, member=name, sha256=hashlib.sha256(data).hexdigest()))
        digest = hashlib.sha256(path.read_bytes()).hexdigest()
        meta = {
            "tag_name": tag,
            "assets": [{"name": path.name, "size": path.stat().st_size, "digest": "sha256:" + digest}],
        }
        (archive / (day.replace("-", ".") + "-prod.json")).write_text(json.dumps(meta))
        _, receipt = replay.parts(archive, day)
        receipt["selected_members"] = receipts
        sources[day] = receipt
    case_id = "2024-03_1_2024-03_2"
    details = dict(records=legs, results={case_id: "separated"}, sources=sources)
    (evidence / "details.json").write_text(json.dumps(details))
    with (evidence / "observations.csv").open("w", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(FIELDS)
        writer.writerow([case_id, *ids, "70000", "70000", "5", "0", "10", "0"])
    (evidence / "Positions.lean").write_text("synthetic")
    return patterns, work, archive, evidence, details


def test_replays_original_members_and_rejects_changed_position(tmp_path, monkeypatch):
    patterns, work, archive, evidence, _ = fixture(tmp_path, monkeypatch)
    assert replay.run(patterns, work, archive, evidence, tmp_path / "out")["pairs"] == 1
    p = evidence / "observations.csv"
    p.write_text(p.read_text().replace(",5,0,10,0", ",6,0,10,0"))
    with pytest.raises(ValueError, match="observation missing"):
        replay.run(patterns, work, archive, evidence, tmp_path / "out2")


def test_zero_pairs_is_inconclusive_and_coverage_fails_closed(tmp_path, monkeypatch):
    patterns, work, archive, evidence, details = fixture(tmp_path, monkeypatch)
    (evidence / "observations.csv").write_text(",".join(FIELDS) + "\n")
    with pytest.raises(ValueError, match="coverage"):
        replay.run(patterns, work, archive, evidence, tmp_path / "bad")
    details["results"] = {}
    (evidence / "details.json").write_text(json.dumps(details))
    (evidence / "Positions.lean").unlink()
    assert replay.run(patterns, work, archive, evidence, tmp_path / "empty")["status"] == "inconclusive"


def test_rejects_changed_archive(tmp_path, monkeypatch):
    patterns, work, archive, evidence, _ = fixture(tmp_path, monkeypatch)
    path = next(archive.glob("*03.09*.tar"))
    with path.open("ab") as f:
        f.write(b"tamper")
    with pytest.raises(ValueError, match="size mismatch"):
        replay.run(patterns, work, archive, evidence, tmp_path / "bad")
