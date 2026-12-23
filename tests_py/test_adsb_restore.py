import hashlib
import json
from pathlib import Path

import pytest

from scripts import adsb_restore as ad


def fake(tmp_path, *, pilot=False):
    data = tmp_path / "data"
    folder = Path("adsb/2026-06-pilot/02" if pilot else "adsb/2026-03-10/0602")
    tag = "v2026.06.02-planes-readsb-prod-0"
    assets = []
    rows = []
    meta = folder / "release.json"
    (data / folder).mkdir(parents=True)
    for i, contents in enumerate((b"one", b"two")):
        name = tag + ".tar.a" + chr(97 + i)
        local = name.replace(tag, "snapshot") if pilot else name
        url = f"https://github.com/adsblol/globe_history_2026/releases/download/{tag}/{name}"
        sha = hashlib.sha256(contents).hexdigest()
        assets.append(dict(name=name, size=3, browser_download_url=url, digest="sha256:" + sha))
        rows.append(
            dict(
                name=name,
                path=str(folder / local),
                metadata=str(meta),
                size=3,
                index=i,
                url=url,
                tag=tag,
                sha256=sha,
                release_id=1,
            )
        )
    (data / meta).write_text(json.dumps(dict(id=1, tag_name=tag, assets=assets)))
    for row in rows:
        row["metadata_sha256"] = ad.filehash(data / meta)
    cat = tmp_path / "catalog.json"
    cat.write_text(json.dumps(rows))
    return cat, rows, data


@pytest.mark.parametrize("pilot", [True, False])
def test_restore_preserves_names_and_validates_reuse(tmp_path, monkeypatch, pilot):
    cat, rows, d = fake(tmp_path, pilot=pilot)
    dest = tmp_path / "restored"
    ledger = tmp_path / "ledger"

    def download(r, f):
        f.write((b"one", b"two")[r["index"]])

    monkeypatch.setattr(ad, "stream", download)

    def restore():
        ad.run(cat, ad.filehash(cat), d, ledger, dest, [rows[0]["metadata"]], 1)

    restore()
    assert len(list(ledger.glob("*.json"))) == 2
    assert (dest / rows[1]["path"]).read_bytes() == b"two"
    restore()
    (dest / rows[1]["path"]).write_bytes(b"bad")
    with pytest.raises(ValueError, match="failed verification"):
        restore()
    assert (dest / rows[1]["path"]).read_bytes() == b"bad"


def test_reject_untrusted_manifest_and_incomplete_day(tmp_path):
    cat, rows, d = fake(tmp_path)
    with pytest.raises(ValueError, match="catalog digest"):
        ad.read_catalog(cat, "0" * 64)
    cat.write_text(json.dumps(rows[:1]))
    with pytest.raises(ValueError, match="incomplete"):
        ad.run(cat, ad.filehash(cat), d, tmp_path / "ledger", None, [], 1)
    for key, value in [
        ("path", "adsb/../victim"),
        ("url", "https://example.com/"),
        ("index", 3),
        ("name", "file.tar"),
    ]:
        cat.write_text(json.dumps([{**rows[0], key: value}, rows[1]]))
        with pytest.raises(ValueError):
            ad.read_catalog(cat, ad.filehash(cat))


def test_interrupted_or_corrupted_restore_never_promoted(tmp_path, monkeypatch):
    _, rows, _ = fake(tmp_path)
    r = rows[0]
    dest = tmp_path / "recover"
    monkeypatch.setattr(ad, "stream", lambda r, f: f.write(b"BAD"))
    with pytest.raises(ValueError, match="checksum"):
        ad.restore(dest, r)
    assert not (dest / r["path"]).exists()
    (dest / r["path"]).symlink_to(tmp_path / "victim")
    with pytest.raises(ValueError, match="unsafe"):
        ad.restore(dest, r)
    assert not (tmp_path / "victim").exists()


def test_scratch_is_not_an_alias(tmp_path):
    _, rows, data = fake(tmp_path)
    scratch = tmp_path / "scratch"
    scratch.mkdir()
    (scratch / "adsb").symlink_to(data / "adsb", target_is_directory=True)
    name = rows[0]["path"]
    (data / name).write_bytes(b"one")
    with pytest.raises(ValueError, match="independent"):
        ad.independent(data, scratch, scratch / name)
    (scratch / "adsb").unlink()
    (scratch / name).parent.mkdir(parents=True)
    (scratch / name).hardlink_to(data / name)
    with pytest.raises(ValueError, match="independent"):
        ad.independent(data, scratch, scratch / name)


def test_atomic_metadata_recovery(tmp_path, monkeypatch):
    dest = tmp_path / "release.json"
    with monkeypatch.context() as m:

        def interrupt(*args):
            raise OSError("interrupted")

        m.setattr(ad.os, "fsync", interrupt)
        with pytest.raises(OSError):
            ad.install_metadata(dest, b"meta")
    assert not dest.exists()
    ad.install_metadata(dest, b"meta")
    assert dest.read_bytes() == b"meta"
