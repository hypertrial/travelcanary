import csv
import gzip
import hashlib
import io
import json
import tarfile

import pytest

from scripts.adsb_rehearse import rehearsal_index, rehearsal_snapshot


def archive_bytes(records):
    stream = io.BytesIO()
    offsets = []
    with tarfile.open(fileobj=stream, mode="w") as archive:
        for name, record in records:
            data = gzip.compress(json.dumps(record).encode(), mtime=0)
            item = tarfile.TarInfo(name)
            item.size = len(data)
            offsets.append((stream.tell() + 512, data))
            archive.addfile(item, io.BytesIO(data))
    return stream.getvalue(), offsets


def parts(data, scratch, folder, tag, raw, names=None):
    names = names or [tag + ".tar.aa", tag + ".tar.ab"]
    assets = []
    for name, content in zip(names, (raw[:700], raw[700:]), strict=True):
        path = folder / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(content)
        dest = scratch / path.relative_to(data)
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(content)
        assets.append(
            {
                "name": tag + ".tar." + ("aa" if len(assets) == 0 else "ab"),
                "size": len(content),
                "digest": "sha256:" + hashlib.sha256(content).hexdigest(),
            }
        )
    metadata = json.dumps({"tag_name": tag, "assets": assets})
    (folder / "release.json").write_text(metadata)
    (scratch / folder.relative_to(data) / "release.json").write_text(metadata)


def test_index_scans_all_members_and_detects_missing_candidate(tmp_path):
    data, scratch = tmp_path / "data", tmp_path / "scratch"
    folder = data / "adsb/2026-03-10/0401"
    tag = "v2026.04.01-planes-readsb-prod-0"
    record = {"icao": "abcdef", "r": "N123AA", "trace": [[0]]}
    raw, [(offset, compressed)] = archive_bytes([("./traces/a.json", record)])
    parts(data, scratch, folder, tag, raw)
    (folder / "abcdef.json.gz").write_bytes(compressed)
    (folder / "count.txt").write_text("1\n")
    (folder / "unreadable.json").write_text("[]")
    with (folder / "matches.csv").open("w", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(["icao", "registration", "points", "sha256", "offset", "size"])
        writer.writerow(
            ["abcdef", "N123AA", 1, hashlib.sha256(compressed).hexdigest(), offset, len(compressed)]
        )
    cohort = [{"Tail_Number": "N123AA", "Div1TailNum": "N456AA", "Flight_Number_Reporting_Airline": "123"}]
    for original in folder.glob("*.tar.*"):
        original.unlink()
    assert rehearsal_index(data, scratch, "0401", cohort)["candidates"] == 1
    (folder / "matches.csv").write_text("icao,registration,points,sha256,offset,size\n")
    (folder / "abcdef.json.gz").unlink()
    with pytest.raises(ValueError, match="Candidate scan differs"):
        rehearsal_index(data, scratch, "0401", cohort)
    restored = scratch / "adsb/2026-03-10/0401" / (tag + ".tar.aa")
    restored.write_bytes(b"x" * restored.stat().st_size)
    with pytest.raises(ValueError, match="Digest mismatch"):
        rehearsal_index(data, scratch, "0401", cohort)


def test_snapshot_matches_saved_rows_and_detects_changed_evidence(tmp_path):
    data, scratch, output = tmp_path / "data", tmp_path / "scratch", tmp_path / "out"
    output.mkdir()
    folder = data / "adsb/2026-12-21"
    tag = "v2026.12.19-planes-readsb-staging-0"
    record = {
        "icao": "abcdef",
        "r": "N123AA",
        "ownOp": "SOUTHWEST AIRLINES",
        "timestamp": 1000,
        "trace": [[0, 0, 0, 0, 0, 0, 0, 0, {"flight": "SWA123 "}]],
    }
    raw, [(offset, compressed)] = archive_bytes([("./traces/a.json", record)])
    parts(data, scratch, folder, tag, raw, ["snapshot.tar.aa", "snapshot.tar.ab"])
    (folder / "southwest.csv").write_text(
        "registration,icao,points,first_utc,last_utc,observed_callsigns,member,joined_offset_bytes,gzip_bytes\n"
        f"N123AA,abcdef,1,1970-01-01T00:16:40+00:00,1970-01-01T00:16:40+00:00,SWA123,./traces/a.json,{offset},{len(compressed)}\n"
    )
    for original in folder.glob("*.tar.*"):
        original.unlink()
    assert rehearsal_snapshot(data, scratch, output)["trace_files"] == 1
    (output / "southwest.csv").unlink()
    (folder / "southwest.csv").write_text("registration\nwrong\n")
    with pytest.raises(ValueError, match="rows differ"):
        rehearsal_snapshot(data, scratch, output)
