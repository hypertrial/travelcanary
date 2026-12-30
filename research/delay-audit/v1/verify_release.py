#!/usr/bin/env python3
"""Verify a candidate offline or the immutable public paper release."""

import argparse
import hashlib
import json
import re
import stat
import subprocess
import sys
import tempfile
import urllib.request
import zipfile
from pathlib import Path, PurePosixPath

HERE = Path(__file__).resolve().parent
REPO = "hypertrial/travelcanary"
TAG = "paper-tc-2026-001-v1"
ASSETS = {"evidence.zip", "SHA256SUMS"}
METHODS = ("verify.py", "proration.py", "check_certificates.py", "compare_recount.py")
HEX = re.compile(r"[0-9a-f]{64}\Z")
COMMIT = re.compile(r"[0-9a-f]{40}\Z")
LIMIT = 128_000_000


def require(ok, message):
    if not ok:
        raise ValueError(message)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def inventory():
    result = {}
    for line in (HERE / "evidence.sha256").read_text(encoding="ascii").splitlines():
        match = re.fullmatch(r"([0-9a-f]{64})  (TravelCanary-v1/[A-Za-z0-9_./-]+)", line)
        require(match is not None, "invalid pinned inventory")
        h, name = match.groups()
        require(
            name not in result and all(x not in ("", ".", "..") for x in name.split("/")),
            "invalid inventory path",
        )
        result[name] = h
    require(bool(result), "empty inventory")
    return result


def check_sums(data, trusted):
    require(bool(HEX.fullmatch(trusted)), "invalid independent digest")
    require(digest(data) == trusted, "SHA256SUMS digest mismatch")
    match = re.fullmatch(rb"([0-9a-f]{64})  evidence\.zip\n", data)
    require(match is not None, "incorrect SHA256SUMS inventory")
    return match.group(1).decode("ascii")


def replay(archive):
    expected = inventory()
    with tempfile.TemporaryDirectory(prefix="tc-paper-") as tmp:
        root = Path(tmp)
        seen = set()
        total = 0
        with zipfile.ZipFile(archive) as source:
            for entry in source.infolist():
                name = entry.filename
                parts = name.rstrip("/").split("/")
                require(
                    name == entry.orig_filename
                    and name
                    and not name.startswith("/")
                    and "\\" not in name
                    and all(p not in ("", ".", "..") for p in parts),
                    "unsafe archive path",
                )
                path = PurePosixPath(name)
                require(str(path) not in seen, "duplicate archive path")
                seen.add(str(path))
                mode = entry.external_attr >> 16
                require(
                    not entry.is_dir()
                    and not (entry.external_attr & 0x10)
                    and stat.S_IFMT(mode) in (0, stat.S_IFREG)
                    and not entry.flag_bits & 1,
                    "unsafe archive member",
                )
                require(name in expected, "unexpected archive file: " + name)
                total += entry.file_size
                require(total <= LIMIT, "archive too large")
                target = root.joinpath(*path.parts)
                target.parent.mkdir(parents=True, exist_ok=True)
                with source.open(entry) as src, target.open("xb") as dst:
                    h = hashlib.sha256()
                    while chunk := src.read(1024 * 1024):
                        h.update(chunk)
                        dst.write(chunk)
                require(h.hexdigest() == expected[name], "inventory digest mismatch: " + name)
        require(seen == set(expected), "missing inventory files")
        evidence = root / "TravelCanary-v1"
        for name in METHODS:
            require(
                (evidence / name).read_bytes() == (HERE / "methods" / name).read_bytes(),
                "method mismatch: " + name,
            )
        for name in ("verify.py", "proration.py"):
            subprocess.run([sys.executable, "-I", "-B", name], cwd=evidence, check=True, timeout=1800)


def offline(directory, trusted):
    require(directory.is_dir() and not directory.is_symlink(), "candidate directory missing")
    entries = list(directory.iterdir())
    require(
        {p.name for p in entries} == ASSETS and all(p.is_file() and not p.is_symlink() for p in entries),
        "incorrect candidate inventory",
    )
    expected = check_sums((directory / "SHA256SUMS").read_bytes(), trusted)
    archive = directory / "evidence.zip"
    require(0 < archive.stat().st_size <= LIMIT, "invalid evidence size")
    require(digest(archive.read_bytes()) == expected, "evidence digest mismatch")
    replay(archive)


