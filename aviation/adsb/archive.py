"""Read the two historical archive layouts without extracting untrusted tar paths."""

import csv
import gzip
import hashlib
import json
import re
import tarfile
import zlib
from collections import defaultdict

from .source import address, digest, events

ALTERNATES = "0401 0427 0703 0718 0801 0809 0813 0823 0903 0904 1023".split()


def rows(path):
    with path.open(newline="") as f:
        return list(csv.DictReader(f))


def folders(root, key):
    if key.startswith("06") or key == "0701":
        label = key[2:] if key.startswith("06") else key
        index = root / "2026-06-expanded" / label
        raw = root / "2026-06-pilot" / label if label in ("01", "02") else index
        return index, raw
    return root / "2026-03-10" / key, root / "2026-03-10" / key


def parts_for(raw, key, full):
    meta = json.loads((raw / "release.json").read_text())
    tag = meta["tag_name"]
    day = key.split("/")[-1]
    if not re.fullmatch(r"v2026\." + day[:2] + r"\." + day[2:] + r"-planes-readsb-(prod|staging)-\d+", tag):
        raise ValueError(f"Wrong archive date for {key}")
    assets = sorted(meta["assets"], key=lambda x: x["name"])
    pilot = raw.parent.name == "2026-06-pilot"
    parts = []
    for i, asset in enumerate(assets):
        suffix = ".tar.a" + chr(97 + i)
        if asset["name"] != tag + suffix:
            raise ValueError(f"Missing or reordered split parts for {key}")
        path = raw / (("snapshot" if pilot else tag) + suffix)
        if path.stat().st_size != asset["size"] or path.is_symlink():
            raise ValueError(f"Invalid part {path}")
        if full and "sha256:" + digest(path) != asset["digest"]:
            raise ValueError(f"Digest mismatch for {path}")
        parts.append(path)
    if not parts or set(raw.glob("*.tar.*")) != set(parts):
        raise ValueError(f"Unexpected archive parts for {key}")
    return parts, meta


def read_range(parts, offset, size):
    if offset < 0 or not 0 < size <= 16 * 1024 * 1024:
        raise ValueError("Invalid member range")
    data = bytearray()
    for part in parts:
        length = part.stat().st_size
        if offset >= length:
            offset -= length
            continue
        with part.open("rb") as f:
            f.seek(offset)
            data.extend(f.read(size - len(data)))
        if len(data) == size:
            return bytes(data)
        offset = 0
    raise ValueError("Truncated split archive")


def indexed(folder, parts):
    found = {}
    for m in rows(folder / "matches.csv"):
        ident = m["icao"]
        if not re.fullmatch("~?[a-f0-9]{6}", ident) or ident in found:
            raise ValueError("Invalid trace identifier")
        data = read_range(parts, int(m["offset"]), int(m["size"]))
        if (
            hashlib.sha256(data).hexdigest() != m["sha256"]
            or data != (folder / (ident + ".json.gz")).read_bytes()
        ):
            raise ValueError(f"Candidate disagrees with archive in {folder}")
        info = json.loads(gzip.decompress(data))
        if (info["icao"], info.get("r", ""), len(info["trace"])) != (
            ident,
            m["registration"],
            int(m["points"]),
        ):
            raise ValueError("Trace identity or point count mismatch")
        found[ident] = data
    if {p.name for p in folder.glob("*.json.gz")} != {i + ".json.gz" for i in found}:
        raise ValueError("Candidate index does not cover all traces")
    return found


class SplitReader:
    def __init__(self, parts):
        self.parts = iter(parts)
        self.file = None

    def read(self, n):
        data = bytearray()
        while len(data) < n:
            if self.file is None:
                part = next(self.parts, None)
                if part is None:
                    break
                self.file = part.open("rb")
            chunk = self.file.read(n - len(data))
            if not chunk:
                self.close()
            data.extend(chunk)
        return bytes(data)

    def close(self):
        if self.file is not None:
            self.file.close()
            self.file = None


