import importlib.util
import json
import sqlite3
from pathlib import Path

import pytest

from aviation.archive import digest

spec = importlib.util.spec_from_file_location("reparse_flights", Path("scripts/reparse-flights.py"))
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)


def test_private_copy_keeps_attestation_and_checks_prior_fields(tmp_path, monkeypatch):
    source = tmp_path / "source"
    originals = source / "private/originals"
    originals.mkdir(parents=True)
    (source / "private/worker.lock").touch()
    sha = digest(b"zip bytes")
    (originals / sha).write_bytes(b"zip bytes")
    prior = {"WN": {"flagged": [{"sourceFields": {"ArrTime": "1234"}}], "scheduled": 1}}
    added = {
        "WN": {
            "flagged": [{"sourceFields": {"ArrTime": "1234", "DepTime": "0900"}}],
            "scheduled": 1,
            "eligibleLate": 1,
        }
    }
    with sqlite3.connect(source / "private/state.sqlite3") as db:
        db.executescript(
            "CREATE TABLE editions(id INTEGER PRIMARY KEY,month TEXT,sha TEXT,normalized TEXT,kind TEXT); CREATE TABLE timeline(event INTEGER PRIMARY KEY,edition INTEGER,origin TEXT,url TEXT,observed TEXT,reviewed_data TEXT); CREATE TABLE settings(key TEXT PRIMARY KEY,value TEXT);"
        )
        db.execute("INSERT INTO editions VALUES (1,?,?,?,'flights')", ("2026-06", sha, json.dumps(prior)))
        db.execute("INSERT INTO timeline VALUES (1,1,'download','https://example.test','2026-01-01',NULL)")
    monkeypatch.setattr(module.flights, "parse", lambda *args: added)
    destination = tmp_path / "candidate"
    module.prepare(source, destination)
    with sqlite3.connect(destination / "private/state.sqlite3") as db:
        assert json.loads(db.execute("SELECT normalized FROM editions").fetchone()[0]) == added
        assert db.execute("SELECT origin,url,observed FROM timeline").fetchone() == (
            "download",
            "https://example.test",
            "2026-01-01",
        )
    with sqlite3.connect(source / "private/state.sqlite3") as db:
        assert json.loads(db.execute("SELECT normalized FROM editions").fetchone()[0]) == prior
    with pytest.raises(ValueError, match="Destination"):
        module.prepare(source, destination)
    monkeypatch.setattr(module.flights, "parse", lambda *args: {"WN": {"scheduled": 2}})
    with pytest.raises(ValueError, match="Changed flight observations"):
        module.prepare(source, tmp_path / "mismatch")


def test_rejects_symlink_destination_inside_source_and_invalid_sha(tmp_path):
    source = tmp_path / "source"
    (source / "private/originals").mkdir(parents=True)
    (source / "private/worker.lock").touch()
    alias = tmp_path / "alias"
    alias.symlink_to(source, target_is_directory=True)
    with pytest.raises(ValueError, match="Destination"):
        module.prepare(source, alias / "candidate")
    with sqlite3.connect(source / "private/state.sqlite3") as db:
        db.executescript(
            "CREATE TABLE editions(id INTEGER PRIMARY KEY,month TEXT,sha TEXT,normalized TEXT,kind TEXT); CREATE TABLE timeline(event INTEGER PRIMARY KEY,edition INTEGER,origin TEXT,url TEXT,observed TEXT,reviewed_data TEXT); CREATE TABLE settings(key TEXT PRIMARY KEY,value TEXT);"
        )
        db.execute("INSERT INTO editions VALUES (1,'2026-06','../outside','{}','flights')")
    destination = tmp_path / "candidate"
    with pytest.raises(ValueError, match="digest"):
        module.prepare(source, destination)
    assert not destination.exists()


def test_atomic_promotion_refuses_existing_empty_directory(tmp_path):
    source = tmp_path / "staged"
    target = tmp_path / "existing"
    source.mkdir()
    target.mkdir()
    with pytest.raises(ValueError, match="appeared"):
        module.rename_exclusive(source, target)
    assert source.is_dir() and target.is_dir()
