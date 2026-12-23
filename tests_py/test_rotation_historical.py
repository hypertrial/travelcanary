import hashlib
import json

import pytest

from scripts.rotation_historical import parts


def test_original_archive_without_publisher_digest_is_locally_hashed(tmp_path):
    tag = "v2024.03.09-planes-readsb-prod-0"
    (tmp_path / (tag + ".tar")).write_bytes(b"archive")
    (tmp_path / "2024.03.09-prod.json").write_text(
        json.dumps({"tag_name": tag, "assets": [{"name": tag + ".tar", "size": 7, "digest": None}]})
    )
    paths, receipt = parts(tmp_path, "2024-03-09")
    assert paths[0].name == tag + ".tar"
    assert receipt["parts"][0]["sha256"] == hashlib.sha256(b"archive").hexdigest()
    assert receipt["parts"][0]["upstream_digest"] is None


def test_split_archive_requires_and_verifies_publisher_digest(tmp_path):
    tag = "v2025.09.02-planes-readsb-prod-0"
    data = b"a"
    (tmp_path / (tag + ".tar.aa")).write_bytes(data)
    meta = {
        "tag_name": tag,
        "assets": [
            {"name": tag + ".tar.aa", "size": 1, "digest": "sha256:" + hashlib.sha256(data).hexdigest()}
        ],
    }
    path = tmp_path / "2025.09.02-prod.json"
    path.write_text(json.dumps(meta))
    assert len(parts(tmp_path, "2025-09-02")[0]) == 1
    meta["assets"][0]["digest"] = None
    path.write_text(json.dumps(meta))
    with pytest.raises(ValueError, match="digest mismatch"):
        parts(tmp_path, "2025-09-02")
