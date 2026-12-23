"""Catalog private ADS-B archives using their original release metadata."""

import hashlib
import json
import re
from pathlib import Path

TAG = re.compile(r"v(20\d\d)\.(\d\d)\.(\d\d)-planes-readsb-(prod|staging)-\d+")
HEX = re.compile(r"[0-9a-f]{64}")
STORES = ("adsb", "rotation-extra", "rotation-history-extra")


def _hash(path):
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def _regular(root, path):
    relative = path.relative_to(root)
    for component in (root, *(root / Path(*relative.parts[:i]) for i in range(1, len(relative.parts) + 1))):
        if component.is_symlink():
            raise ValueError(f"symlink in path: {component}")
    if not path.is_file():
        raise ValueError(f"not a regular file: {path}")


def catalog(root: Path):
    """Return catalog entries after validating source metadata and local sizes.

    This is not a content verification; call verify_local separately for that.
    """
    root = Path(root).absolute()
    history_path = root / "rotation-historical/details.json"
    _regular(root, history_path)
    history = json.loads(history_path.read_bytes())["sources"]
    files = []
    for store in STORES:
        directory = root / store
        if directory.is_symlink() or not directory.is_dir():
            raise ValueError(f"invalid store: {directory}")
        files.extend(p for p in directory.rglob("*.tar*") if not p.name.endswith(".partial"))
    groups = {}
    for path in files:
        _regular(root, path)
        if path.parent.name == "rotation-history-extra":
            match = TAG.match(path.name)
            if not match:
                raise ValueError(f"invalid historical filename: {path}")
            year, month, day, edition = match.groups()
            metadata = path.parent / f"{year}.{month}.{day}-{edition}.json"
        else:
            metadata = path.parent / "release.json"
        groups.setdefault(metadata, []).append(path)
    expected = {p for store in STORES[:2] for p in (root / store).rglob("release.json")}
    expected.update(
        root / "rotation-history-extra" / (day.replace("-", ".") + "-prod.json") for day in history
    )
    if expected - groups.keys():
        raise ValueError(f"release has no archive parts: {sorted(expected - groups.keys())}")
    result = []
    for metadata, paths in sorted(groups.items()):
        _regular(root, metadata)
        raw = metadata.read_bytes()
        meta = json.loads(raw)
        tag = meta["tag_name"]
        match = TAG.fullmatch(tag)
        if not match or type(meta["id"]) is not int or meta["id"] <= 0:
            raise ValueError(f"invalid release: {metadata}")
        year, month, day, _ = match.groups()
        prefix = f"https://github.com/adsblol/globe_history_{year}/releases"
        if meta["html_url"] != f"{prefix}/tag/{tag}":
            raise ValueError(f"invalid release URL: {metadata}")
        assets = sorted(meta["assets"], key=lambda asset: asset["name"])
        names = [a["name"] for a in assets]
        if not names or (
            names != [tag + ".tar"] and names != [tag + ".tar.a" + chr(97 + i) for i in range(len(names))]
        ):
            raise ValueError(f"invalid part sequence: {metadata}")
        aliases = paths[0].name.startswith("snapshot.tar.")
        if aliases and metadata.parent.relative_to(root).as_posix() not in {
            "adsb/2026-12-21",
            "adsb/2026-06-pilot/01",
            "adsb/2026-06-pilot/02",
        }:
            raise ValueError(f"unexpected snapshot alias: {metadata}")
        local_names = [("snapshot" + name[len(tag) :] if aliases else name) for name in names]
        if sorted(p.name for p in paths) != sorted(local_names):
            raise ValueError(f"missing or unexpected archive parts: {metadata}")
        metadata_hash = hashlib.sha256(raw).hexdigest()
        for index, (asset, local_name) in enumerate(zip(assets, local_names, strict=True)):
            path = metadata.parent / local_name
            _regular(root, path)
            name = asset["name"]
            url = f"{prefix}/download/{tag}/{name}"
            size = asset["size"]
            if (
                asset["browser_download_url"] != url
                or type(size) is not int
                or size <= 0
                or path.stat().st_size != size
            ):
                raise ValueError(f"invalid source or size: {path}")
            digest = asset.get("digest")
            if digest is None:
                if (
                    metadata.parent.relative_to(root).as_posix() != "rotation-history-extra"
                    or (year, month, day) not in {("2024", "03", "09"), ("2024", "03", "10")}
                    or name != tag + ".tar"
                ):
                    raise ValueError(f"unexpected missing upstream digest: {path}")
                source = history[f"{year}-{month}-{day}"]
                parts = [part for part in source["parts"] if part["name"] == name and part["bytes"] == size]
                if (
                    source["metadata_sha256"] != metadata_hash
                    or len(parts) != 1
                    or parts[0]["upstream_digest"] is not None
                ):
                    raise ValueError(f"missing historical receipt: {path}")
                sha256 = parts[0]["sha256"]
            else:
                sha256 = digest.removeprefix("sha256:")
                if digest != "sha256:" + sha256:
                    raise ValueError(f"invalid digest: {path}")
            if not isinstance(sha256, str) or not HEX.fullmatch(sha256):
                raise ValueError(f"invalid digest: {path}")
            result.append(
                dict(
                    path=path.relative_to(root).as_posix(),
                    tag=tag,
                    name=name,
                    url=url,
                    size=size,
                    sha256=sha256,
                    metadata=metadata.relative_to(root).as_posix(),
                    metadata_sha256=metadata_hash,
                    index=index,
                    release_id=meta["id"],
                )
            )
    if (
        not result
        or len({row["path"] for row in result}) != len(result)
        or len({row["url"] for row in result}) != len(result)
    ):
        raise ValueError("empty or duplicate catalog")
    return sorted(result, key=lambda row: row["path"])


def verify_local(root: Path, rows):
    """Hash every listed local asset, raising on any discrepancy."""
    root = Path(root).absolute()
    for row in rows:
        relative = Path(row["path"])
        if relative.is_absolute() or ".." in relative.parts:
            raise ValueError("invalid catalog path")
        path = root / relative
        _regular(root, path)
        if path.stat().st_size != row["size"] or _hash(path) != row["sha256"]:
            raise ValueError(f"local asset mismatch: {path}")
