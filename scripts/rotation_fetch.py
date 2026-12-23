"""Acquire only pinned ADS-B.lol daily releases, with size and digest checks."""

import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

from aviation.archive import ROOT, filehash


def choose(records, day):
    if not re.fullmatch(r"[0-9]{4}", day):
        raise ValueError("expected MMDD")
    tags = [
        r
        for r in records
        if re.fullmatch(rf"v2026\.{day[:2]}\.{day[2:]}-planes-readsb-(prod|staging)-0", r["tag_name"])
    ]
    if not tags:
        raise ValueError("missing release " + day)
    return max(tags, key=lambda r: (sum(a["size"] for a in r["assets"]), r["tag_name"]))


def fetch(root, day):
    if root.is_relative_to(ROOT):
        raise ValueError("private source store required")
    records = []
    for p in sorted(root.glob("releases*.json")):
        records.extend(json.loads(p.read_bytes()))
    records.extend(json.loads(p.read_bytes()) for p in root.glob("day????.json"))
    release = choose(records, day)
    tag = release["tag_name"]
    folder = root / "2026-03-10" / day
    folder.mkdir(mode=0o700, parents=True, exist_ok=True)
    meta = folder / "release.json"
    if meta.exists():
        release = json.loads(meta.read_bytes())
        if release["tag_name"] != tag:
            raise ValueError("changed release")
    else:
        meta.write_text(json.dumps(release, sort_keys=True))
    assets = sorted(release["assets"], key=lambda a: a["name"])
    if not assets or len(assets) > 4:
        raise ValueError("unexpected part count")
    for i, asset in enumerate(assets):
        name = tag + ".tar.a" + chr(97 + i)
        url = f"https://github.com/adsblol/globe_history_2026/releases/download/{tag}/{name}"
        if (
            asset["name"] != name
            or asset["browser_download_url"] != url
            or not 0 < asset["size"] <= 2_000_000_000
        ):
            raise ValueError("unexpected source")
        target = folder / name
        partial = target.with_suffix(target.suffix + ".partial")
        if not target.exists():
            if shutil.disk_usage(folder).free < asset["size"] + 6_000_000_000:
                raise ValueError("insufficient free disk")
            if not partial.exists() or partial.stat().st_size != asset["size"]:
                subprocess.run(
                    [
                        "curl",
                        "-fsSL",
                        "--proto",
                        "=https",
                        "--proto-redir",
                        "=https",
                        "--retry",
                        "2",
                        "--max-filesize",
                        str(asset["size"]),
                        "-C",
                        "-",
                        "-o",
                        str(partial),
                        url,
                    ],
                    check=True,
                )
            if partial.stat().st_size != asset["size"] or "sha256:" + filehash(partial) != asset["digest"]:
                raise ValueError("changed part")
            partial.rename(target)
        elif target.stat().st_size != asset["size"] or "sha256:" + filehash(target) != asset["digest"]:
            raise ValueError("changed local source")
        print(name, asset["size"], flush=True)


if __name__ == "__main__":
    os.umask(0o077)
    for day in sys.argv[2:]:
        fetch(Path(sys.argv[1]).resolve(), day)
