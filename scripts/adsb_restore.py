"""Verify pinned bulk archives or restore complete releases on demand."""

import argparse
import concurrent.futures
import hashlib
import json
import os
import re
import shutil
import subprocess
import tempfile
import time
from pathlib import Path

from aviation.archive import ROOT, filehash


def read_catalog(path, expected):
    data = path.read_bytes()
    if hashlib.sha256(data).hexdigest() != expected:
        raise ValueError("catalog digest mismatch")
    rows = json.loads(data)
    if not rows or len({r["path"] for r in rows}) != len(rows):
        raise ValueError("empty or duplicate archive paths")
    groups = {}
    for r in rows:
        tag, name, key = r["tag"], r["name"], r["path"]
        if not re.fullmatch(r"v20\d\d\.\d\d\.\d\d-planes-readsb-(?:prod|staging)-\d+", tag):
            raise ValueError("invalid tag")
        url = f"https://github.com/adsblol/globe_history_{tag[1:5]}/releases/download/{tag}/{name}"
        if (
            not re.fullmatch(re.escape(tag) + r"\.tar(?:\.a[a-z])?", name)
            or url != r["url"]
            or not re.fullmatch(r"[a-f0-9]{64}", r["sha256"])
            or not 0 < r["size"] <= 2_000_000_000
            or not re.fullmatch(r"[a-f0-9]{64}", r["metadata_sha256"])
        ):
            raise ValueError("invalid source")
        for value in (key, r["metadata"]):
            if (
                not re.fullmatch(r"(?:adsb|rotation-extra|rotation-history-extra)/[A-Za-z0-9./_-]+", value)
                or ".." in value
                or str(Path(value)) != value
            ):
                raise ValueError("unsafe path")
        if Path(key).parent != Path(r["metadata"]).parent or not r["metadata"].endswith(".json"):
            raise ValueError("unexpected source metadata")
        alias = key.startswith(("adsb/2026-06-pilot/", "adsb/2026-12-21/"))
        if Path(key).name != (name.replace(tag, "snapshot") if alias else name):
            raise ValueError("incorrect filename")
        groups.setdefault(r["metadata"], []).append(r)
    for group in groups.values():
        group.sort(key=lambda r: r["index"])
        for i, r in enumerate(group):
            suffix = ".tar" if len(group) == 1 and r["name"].endswith(".tar") else ".tar.a" + chr(97 + i)
            if (
                r["index"] != i
                or r["name"] != group[0]["tag"] + suffix
                or r["metadata_sha256"] != group[0]["metadata_sha256"]
            ):
                raise ValueError("unordered release")
    return rows


def destination(root, key):
    p = root / key
    if root != root.resolve() or p.resolve() != p or p.is_relative_to(ROOT) or not p.is_relative_to(root):
        raise ValueError("unsafe destination")
    return p


def independent(data, scratch, path):
    key = path.relative_to(scratch)
    original = data / key
    if (
        path.resolve() != path
        or not path.is_file()
        or path.stat().st_nlink != 1
        or (original.exists() and path.samefile(original))
    ):
        raise ValueError(f"not an independent restored file: {key}")


def install_metadata(p, metadata):
    if not p.exists():
        with tempfile.NamedTemporaryFile(dir=p.parent, prefix=".metadata-") as f:
            f.write(metadata)
            f.flush()
            os.fsync(f.fileno())
            if Path(f.name).read_bytes() != metadata:
                raise ValueError("metadata staging mismatch")
            os.link(f.name, p)
    if p.read_bytes() != metadata:
        raise ValueError("changed recovery metadata")


def check(path, r):
    if (
        path.is_symlink()
        or not path.is_file()
        or path.stat().st_size != r["size"]
        or filehash(path) != r["sha256"]
    ):
        raise ValueError("local checksum mismatch: " + str(path))


def stream(r, output=None):
    cmd = [
        "curl",
        "-q",
        "--fail",
        "--silent",
        "--show-error",
        "--location",
        "--proto",
        "=https",
        "--proto-redir",
        "=https",
        "--max-redirs",
        "5",
        "--connect-timeout",
        "40",
        "--speed-limit",
        "1024",
        "--speed-time",
        "180",
        "--max-time",
        "10800",
        "--max-filesize",
        str(r["size"]),
        r["url"],
    ]
    h = hashlib.sha256()
    size = 0
    with subprocess.Popen(cmd, stdout=subprocess.PIPE) as proc:
        try:
            while data := proc.stdout.read(1024 * 1024):
                size += len(data)
                if size > r["size"]:
                    raise ValueError("oversized download")
                h.update(data)
                if output is not None:
                    output.write(data)
        except BaseException:
            proc.kill()
            raise
        if proc.wait() != 0:
            raise OSError("curl failed for " + r["path"])
    if size != r["size"] or h.hexdigest() != r["sha256"]:
        raise ValueError("remote checksum mismatch: " + r["path"])