def fetch(url, limit):
    require(
        url.startswith("https://api.github.com/") or url.startswith("https://github.com/"), "unexpected URL"
    )
    req = urllib.request.Request(
        url, headers={"Accept": "application/vnd.github+json", "User-Agent": "travelcanary-paper-verifier"}
    )
    with urllib.request.urlopen(req, timeout=60) as response:
        data = response.read(limit + 1)
    require(len(data) <= limit, "download exceeds limit")
    return data


def api(path):
    def unique(pairs):
        result = {}
        for k, v in pairs:
            require(k not in result, "duplicate JSON key")
            result[k] = v
        return result

    return json.loads(
        fetch("https://api.github.com/repos/" + REPO + path, 4_000_000), object_pairs_hook=unique
    )


def release_commit():
    obj = api("/git/ref/tags/" + TAG)["object"]
    for _ in range(5):
        require(bool(COMMIT.fullmatch(obj["sha"])), "invalid tag object")
        if obj["type"] == "commit":
            return obj["sha"]
        require(obj["type"] == "tag", "invalid tag target")
        obj = api("/git/tags/" + obj["sha"])["object"]
    raise ValueError("tag chain too deep")


def remote(commit, trusted):
    require(bool(COMMIT.fullmatch(commit)), "invalid approved commit")
    release = api("/releases/tags/" + TAG)
    require(
        release.get("tag_name") == TAG
        and release.get("draft") is False
        and release.get("prerelease") is False
        and release.get("immutable") is True,
        "release is not published and immutable",
    )
    require(release_commit() == commit, "tag does not resolve to approved commit")
    assets = release["assets"]
    require(type(assets) is list and len(assets) == len(ASSETS), "incorrect release inventory")
    by_name = {a["name"]: a for a in assets}
    require(set(by_name) == ASSETS and len(by_name) == len(assets), "incorrect or duplicate assets")
    with tempfile.TemporaryDirectory(prefix="tc-download-") as temp:
        directory = Path(temp)
        for name, asset in by_name.items():
            limit = 10000 if name == "SHA256SUMS" else LIMIT
            require(
                asset.get("state") == "uploaded"
                and type(asset.get("size")) is int
                and 0 < asset["size"] <= limit,
                "invalid asset state or size",
            )
            data = fetch(asset["browser_download_url"], limit)
            require(len(data) == asset["size"], "asset size mismatch")
            (directory / name).write_bytes(data)
        offline(directory, trusted)
    again = api("/releases/tags/" + TAG)

    def identity(items):
        return sorted((a["id"], a["name"], a["size"], a["state"], a.get("digest")) for a in items)

    require(
        release_commit() == commit
        and again.get("immutable") is True
        and again.get("id") == release.get("id")
        and identity(again["assets"]) == identity(assets),
        "release changed during verification",
    )
    print("Immutable release, exact inventory, approved digests, commit and portable replay verified.")
    print(
        "Run gh release verify separately. Replay checks derived evidence, not source acquisition or observation truth."
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="mode", required=True)
    local = sub.add_parser("offline")
    local.add_argument("--directory", type=Path, required=True)
    local.add_argument("--sha256sums-sha256", required=True)
    online = sub.add_parser("remote")
    online.add_argument("--commit", required=True)
    online.add_argument("--sha256sums-sha256", required=True)
    args = parser.parse_args()
    if args.mode == "offline":
        offline(args.directory, args.sha256sums_sha256)
        print("Candidate inventory, supplied digest and portable replay verified.")
    else:
        remote(args.commit, args.sha256sums_sha256)


if __name__ == "__main__":
    try:
        main()
    except (ValueError, OSError, KeyError, TypeError, subprocess.SubprocessError, zipfile.BadZipFile) as exc:
        print(f"Verification failed: {exc}", file=sys.stderr)
        sys.exit(1)
