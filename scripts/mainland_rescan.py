"""One release at a time, independently check coverage of literal ASA broadcasts."""

import concurrent.futures
import gzip
import hashlib
import io
import json
import os
import re
import shutil
import sys
import tarfile
import tempfile
import time
import zlib
from pathlib import Path

from aviation.adsb.archive import SplitReader
from aviation.archive import ROOT, filehash
from scripts.adsb_restore import read_catalog, stream

PROTOCOL_SHA256 = "af7f311b8a6cadc9eec1729ae5e779b8b78da2b5afa34cce06e35054dbeb2644"


def frozen_protocol(base):
    data = (base / "protocol.json").read_bytes()
    if hashlib.sha256(data).hexdigest() != PROTOCOL_SHA256:
        raise ValueError("protocol changed")
    return json.loads(data)


def checked_rescan(target, day, receipt, digest):
    record = json.loads(target.read_bytes())
    gaps = record["gaps"]
    if (
        receipt["day"] != day
        or record["day"] != day
        or record["tag"] != receipt["release"].split("/")[-1]
        or record["receipt"] != digest
        or record["traces"] != receipt["trace_count"]
        or record["selected"] != len(receipt["selected"])
        or not isinstance(gaps, list)
        or record["complete"] is not (len(gaps) == 0)
    ):
        raise ValueError(f"stale or inconsistent rescan for {day}")
    return record


def inspect_parts(parts, receipt):
    indexed = {item["member"]: item["sha256"] for item in receipt["selected"]}
    if len(indexed) != len(receipt["selected"]):
        raise ValueError("duplicate member")
    errors = []
    found = {}
    seen = set()
    reader = SplitReader(parts)
    try:
        with tarfile.open(fileobj=reader, mode="r|", bufsize=1048576) as archive:
            for m in archive:
                if not m.isfile() or "traces/" not in m.name or not m.name.endswith(".json"):
                    continue
                if m.name in seen:
                    raise ValueError("duplicate trace path")
                seen.add(m.name)
                if m.size > 64 * 1024**2:
                    errors.append(m.name)
                    continue
                data = archive.extractfile(m).read()
                if m.name in indexed and hashlib.sha256(data).hexdigest() != indexed[m.name]:
                    raise ValueError("changed candidate")
                try:
                    with gzip.GzipFile(fileobj=io.BytesIO(data)) as gz:
                        size = 0
                        tail = b""
                        relevant = False
                        while chunk := gz.read(1024**2):
                            size += len(chunk)
                            if size > 2 * 1024**3:
                                raise ValueError("trace expansion limit")
                            block = tail + chunk
                            relevant |= b"ASA" in block or b"\\u" in block
                            tail = block[-8:]
                    if relevant and m.name not in indexed:
                        if size > 64 * 1024**2:
                            errors.append(m.name)
                            continue
                        raw = gzip.decompress(data)
                        if (
                            b"\\u" in raw
                            and any(
                                ((point[8] or {}).get("flight") or "").strip().startswith("ASA")
                                for point in json.loads(raw)["trace"]
                            )
                        ) or re.search(rb'"flight"\s*:\s*"\s*ASA', raw):
                            errors.append(m.name)
                    if m.name in indexed:
                        found[m.name] = indexed[m.name]
                except (gzip.BadGzipFile, EOFError, OSError, zlib.error):
                    errors.append(m.name)
    finally:
        reader.close()
    if found != indexed or len(seen) != receipt["trace_count"]:
        raise ValueError("incomplete replay")
    return dict(traces=len(seen), selected=len(found), gaps=errors, complete=not errors)


def obtain(row, data, scratch):
    source = data / row["path"]
    if source.is_file():
        if source.resolve() != source or filehash(source) != row["sha256"]:
            raise ValueError("changed local archive")
        return source
    for attempt in range(3):
        try:
            with tempfile.NamedTemporaryFile(dir=scratch, delete=False) as out:
                stream(row, out)
            return Path(out.name)
        except OSError:
            if attempt == 2:
                raise
            if "out" in locals():
                Path(out.name).unlink(missing_ok=True)
            time.sleep(20)


def run(data):
    if data.is_relative_to(ROOT):
        raise ValueError("private storage required")
    base = data / "mainland-v1"
    protocol = frozen_protocol(base)
    catalog = "adsb-recovery/catalog.json"
    rows = read_catalog(data / catalog, protocol["sha256"][catalog])
    dest = base / "rescans"
    dest.mkdir(exist_ok=True)
    for day in protocol["dates"]:
        if not re.fullmatch(r"[0-9]{4}", day):
            raise ValueError("day")
        name = f"rotation-extended/raw/{day}/receipt.json"
        if filehash(data / name) != protocol["sha256"][name]:
            raise ValueError("receipt changed")
        receipt = json.loads((data / name).read_bytes())
        tag = receipt["release"].split("/")[-1]
        group = sorted([r for r in rows if r["tag"] == tag], key=lambda r: r["index"])
        if not group or {r["name"]: "sha256:" + r["sha256"] for r in group} != receipt["source_parts"]:
            raise ValueError("wrong edition")
        target = dest / f"{day}.json"
        if target.exists():
            checked_rescan(target, day, receipt, protocol["sha256"][name])
            continue
        need = sum(r["size"] for r in group)
        if need > 8 * 1024**3 or shutil.disk_usage(base).free < need + 10 * 1024**3:
            raise ValueError("insufficient scratch budget")
        print(day, tag, flush=True)
        with tempfile.TemporaryDirectory(dir=base) as scratch:
            with concurrent.futures.ThreadPoolExecutor(max_workers=3) as pool:
                parts = list(pool.map(lambda row: obtain(row, data, scratch), group))
            result = inspect_parts(parts, receipt)
            result.update(receipt=protocol["sha256"][name], tag=tag, day=day)
            tmp = Path(scratch) / "report.json"
            tmp.write_text(json.dumps(result, indent=2))
            os.link(tmp, target)
            print(day, result["complete"], len(result["gaps"]), flush=True)


if __name__ == "__main__":
    os.umask(0o077)
    run(Path(sys.argv[1]).resolve())
