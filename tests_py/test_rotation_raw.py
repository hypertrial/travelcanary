import gzip
import hashlib
import io
import json
import tarfile
import threading

import pytest

from scripts import rotation_raw


def test_extract_preserves_selected_originals_and_reports_bad_members(tmp_path, monkeypatch):
    blobs = {
        "traces/aa.json": gzip.compress(
            json.dumps(
                {"icao": "abcdef", "r": "N123", "trace": [[0, 0, 0, 0, 0, 0, 0, 0, {"flight": "ASA123"}]]}
            ).encode()
        ),
        "traces/bb.json": gzip.compress(json.dumps({"icao": "123abc", "r": "N999", "trace": []}).encode()),
        "traces/cc.json": gzip.compress(json.dumps({"icao": "987abc", "r": "N888", "trace": []}).encode()),
        "traces/bad.json": b"bad gzip",
    }
    part = tmp_path / "archive.tar"
    with tarfile.open(part, "w") as archive:
        for name, blob in blobs.items():
            info = tarfile.TarInfo(name)
            info.size = len(blob)
            archive.addfile(info, io.BytesIO(blob))
    monkeypatch.setattr(rotation_raw, "folders", lambda root, day: (root, root))
    monkeypatch.setattr(
        rotation_raw,
        "parts_for",
        lambda raw, day, full: (
            [part],
            {"html_url": "release", "assets": [{"name": "archive", "digest": "sha256:test"}]},
        ),
    )
    out = tmp_path / "out"
    out.mkdir()
    budget = [0]
    rotation_raw.extract_day(tmp_path, out, "0301", {"N999"}, budget, threading.Lock())
    assert (out / "0301" / "abcdef.json.gz").read_bytes() == blobs["traces/aa.json"]
    assert (out / "0301" / "123abc.json.gz").read_bytes() == blobs["traces/bb.json"]
    assert not (out / "0301" / "987abc.json.gz").exists()
    receipt = json.loads((out / "0301" / "receipt.json").read_text())
    assert receipt["trace_count"] == 4
    assert receipt["unreadable"] == ["traces/bad.json"]
    assert receipt["selected"][0]["sha256"] == hashlib.sha256(blobs["traces/aa.json"]).hexdigest()
    assert budget[0] == sum(p.stat().st_size for p in (out / "0301").iterdir())


def test_oversized_exclusion_only_for_default_scan(tmp_path, monkeypatch):
    blob = gzip.compress(b'{"icao":"abcdef","trace":[]}')
    part = tmp_path / "archive.tar"
    with tarfile.open(part, "w") as archive:
        info = tarfile.TarInfo("traces/a.json")
        info.size = len(blob)
        archive.addfile(info, io.BytesIO(blob))
    monkeypatch.setattr(rotation_raw, "TRACE_LIMIT", 8)
    monkeypatch.setattr(rotation_raw, "folders", lambda root, day: (root, root))
    monkeypatch.setattr(
        rotation_raw, "parts_for", lambda raw, day, full: ([part], {"html_url": "release", "assets": []})
    )
    out = tmp_path / "out"
    out.mkdir()
    for tails, options in [({"N999"}, {}), (set(), {"broad": True}), (set(), {"callsigns": {"ASA1"}})]:
        with pytest.raises(ValueError, match="expanded trace too large"):
            rotation_raw.extract_day(tmp_path, out, "0402", tails, [0], threading.Lock(), **options)
        assert not list(out.iterdir())
    rotation_raw.extract_day(tmp_path, out, "0402", set(), [0], threading.Lock())
    receipt = json.loads((out / "0402/receipt.json").read_bytes())
    assert receipt["trace_count"] == 1
    assert receipt["unreadable"] == receipt["selected"] == []


def test_limit_cleans_incomplete_day(tmp_path, monkeypatch):
    blob = gzip.compress(b'{"icao":"abcdef","r":"N999","trace":[]}')
    part = tmp_path / "archive.tar"
    with tarfile.open(part, "w") as archive:
        info = tarfile.TarInfo("traces/a.json")
        info.size = len(blob)
        archive.addfile(info, io.BytesIO(blob))
    monkeypatch.setattr(rotation_raw, "folders", lambda root, day: (root, root))
    monkeypatch.setattr(
        rotation_raw, "parts_for", lambda raw, day, full: ([part], {"html_url": "release", "assets": []})
    )
    monkeypatch.setattr(rotation_raw, "LIMIT", len(blob) - 1)
    out = tmp_path / "out"
    out.mkdir()
    budget = [0]
    with pytest.raises(ValueError, match="15 GB"):
        rotation_raw.extract_day(tmp_path, out, "0301", {"N999"}, budget, threading.Lock())
    assert list(out.iterdir()) == []
    assert budget[0] == 0


def test_legacy_broad_receipt_is_reused_and_tampering_is_rejected(tmp_path, monkeypatch):
    blob = gzip.compress(b'{"icao":"abcdef","r":"N888","trace":[[0,0,0,0,0,0,0,0,{"flight":"SWA123"}]]}')
    part = tmp_path / "archive.tar"
    with tarfile.open(part, "w") as archive:
        info = tarfile.TarInfo("traces/a.json")
        info.size = len(blob)
        archive.addfile(info, io.BytesIO(blob))
    monkeypatch.setattr(rotation_raw, "folders", lambda root, day: (root, root))
    monkeypatch.setattr(
        rotation_raw, "parts_for", lambda raw, day, full: ([part], {"html_url": "release", "assets": []})
    )
    out = tmp_path / "out"
    out.mkdir()
    rotation_raw.extract_day(tmp_path, out, "0301", {"N999"}, [0], threading.Lock(), broad=True)
    receipt_path = out / "0301" / "receipt.json"
    receipt = json.loads(receipt_path.read_text())
    del receipt["tails"]
    receipt_path.write_text(json.dumps(receipt))
    assert rotation_raw.completed(tmp_path, out, "0301", {"N999"}, broad=True)
    with pytest.raises(ValueError, match="does not match inputs"):
        rotation_raw.completed(tmp_path, out, "0301", {"N999"})
    (out / "0301" / "abcdef.json.gz").write_bytes(b"tampered")
    with pytest.raises(ValueError, match="Changed output"):
        rotation_raw.completed(tmp_path, out, "0301", {"N999"}, broad=True)


@pytest.mark.parametrize("token", [b"ASA", b"HAL", b"MHO", b"FDY", b"AAH", b"TSK", b"\\u"])
def test_oversize_cross_chunk_candidate(token):
    for split in range(1, len(token)):
        with pytest.raises(ValueError, match="possible candidate"):
            rotation_raw._exclude_oversized(io.BytesIO(token[split:]), b"x" + token[:split])


def test_oversize_integrity_and_limit(monkeypatch):
    monkeypatch.setattr(rotation_raw, "SCAN_LIMIT", 10)
    rotation_raw._exclude_oversized(io.BytesIO(b"x" * 9), b"x")
    with pytest.raises(ValueError, match="expansion limit"):
        rotation_raw._exclude_oversized(io.BytesIO(b"x" * 10), b"x")
    with gzip.GzipFile(fileobj=io.BytesIO(gzip.compress(b"abc")[:-2])) as stream:
        with pytest.raises(EOFError):
            rotation_raw._exclude_oversized(stream, b"x")
