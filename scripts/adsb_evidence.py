#!/usr/bin/env python3
"""Inventory retained ADS-B evidence outside Git, without following symlinks.

The snapshot covers adsb, rotation-* directories, rotations-v1, tracking-release-*, audit36*, output, and top-level
Lean sources. It excludes raw ADS-B release and pilot snapshot tar archives, temporary files,
tmp/__pycache__ directories, top-level CI/launch logs, and the recovery store.
Symlink receipts record their exact targets; targets must resolve within a
covered data directory so that their contents are independently inventoried.
"""

import argparse
import hashlib
import json
import os
import re
import stat
import tempfile
from pathlib import Path

TAR = re.compile(r"^(?:v[0-9]{4}\.[0-9]{2}\.[0-9]{2}-planes-readsb-.+|snapshot)\.tar(?:\.[a-z]{2})?$")
TEMP_SUFFIXES = (".part", ".partial", ".tmp", ".lock", "-wal", "-shm")
EXCLUDED_DIRS = {"tmp", "__pycache__"}
SCOPE = {
    "data": "adsb, rotation-* directories and logs, rotations-v1, tracking-release-*, audit36*, output",
    "proofs": "top-level *.lean",
    "excluded": "ADS-B release/pilot snapshot tar files and parts, tmp and __pycache__ directories, "
    "temporary suffixes .part/.partial/.tmp/.lock/-wal/-shm, top-level CI/launch logs and recovery store",
    "symlinks": "record link text, do not follow; target must be in a covered data directory",
}


def digest(path):
    before = path.stat(follow_symlinks=False)
    if not stat.S_ISREG(before.st_mode):
        raise ValueError(f"not a regular file: {path}")
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    after = path.stat(follow_symlinks=False)
    if (before.st_dev, before.st_ino, before.st_size, before.st_mtime_ns, before.st_ctime_ns) != (
        after.st_dev,
        after.st_ino,
        after.st_size,
        after.st_mtime_ns,
        after.st_ctime_ns,
    ):
        raise ValueError(f"file changed while hashing: {path}")
    return {"size": before.st_size, "sha256": h.hexdigest()}


def inventory(data, proofs):
    data, proofs = data.resolve(), proofs.resolve()
    roots = [
        data / "adsb",
        *sorted(
            p
            for pattern in ("rotation-*", "tracking-release-*", "audit36*")
            for p in data.glob(pattern)
            if p.is_dir()
        ),
        data / "rotations-v1",
    ]
    if (data / "output").exists():
        roots.append(data / "output")
    if any(not p.is_dir() or p.is_symlink() for p in roots):
        raise ValueError("required data root is missing or is a symlink")
    root_names = {p.name for p in roots}
    entries = {}
    for root in roots:
        for directory, dirs, files in os.walk(
            root, followlinks=False, onerror=lambda e: (_ for _ in ()).throw(e)
        ):
            base = Path(directory)
            dirs.sort()
            files.sort()
            for name in list(dirs) + files:
                path = base / name
                rel = path.relative_to(data).as_posix()
                if path.is_symlink():
                    if name in dirs:
                        dirs.remove(name)
                    target = path.resolve(strict=True)
                    if not target.is_relative_to(data) or target.relative_to(data).parts[0] not in root_names:
                        raise ValueError(f"link target outside inventory: {path}")
                    target_parts = target.relative_to(data).parts
                    if any(part in EXCLUDED_DIRS for part in target_parts) or (
                        target.is_file() and (TAR.search(target.name) or target.name.endswith(TEMP_SUFFIXES))
                    ):
                        raise ValueError(f"link target excluded from inventory: {path}")
                    entries[f"data/{rel}"] = {"link": os.readlink(path)}
                elif name in dirs:
                    if name in EXCLUDED_DIRS:
                        dirs.remove(name)
                elif not TAR.search(name) and not name.endswith(TEMP_SUFFIXES):
                    entries[f"data/{rel}"] = digest(path)
    for path in sorted(data.glob("rotation-*.log")):
        if path.name.startswith(("rotation-ci", "rotation-launch")):
            continue
        if path.is_symlink():
            raise ValueError(f"top-level log symlink not supported: {path}")
        entries[f"data/{path.name}"] = digest(path)
    if not proofs.is_dir():
        raise ValueError("proofs directory missing")
    for path in sorted(proofs.glob("*.lean")):
        if path.is_symlink():
            raise ValueError(f"proof symlink not supported: {path}")
        entries[f"proofs/{path.name}"] = digest(path)
    return {"version": 1, "scope": SCOPE, "entries": dict(sorted(entries.items()))}


def write_manifest(path, manifest):
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    fd, name = tempfile.mkstemp(prefix=".evidence-", dir=path.parent)
    try:
        with os.fdopen(fd, "w") as f:
            json.dump(manifest, f, indent=2, sort_keys=True)
            f.write("\n")
        os.link(name, path)
    finally:
        if os.path.exists(name):
            os.unlink(name)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("create", "verify"))
    parser.add_argument(
        "--data", type=Path, default=Path(__file__).resolve().parents[2] / "travelcanary-data"
    )
    parser.add_argument("--proofs", type=Path, default=Path(__file__).resolve().parents[1] / "proofs")
    parser.add_argument("--manifest", type=Path)
    args = parser.parse_args()
    manifest_path = args.manifest or args.data / "adsb-recovery" / "evidence.json"
    current = inventory(args.data, args.proofs)
    if args.action == "create":
        if manifest_path.exists():
            parser.error(f"manifest exists: {manifest_path}; preserve it and choose a new path")
        write_manifest(manifest_path, current)
        print(f"Recorded {len(current['entries'])} evidence entries in {manifest_path}")
        return
    saved = json.loads(manifest_path.read_text())
    if saved.get("version") != current["version"] or saved.get("scope") != current["scope"]:
        raise ValueError("manifest version or scope differs")
    old, new = saved["entries"], current["entries"]
    differences = [
        f"{kind}: {key}"
        for kind, keys in (
            ("missing", old.keys() - new.keys()),
            ("new", new.keys() - old.keys()),
            ("changed", {k for k in old.keys() & new.keys() if old[k] != new[k]}),
        )
        for key in sorted(keys)
    ]
    if differences:
        raise ValueError("evidence differs:\n" + "\n".join(differences))
    print(f"Verified {len(new)} evidence entries")


if __name__ == "__main__":
    main()
