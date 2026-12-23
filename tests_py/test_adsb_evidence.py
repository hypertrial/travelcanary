import json

import pytest

from scripts import adsb_evidence as evidence


@pytest.fixture
def stores(tmp_path):
    data = tmp_path / "data"
    proofs = tmp_path / "proofs"
    for path in (data / "adsb", data / "rotation-raw", data / "rotations-v1", proofs):
        path.mkdir(parents=True)
    (data / "rotation-raw" / "trace.json.gz").write_bytes(b"trace")
    (data / "rotation-raw" / "release.json").write_text("{}")
    (data / "rotation-raw" / "v2026.01.01-planes-readsb-prod-0.tar.aa").write_bytes(b"bulk")
    (data / "rotation-raw" / "incomplete.partial").write_bytes(b"partial")
    (data / "adsb" / "tmp").mkdir()
    (data / "adsb" / "tmp" / "transient").write_text("ignored")
    (data / "adsb" / "alias").symlink_to(data / "rotation-raw", target_is_directory=True)
    (data / "adsb" / "kit.tar.gz").write_bytes(b"evidence")
    (proofs / "model.lean").write_text("example : True := trivial")
    return data, proofs


def test_scope_and_symlink_receipt(stores, tmp_path):
    data, proofs = stores
    result = evidence.inventory(data, proofs)
    assert set(result["entries"]) == {
        "data/adsb/alias",
        "data/adsb/kit.tar.gz",
        "data/rotation-raw/release.json",
        "data/rotation-raw/trace.json.gz",
        "proofs/model.lean",
    }
    assert result["entries"]["data/adsb/alias"] == {"link": str(data / "rotation-raw")}
    target = tmp_path / "manifest.json"
    evidence.write_manifest(target, result)
    assert json.loads(target.read_text()) == result
    assert target.stat().st_mode & 0o777 == 0o600


def test_inventory_detects_changed_missing_and_new(stores):
    data, proofs = stores
    before = evidence.inventory(data, proofs)["entries"]
    (data / "rotation-raw" / "trace.json.gz").write_bytes(b"different")
    (data / "rotation-raw" / "release.json").unlink()
    (proofs / "new.lean").write_text("new")
    after = evidence.inventory(data, proofs)["entries"]
    assert before["data/rotation-raw/trace.json.gz"] != after["data/rotation-raw/trace.json.gz"]
    assert "data/rotation-raw/release.json" not in after
    assert "proofs/new.lean" not in before


def test_rejects_external_and_dangling_links(stores, tmp_path):
    data, proofs = stores
    link = data / "adsb" / "alias"
    link.unlink()
    link.symlink_to(tmp_path)
    with pytest.raises(ValueError, match="outside inventory"):
        evidence.inventory(data, proofs)
    link.unlink()
    link.symlink_to(tmp_path / "missing")
    with pytest.raises(FileNotFoundError):
        evidence.inventory(data, proofs)


def test_cli_verification_fails_closed(stores, tmp_path, monkeypatch):
    data, proofs = stores
    manifest = tmp_path / "snapshot.json"
    args = [
        "adsb_evidence",
        "create",
        "--data",
        str(data),
        "--proofs",
        str(proofs),
        "--manifest",
        str(manifest),
    ]
    monkeypatch.setattr("sys.argv", args)
    evidence.main()
    args[1] = "verify"
    evidence.main()
    (data / "rotation-raw" / "trace.json.gz").unlink()
    with pytest.raises(ValueError, match="missing: data/rotation-raw/trace.json.gz"):
        evidence.main()


def test_rejects_link_to_excluded_target(stores):
    data, proofs = stores
    link = data / "adsb" / "alias"
    link.unlink()
    link.symlink_to(data / "adsb" / "tmp", target_is_directory=True)
    with pytest.raises(ValueError, match="excluded from inventory"):
        evidence.inventory(data, proofs)


def test_additional_evidence_stores_are_included(stores):
    data, proofs = stores
    for name in ("tracking-release-20261222", "audit36", "audit36-reproduction", "output"):
        (data / name).mkdir()
        (data / name / "receipt.json").write_text(name)
    entries = evidence.inventory(data, proofs)["entries"]
    for name in ("tracking-release-20261222", "audit36", "audit36-reproduction", "output"):
        assert f"data/{name}/receipt.json" in entries


def test_manifest_never_overwrites_existing(tmp_path):
    path = tmp_path / "snapshot.json"
    path.write_text("original")
    with pytest.raises(FileExistsError):
        evidence.write_manifest(path, {})
    assert path.read_text() == "original"


def test_replay_logs_included_ci_and_launch_excluded(stores):
    data, proofs = stores
    for name in ("rotation-replay.log", "rotation-ci.log", "rotation-launch-current.log"):
        (data / name).write_text(name)
    entries = evidence.inventory(data, proofs)["entries"]
    assert "data/rotation-replay.log" in entries
    assert "data/rotation-ci.log" not in entries
    assert "data/rotation-launch-current.log" not in entries
