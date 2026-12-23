import csv
import gzip
import hashlib
import io
import json
import tarfile

import pytest

from scripts.adsb_rehearse import rehearsal_index, rehearsal_snapshot, scan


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


def scan_archive(tmp_path, members):
    """Build a tar with gzipped trace payloads (or explicitly supplied bytes)."""
    path = tmp_path / "scan.tar"
    with tarfile.open(path, "w") as tar:
        for name, data in members:
            member = tarfile.TarInfo(f"traces/{name}.json")
            member.size = len(data)
            tar.addfile(member, io.BytesIO(data))
    return [path]


def padded_trace(token, offset):
    prefix = b'{"icao":"a00001","pad":"'
    assert offset >= len(prefix)
    return prefix + b"x" * (offset - len(prefix)) + token + b'"}'


@pytest.mark.parametrize("offset,expected", [(505, True), (506, False), (512, False)])
def test_scan_tail_must_fit_in_first_512_bytes(tmp_path, monkeypatch, offset, expected):
    from scripts import adsb_rehearse as archive

    monkeypatch.setattr(archive, "SCAN_CHUNK", 17)
    selected = [{"Flight_Number_Reporting_Airline": "9911", "Tail_Number": "TAILXYZ", "Div1TailNum": "OTHER"}]
    data = gzip.compress(padded_trace(b"TAILXYZ", offset))
    found, count, bad = scan(scan_archive(tmp_path, [("one", data)]), selected)
    assert (count, bad) == (1, [])
    assert found == ({"a00001": data} if expected else {})


@pytest.mark.parametrize(
    "token,expected",
    [(b"SWA9911", True), (b"SWA09911", True), (b"SWA99112", False), (b"SWA9911X", True)],
)
def test_scan_flight_pattern_across_chunks(tmp_path, monkeypatch, token, expected):
    from scripts import adsb_rehearse as archive

    monkeypatch.setattr(archive, "SCAN_CHUNK", 32)
    selected = [{"Flight_Number_Reporting_Airline": "9911", "Tail_Number": "TAILXYZ", "Div1TailNum": "OTHER"}]
    # The final digit of SWA9911 is at byte 31: the following byte is in the next chunk.
    data = gzip.compress(padded_trace(token, 25))
    found, count, bad = scan(scan_archive(tmp_path, [("one", data)]), selected)
    assert (count, bad) == (1, [])
    assert found == ({"a00001": data} if expected else {})


def test_scan_logs_corrupt_gzip_even_after_candidate_match(tmp_path, monkeypatch):
    from scripts import adsb_rehearse as archive

    monkeypatch.setattr(archive, "SCAN_CHUNK", 16)
    selected = [{"Flight_Number_Reporting_Airline": "9911", "Tail_Number": "TAILXYZ", "Div1TailNum": "OTHER"}]
    valid = gzip.compress(padded_trace(b"TAILXYZ", 30))
    corrupt = valid[:-1] + bytes([valid[-1] ^ 1])
    parts = scan_archive(tmp_path, [("corrupt", corrupt), ("truncated", valid[:-4]), ("valid", valid)])
    found, count, bad = scan(parts, selected)
    assert count == 3
    assert bad == ["traces/corrupt.json", "traces/truncated.json"]
    assert found == {"a00001": valid}


def test_scan_limits_and_large_noncandidate(tmp_path, monkeypatch):
    from scripts import adsb_rehearse as archive

    monkeypatch.setattr(archive, "SCAN_CHUNK", 16)
    selected = [{"Flight_Number_Reporting_Airline": "9911", "Tail_Number": "TAILXYZ", "Div1TailNum": "OTHER"}]
    candidate_raw = padded_trace(b"TAILXYZ", 30) + b" " * 256
    other_raw = padded_trace(b"UNRELATED", 30) + b" " * 256
    candidate = gzip.compress(candidate_raw)
    other = gzip.compress(other_raw)
    monkeypatch.setattr(archive, "MAX_COMPRESSED", max(len(candidate), len(other)) + 1)
    monkeypatch.setattr(archive, "MAX_DECODED", max(len(candidate_raw), len(other_raw)) + 1)
    monkeypatch.setattr(archive, "MAX_CANDIDATE", len(candidate_raw) - 1)
    assert scan(scan_archive(tmp_path, [("other", other)]), selected) == ({}, 1, [])
    with pytest.raises(ValueError):
        scan(scan_archive(tmp_path, [("candidate", candidate)]), selected)

    monkeypatch.setattr(archive, "MAX_CANDIDATE", len(candidate_raw) + 1)
    monkeypatch.setattr(archive, "MAX_COMPRESSED", len(other) - 1)
    with pytest.raises(ValueError):
        scan(scan_archive(tmp_path, [("other", other)]), selected)

    monkeypatch.setattr(archive, "MAX_COMPRESSED", len(other) + 1)
    monkeypatch.setattr(archive, "MAX_DECODED", len(other_raw) - 1)
    with pytest.raises(ValueError):
        scan(scan_archive(tmp_path, [("other", other)]), selected)


def test_scan_accepts_candidate_at_exact_size_limits(tmp_path, monkeypatch):
    from scripts import adsb_rehearse as archive

    raw = padded_trace(b"TAILXYZ", 30)
    data = gzip.compress(raw)
    monkeypatch.setattr(archive, "SCAN_CHUNK", 8)
    monkeypatch.setattr(archive, "MAX_COMPRESSED", len(data))
    monkeypatch.setattr(archive, "MAX_DECODED", len(raw))
    monkeypatch.setattr(archive, "MAX_CANDIDATE", len(raw))
    selected = [{"Flight_Number_Reporting_Airline": "9911", "Tail_Number": "TAILXYZ", "Div1TailNum": "OTHER"}]
    assert scan(scan_archive(tmp_path, [("one", data)]), selected) == ({"a00001": data}, 1, [])
    monkeypatch.setattr(archive, "MAX_INDEXED", len(data) - 1)
    with pytest.raises(ValueError, match="Oversized candidate"):
        scan(scan_archive(tmp_path, [("one", data)]), selected)
