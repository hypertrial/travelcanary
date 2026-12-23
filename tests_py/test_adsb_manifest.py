import hashlib
import json

import pytest

from scripts.adsb_manifest import catalog, verify_local


def fixture(root):
    for store in ("adsb", "rotation-extra", "rotation-history-extra", "rotation-historical"):
        (root / store).mkdir()
    tag = "v2026.06.01-planes-readsb-prod-0"
    folder = root / "adsb/2026-06-pilot/01"
    folder.mkdir(parents=True)
    payload = b"test archive"
    name = tag + ".tar.aa"
    meta = {
        "tag_name": tag,
        "id": 123,
        "html_url": f"https://github.com/adsblol/globe_history_2026/releases/tag/{tag}",
        "assets": [
            {
                "name": name,
                "size": len(payload),
                "digest": "sha256:" + hashlib.sha256(payload).hexdigest(),
                "browser_download_url": f"https://github.com/adsblol/globe_history_2026/releases/download/{tag}/{name}",
            }
        ],
    }
    (folder / "release.json").write_text(json.dumps(meta))
    (folder / "snapshot.tar.aa").write_bytes(payload)
    (root / "rotation-historical/details.json").write_text('{"sources": {}}')
    return folder, meta


def test_catalog_and_verify(tmp_path):
    folder, _ = fixture(tmp_path)
    rows = catalog(tmp_path)
    assert len(rows) == 1
    assert rows[0]["path"] == "adsb/2026-06-pilot/01/snapshot.tar.aa"
    assert rows[0]["index"] == 0
    verify_local(tmp_path, rows)
    (folder / "snapshot.tar.aa").write_bytes(b"X" * rows[0]["size"])
    with pytest.raises(ValueError, match="mismatch"):
        verify_local(tmp_path, rows)


def test_rejects_bad_source_and_parts(tmp_path):
    folder, meta = fixture(tmp_path)
    meta["assets"][0]["browser_download_url"] = "https://example.com/archive"
    (folder / "release.json").write_text(json.dumps(meta))
    with pytest.raises(ValueError, match="source"):
        catalog(tmp_path)
    meta["assets"][0]["name"] = meta["tag_name"] + ".tar.ab"
    (folder / "release.json").write_text(json.dumps(meta))
    with pytest.raises(ValueError, match="sequence"):
        catalog(tmp_path)


def test_rejects_symlink_and_path_traversal(tmp_path):
    folder, _ = fixture(tmp_path)
    rows = catalog(tmp_path)
    (folder / "snapshot.tar.aa").unlink()
    (folder / "snapshot.tar.aa").symlink_to(folder / "release.json")
    with pytest.raises(ValueError, match="symlink"):
        catalog(tmp_path)
    rows[0]["path"] = "../outside"
    with pytest.raises(ValueError, match="path"):
        verify_local(tmp_path, rows)


def test_missing_entire_release(tmp_path):
    _, meta = fixture(tmp_path)
    missing = tmp_path / "adsb" / "omitted"
    missing.mkdir()
    (missing / "release.json").write_text(json.dumps(meta))
    with pytest.raises(ValueError, match="no archive parts"):
        catalog(tmp_path)