def scan(parts, selected):
    """Rebuild the candidate set in memory when the full scan is requested."""
    tails = {r[k].encode() for r in selected for k in ("Tail_Number", "Div1TailNum")}
    numbers = [re.escape(r["Flight_Number_Reporting_Airline"].encode()) for r in selected]
    pattern = re.compile(rb"SWA0?(?:" + b"|".join(numbers) + rb")(?![0-9])")
    found = {}
    bad = []
    count = 0
    stream = SplitReader(parts)
    try:
        with tarfile.open(fileobj=stream, mode="r|", bufsize=1048576) as archive:
            for m in archive:
                if not m.isfile() or "traces/" not in m.name or not m.name.endswith(".json"):
                    continue
                count += 1
                if m.size > 16 * 1024 * 1024:
                    raise ValueError("Oversized trace member")
                data = archive.extractfile(m).read()
                try:
                    raw = gzip.decompress(data)
                except (EOFError, gzip.BadGzipFile, zlib.error):
                    bad.append(m.name)
                    continue
                if not any(t in raw[:512] for t in tails) and not pattern.search(raw):
                    continue
                ident = json.loads(raw)["icao"]
                if ident in found:
                    raise ValueError("Duplicate trace")
                found[ident] = data
    finally:
        stream.close()
    return found, count, bad


def verify(root, cohort, full=False):
    selected = defaultdict(list)
    for r in cohort:
        for key in {t.strftime("%m%d") for t in events(r)}:
            selected[key].append(r)
    for day in ALTERNATES:
        selected["alternate/" + day] = selected[day]
    expected = {key for key in selected if not key.startswith("06") and key != "0701"}
    base = root / "2026-03-10"
    inventory = rows(base / "inventory.csv")
    if len(inventory) != len(expected) or {r["folder"] for r in inventory} != expected:
        raise ValueError("Missing, duplicate or unexpected inventory dates")
    records = {r["folder"]: r for r in inventory}
    result = {}
    audit = []
    for key, group in sorted(selected.items()):
        folder, raw = folders(root, key)
        parts, meta = parts_for(raw, key, full)
        count = int((folder / "count.txt").read_text())
        log = folder / "unreadable.json"
        # Earlier June scans stopped on any unreadable member and did not write an empty log.
        bad = json.loads(log.read_text()) if log.exists() or key in expected else []
        if key not in expected:
            if len(bad) != int(key == "0623"):
                raise ValueError(f"Unexpected unreadable count for {key}")
            receipts = (folder / "SHA256SUMS").read_text().splitlines()
            if [r.split()[0] for r in receipts] != [
                a["digest"].removeprefix("sha256:") for a in sorted(meta["assets"], key=lambda a: a["name"])
            ]:
                raise ValueError(f"Invalid digest receipt for {key}")
        if count <= 0:
            raise ValueError("Missing trace coverage")
        size = sum(p.stat().st_size for p in parts)
        if key in expected:
            inv = records[key]
            if (meta["html_url"], len(parts), size, count, len(bad)) != (
                inv["release"],
                int(inv["parts"]),
                int(inv["bytes"]),
                int(inv["trace_files"]),
                int(inv["unreadable"]),
            ):
                raise ValueError(f"Inventory mismatch for {key}")
            if json.loads((folder / "verified.json").read_text()) != {
                a["name"]: a["digest"].removeprefix("sha256:") for a in meta["assets"]
            }:
                raise ValueError(f"Invalid digest receipt for {key}")
        data = indexed(folder, parts)
        if full:
            rebuilt, total, unreadable = scan(parts, group)
            if rebuilt != data or total != count or unreadable != [b[0] for b in bad]:
                raise ValueError(f"Rebuilt index differs for {key}")
        result[key] = data
        audit.append([key, meta["html_url"], len(parts), size, count, len(bad), len(data)])
    if sum(len(result[k]) for k in expected) != 336 or sum(int(r["parts"]) for r in inventory) != 282:
        raise ValueError("Incomplete non-June edition")
    if len(result) != 145 or sum(map(len, result.values())) != 377:
        raise ValueError("Incomplete combined archive inventory")
    # Two pre-reviewed gaps use a single alternate trace, never a union of overlapping points.
    for r in cohort:
        replacement = {
            ("2026-04-27", "1577"): ("0427", "Tail_Number"),
            ("2026-07-02", "2844"): ("0703", "Div1TailNum"),
        }.get((r["FlightDate"], r["Flight_Number_Reporting_Airline"]))
        if replacement:
            day, field = replacement
            ident = address(r[field])
            result[day][ident] = result["alternate/" + day][ident]
    return result, audit
