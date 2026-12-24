"""Bounded private April supplement. Keep the baseline and all verified evidence."""

import fcntl
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import threading
from pathlib import Path

from aviation.adsb.archive import parts_for
from aviation.archive import ROOT, filehash
from scripts.mainland_release import load, require
from scripts.mainland_rescan import checked_rescan, inspect_parts
from scripts.rotation_alaska import AIRPORTS, candidates, checked_hits, read, scan_day
from scripts.rotation_fetch import choose
from scripts.rotation_raw import extract_day

BASELINE = "bc95d87ec9a1ae2c9bd8d6b1a4437551bfa3f4edd845311eecb6536d51d8a805"
CATALOG = "dc682f2e3e3c8547bb21ac9d6b6772649cdcfe03e5e40223be85b207e53ca01f"
DAYS = [f"04{n:02}" for n in range(1, 31)]


def baseline(data):
    base = data / "mainland-v1"
    manifest = base / "review/manifest.json"
    require(filehash(manifest) == BASELINE, "changed study edition")
    files = load(manifest)["files"]
    for name, digest in files.items():
        require(filehash(base / name) == digest, "changed evidence " + name)
    return files


def plan(data):
    files = baseline(data)
    catalog = data / "rotation-extra/releases8.json"
    require(filehash(catalog) == CATALOG, "changed April catalog")
    records = load(catalog)
    missing = []
    for k in DAYS:
        name = f"rescans/{k}.json"
        if name in files:
            p = data / "rotation-extended/raw" / k / "receipt.json"
            if checked_rescan(data / "mainland-v1" / name, k, load(p), filehash(p))["complete"]:
                continue
        missing.append(k)
    return {k: choose(records, k) for k in sorted(missing, key=lambda x: abs(int(x) - 422))}


def write(path, value):
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(value, sort_keys=True, indent=2))
    tmp.replace(path)


def transfer(folder, tag, a, index, limited):
    name = f"{tag}.tar.a{chr(97 + index)}"
    url = f"https://github.com/adsblol/globe_history_2026/releases/download/{tag}/{name}"
    require(
        a["name"] == name
        and a["browser_download_url"] == url
        and 0 < a["size"] <= 2_000_000_000
        and re.fullmatch("sha256:[0-9a-f]{64}", a["digest"]),
        "invalid asset",
    )
    p = folder / name
    tmp = folder / (name + ".partial")
    for path in [p, tmp]:
        require(path.resolve() == path, "unsafe archive destination")

    def valid(path):
        return path.stat().st_size == a["size"] and "sha256:" + filehash(path) == a["digest"]

    if p.exists():
        require(valid(p), "changed retained part")
        return
    if tmp.exists() and tmp.stat().st_size >= a["size"] and not valid(tmp):
        raise ValueError("invalid partial, preserve for inspection")
    for _ in range(5):
        if tmp.exists() and tmp.stat().st_size >= a["size"]:
            break
        require(
            shutil.disk_usage(folder).free > 140 * 1024**3
            if limited
            else shutil.disk_usage(folder).free > 48 * 1024**3,
            "reserve space for December",
        )
        print(name, tmp.stat().st_size if tmp.exists() else 0, flush=True)
        cmd = [
            "/usr/bin/curl",
            "-qfsSL",
            "--proto",
            "=https",
            "--proto-redir",
            "=https",
            "--connect-timeout",
            "25",
            "--speed-time",
            "100",
            "--speed-limit",
            "1024",
            "--max-time",
            "3600",
            "--max-filesize",
            str(a["size"]),
            "-C",
            "-",
            "-o",
            str(tmp),
        ]
        if limited:
            cmd.extend(["--limit-rate", "1200K"])
        subprocess.run([*cmd, url], check=False)
    require(tmp.exists() and valid(tmp), "unverified part")
    tmp.rename(p)


def collect(data, out):
    releases = plan(data)
    for name in ["raw", "routes", "rescans", "pins"]:
        (out / name).mkdir(exist_ok=True)
    legs = candidates(read(data / "mainland-v1/routes/legs.csv"))
    airports = data / "rotations-v1/airports.csv"
    require(filehash(airports) == AIRPORTS, "airport edition")
    coords = {r["iata"]: (float(r["lat"]), float(r["lon"])) for r in read(airports) if r["iata"]}
    coords["PBI"] = coords["DJT"]
    for k, r in releases.items():
        source = out / "2026-03-10" / k
        pin = out / "pins" / f"{k}.json"
        receipt = out / "raw" / k / "receipt.json"
        report = out / "rescans" / f"{k}.json"
        index = out / "routes" / f"{k}.json"
        meta = source / "release.json"
        files = [meta, receipt, report, index]
        if pin.exists():
            require(
                load(pin) == {p.name + str(p.parent.name): filehash(p) for p in files}, "supplement changed"
            )
            checked_hits(receipt.parent, legs[k], index)
            continue
        source.mkdir(parents=True, exist_ok=True)
        if not meta.exists():
            write(meta, r)
        require(load(meta) == r, "edition mismatch")
        december = data / "december-2026/status.json"
        limited = not december.exists() or bool(load(december)["pending"])
        for i, a in enumerate(sorted(r["assets"], key=lambda x: x["name"])):
            transfer(source, r["tag_name"], a, i, limited)
        if not receipt.exists():
            extract_day(out, out / "raw", k, set(), [0], threading.Lock())
        parts, _ = parts_for(source, k, True)
        rec = load(receipt)
        require(rec["source_parts"] == {a["name"]: a["digest"] for a in r["assets"]}, "receipt edition")
        result = inspect_parts(parts, rec)
        result.update(day=k, tag=r["tag_name"], receipt=filehash(receipt))
        require(result["complete"], "archive gaps " + k)
        with tempfile.TemporaryDirectory(dir=out) as temp:
            scan_day(receipt.parent, legs[k], coords, Path(temp))
            (Path(temp) / index.name).replace(index)
        write(report, result)
        write(pin, {p.name + str(p.parent.name): filehash(p) for p in files})
        print("verified", k, flush=True)


if __name__ == "__main__":
    os.umask(0o077)
    root = Path(sys.argv[1]).resolve()
    dest = root / "alaska-v2/supplement"
    require(not root.is_relative_to(ROOT) and dest.resolve() == dest, "private storage required")
    dest.mkdir(parents=True, exist_ok=True)
    with (dest / "lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        collect(root, dest)