def restore(root, r):
    p = destination(root, r["path"])
    if p.exists():
        check(p, r)
        return "existing"
    p.parent.mkdir(parents=True, mode=0o700, exist_ok=True)
    if shutil.disk_usage(p.parent).free < r["size"] + 1_000_000_000:
        raise ValueError("not enough space for verified restoration")
    with tempfile.NamedTemporaryFile(dir=p.parent, prefix=".restore-") as f:
        stream(r, f)
        f.flush()
        os.fsync(f.fileno())
        check(Path(f.name), r)
        os.link(f.name, p)
    return "downloaded"


def run(catalog, digest, source, ledger, scratch, selection, workers):
    rows = read_catalog(catalog, digest)
    if not 1 <= workers <= 12 or ledger.is_relative_to(ROOT):
        raise ValueError("private ledger and 1-12 workers required")
    ledger.mkdir(mode=0o700, parents=True, exist_ok=True)
    groups = {r["metadata"] for r in rows}
    if not set(selection) <= groups:
        raise ValueError("unknown release")
    targets = [r for r in rows if not selection or r["metadata"] in selection]
    for key in sorted({r["metadata"] for r in targets}):
        group = sorted([r for r in targets if r["metadata"] == key], key=lambda r: r["index"])
        metadata = destination(source, key).read_bytes()
        if hashlib.sha256(metadata).hexdigest() != group[0]["metadata_sha256"]:
            raise ValueError("changed metadata")
        info = json.loads(metadata)
        assets = sorted(info["assets"], key=lambda a: a["name"])
        if (
            info["tag_name"] != group[0]["tag"]
            or len(group) != len(assets)
            or any(row["release_id"] != info["id"] for row in group)
        ):
            raise ValueError("incomplete release")
        for asset, r in zip(assets, group, strict=True):
            if (
                asset["name"] != r["name"]
                or asset["browser_download_url"] != r["url"]
                or asset["size"] != r["size"]
                or asset.get("digest") not in (None, "sha256:" + r["sha256"])
            ):
                raise ValueError("release mismatch")
        if scratch:
            p = destination(scratch, key)
            p.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
            install_metadata(p, metadata)

    def verify(r):
        receipt = ledger / (hashlib.sha256(r["path"].encode()).hexdigest() + ".json")
        if not scratch and receipt.exists():
            old = json.loads(receipt.read_bytes())
            if old["catalog"] != digest or old["row"] != r or old["mode"] not in ("streamed", "downloaded"):
                raise ValueError("invalid prior verification receipt")
            return
        for attempt in range(3):
            try:
                if scratch:
                    mode = restore(scratch, r)
                else:
                    stream(r)
                    mode = "streamed"
                break
            except OSError:
                if attempt == 2:
                    raise
                time.sleep(20 * (attempt + 1))
        if mode != "existing":
            with tempfile.NamedTemporaryFile(dir=ledger, mode="w") as f:
                json.dump(dict(catalog=digest, row=r, mode=mode, verified_at=time.time()), f)
                f.flush()
                os.fsync(f.fileno())
                if not receipt.exists():
                    os.link(f.name, receipt)
        print(mode, r["path"], flush=True)

    failed = []
    with concurrent.futures.ThreadPoolExecutor(max_workers=workers) as pool:
        futures = {pool.submit(verify, r): r for r in targets}
        for job in concurrent.futures.as_completed(futures):
            try:
                job.result()
            except Exception as e:
                failed.append(futures[job]["path"])
                print("FAILED", failed[-1], repr(e), flush=True)
    if failed:
        raise ValueError(f"{len(failed)} assets failed verification")


if __name__ == "__main__":
    os.umask(0o077)
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("catalog", type=Path)
    parser.add_argument("digest")
    parser.add_argument("data", type=Path)
    parser.add_argument("ledger", type=Path)
    parser.add_argument("--restore", type=Path)
    parser.add_argument("--release", action="append", default=[])
    parser.add_argument("--workers", type=int, default=3)
    args = parser.parse_args()
    if args.restore and not args.release:
        parser.error("select specific release metadata paths for restoration")
    run(
        args.catalog,
        args.digest,
        args.data.resolve(),
        args.ledger.resolve(),
        args.restore.resolve() if args.restore else None,
        args.release,
        args.workers,
    )
