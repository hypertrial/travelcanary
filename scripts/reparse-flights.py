#!/usr/bin/env python3
"""Prepare a separate private state copy with enriched flight observations."""

import argparse
import ctypes
import errno
import fcntl
import json
import os
import re
import shutil
import sqlite3
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from aviation import flights  # noqa: E402
from aviation.archive import canonical, digest, filehash, parser_key  # noqa: E402


def projected(new, old):
    """Compare all original fields recursively while allowing added fields only."""
    if isinstance(old, dict):
        return isinstance(new, dict) and all(
            key in new and projected(new[key], value) for key, value in old.items()
        )
    if isinstance(old, list):
        return (
            isinstance(new, list)
            and len(old) == len(new)
            and all(projected(a, b) for a, b in zip(new, old, strict=True))
        )
    return new == old


def _prepare(source, destination):
    source, destination = Path(source).resolve(strict=True), Path(destination).absolute()
    if (
        destination.exists()
        or destination.is_symlink()
        or source == destination
        or source in destination.parents
    ):
        raise ValueError("Destination must be a new directory outside the source")
    dbpath = source / "private/state.sqlite3"
    if dbpath.is_symlink() or not dbpath.is_file():
        raise ValueError("Source database unavailable")
    destination.mkdir(mode=0o700)
    private = destination / "private"
    private.mkdir(mode=0o700)
    originals = private / "originals"
    originals.mkdir(mode=0o700)
    with (
        sqlite3.connect(f"file:{dbpath}?mode=ro", uri=True) as old,
        sqlite3.connect(private / "state.sqlite3") as new,
    ):
        old.backup(new)
        rows = new.execute("SELECT id,month,sha,normalized FROM editions ORDER BY id").fetchall()
        for (sha,) in new.execute("SELECT DISTINCT sha FROM editions"):
            if not isinstance(sha, str) or not re.fullmatch(r"[0-9a-f]{64}", sha):
                raise ValueError("Invalid source digest")
            path = source / "private/originals" / sha
            if path.is_symlink() or not path.is_file() or filehash(path) != sha:
                raise ValueError("Source original missing or hash mismatch")
            shutil.copyfile(path, originals / sha)
            os.chmod(originals / sha, 0o600)
            if filehash(originals / sha) != sha:
                raise ValueError("Copied original hash mismatch")
        for ident, month, sha, prior in rows:
            kind = new.execute("SELECT kind FROM editions WHERE id=?", (ident,)).fetchone()[0]
            if kind != "flights":
                continue
            parsed = flights.parse(originals / sha, month)
            if not projected(parsed, json.loads(prior)):
                raise ValueError(f"Changed flight observations for {month} {sha}")
            histories = new.execute(
                "SELECT event,reviewed_data FROM timeline WHERE edition=? AND reviewed_data IS NOT NULL",
                (ident,),
            ).fetchall()
            for event, observed in histories:
                if not projected(parsed, json.loads(observed)):
                    raise ValueError(f"Changed reviewed flight observations for {month} {sha}")
                new.execute(
                    "UPDATE timeline SET reviewed_data=? WHERE event=?", (canonical(parsed).decode(), event)
                )
            new.execute("UPDATE editions SET normalized=? WHERE id=?", (canonical(parsed).decode(), ident))
            new.execute(
                "INSERT OR REPLACE INTO settings VALUES (?,?)",
                (parser_key("flights", sha), digest(canonical(parsed))),
            )
            print("Verified", month, sha, flush=True)
        new.commit()
    print("Prepared a separate research copy. No source attestation was added.")


def rename_exclusive(source, destination):
    libc = ctypes.CDLL(None, use_errno=True)
    src, dst = os.fsencode(source), os.fsencode(destination)
    if sys.platform == "darwin":
        result = libc.renamex_np(src, dst, 4)  # RENAME_EXCL
    elif sys.platform.startswith("linux"):
        result = libc.renameat2(-100, src, -100, dst, 1)  # RENAME_NOREPLACE
    else:
        raise OSError("Atomic exclusive directory rename unavailable")
    if result:
        error = ctypes.get_errno()
        if error == errno.EEXIST:
            raise ValueError("Destination appeared during reparse")
        raise OSError(error, os.strerror(error))


def prepare(source, destination):
    source = Path(source).resolve(strict=True)
    requested = Path(destination).absolute()
    parent = requested.parent.resolve(strict=True)
    destination = parent / requested.name
    if (
        destination.exists()
        or destination.is_symlink()
        or source == destination
        or source in destination.parents
    ):
        raise ValueError("Destination must be a new directory outside the source")
    lock = source / "private/worker.lock"
    if lock.is_symlink() or not lock.is_file():
        raise ValueError("Source worker lock unavailable")
    with lock.open("rb") as handle:
        fcntl.flock(handle, fcntl.LOCK_SH | fcntl.LOCK_NB)
        staging = Path(tempfile.mkdtemp(prefix=".reparse-incomplete-", dir=parent))
        _prepare(source, staging / "state")
        if destination.exists() or destination.is_symlink():
            raise ValueError("Destination appeared during reparse")
        rename_exclusive(staging / "state", destination)
        staging.rmdir()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source")
    parser.add_argument("destination")
    args = parser.parse_args()
    prepare(args.source, args.destination)


if __name__ == "__main__":
    main()
