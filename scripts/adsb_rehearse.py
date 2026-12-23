"""Rebuild representative ADS-B indexes from restored archives without changing evidence."""

import argparse
import csv
import gzip
import io
import json
import re
import tarfile
import zlib
from collections import defaultdict
from datetime import UTC, datetime
from pathlib import Path

from aviation.adsb.archive import SplitReader, folders, indexed, parts_for, rows
from aviation.adsb.source import cases, digest, events
from scripts.adsb_restore import independent

SCAN_CHUNK = 1024 * 1024
MAX_INDEXED = 16 * 1024 * 1024
MAX_COMPRESSED = 64 * 1024 * 1024
MAX_DECODED = 2 * 1024 * 1024 * 1024
MAX_CANDIDATE = 64 * 1024 * 1024

KEYS = ("0401", "alternate/0401", "0421", "0423", "0602", "0603")
SNAPSHOT = Path("adsb/2026-12-21")
SNAPSHOT_FIELDS = (
    "registration",
    "icao",
    "points",
    "first_utc",
    "last_utc",
    "observed_callsigns",
    "member",
    "joined_offset_bytes",
    "gzip_bytes",
)


def scan(parts, selected):
    """Independently rescan restored releases without changing the frozen publication scanner."""
    tails = {r[k].encode() for r in selected for k in ("Tail_Number", "Div1TailNum")}
    numbers = [re.escape(r["Flight_Number_Reporting_Airline"].encode()) for r in selected]
    pattern = re.compile(rb"SWA0?(?:" + b"|".join(numbers) + rb")(?![0-9])")
    # Retain enough bytes for a whole flight number and its lookahead.
    overlap = 4 + max(map(len, numbers), default=0) + 1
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
                if m.size > MAX_COMPRESSED:
                    raise ValueError("Oversized trace member")
                data = archive.extractfile(m).read()
                try:
                    decoded = bytearray()
                    prefix = bytearray()
                    window = b""
                    total = 0
                    matched = False
                    with gzip.GzipFile(fileobj=io.BytesIO(data)) as gz:
                        while chunk := gz.read(SCAN_CHUNK):
                            total += len(chunk)
                            if total > MAX_DECODED:
                                raise ValueError("Oversized decoded trace")
                            if len(prefix) < 512:
                                prefix.extend(chunk[: 512 - len(prefix)])
                            if total <= MAX_CANDIDATE:
                                decoded.extend(chunk)
                            else:
                                decoded.clear()
                            if not matched:
                                window += chunk
                                match = pattern.search(window)
                                # A match at the end needs its next byte to evaluate
                                # the negative lookahead correctly.
                                matched = bool(match and match.end() < len(window))
                                window = window[-overlap:]
                        if not matched:
                            matched = bool(pattern.search(window))
                    matched = matched or any(t in prefix for t in tails)
                except (EOFError, gzip.BadGzipFile, zlib.error):
                    bad.append(m.name)
                    continue
                if not matched:
                    continue
                if total > MAX_CANDIDATE or m.size > MAX_INDEXED:
                    raise ValueError("Oversized candidate trace")
                ident = json.loads(decoded)["icao"]
                if ident in found:
                    raise ValueError("Duplicate trace")
                found[ident] = data
    finally:
        stream.close()
    return found, count, bad


def restored_parts(data, scratch, raw, original, meta):
    """Use saved release metadata and check every restored file independently."""
    assets = sorted(meta["assets"], key=lambda asset: asset["name"])
    if len(assets) != len(original):
        raise ValueError(f"Part inventory mismatch in {raw}")
    restored = []
    for path, asset in zip(original, assets, strict=True):
        target = scratch / path.relative_to(data)
        independent(data, scratch, target)
        if target.is_symlink() or not target.is_file() or target.stat().st_size != asset["size"]:
            raise ValueError(f"Missing or incorrect restored part: {target}")
        if "sha256:" + digest(target) != asset["digest"]:
            raise ValueError(f"Restored digest mismatch: {target}")
        restored.append(target)
    return restored


def rehearsal_index(data, scratch, key, selected):
    folder, raw = folders(data / "adsb", key)
    restored_raw = scratch / raw.relative_to(data)
    if (restored_raw / "release.json").read_bytes() != (raw / "release.json").read_bytes():
        raise ValueError(f"Restored release metadata differs for {key}")
    parts, meta = parts_for(restored_raw, key, True)
    for part in parts:
        independent(data, scratch, part)
    expected = indexed(folder, parts)
    found, total, unreadable = scan(parts, selected)
    log = folder / "unreadable.json"
    if not log.exists() and not key.startswith("06"):
        raise ValueError(f"Missing unreadable-member evidence for {key}")
    recorded = json.loads(log.read_text()) if log.exists() else []
    if (
        found != expected
        or total != int((folder / "count.txt").read_text())
        or unreadable != [entry[0] for entry in recorded]
    ):
        raise ValueError(f"Candidate scan differs from saved evidence for {key}")
    return {
        "key": key,
        "trace_files": total,
        "unreadable": unreadable,
        "candidates": len(found),
        "parts": len(parts),
        "release": meta["tag_name"],
    }


def snapshot_rows(parts):
    result = []
    count = 0
    stream = SplitReader(parts)
    try:
        with tarfile.open(fileobj=stream, mode="r|", bufsize=1048576) as archive:
            for member in archive:
                if not member.isfile() or "/traces/" not in member.name or not member.name.endswith(".json"):
                    continue
                count += 1
                if member.size > 16 * 1024 * 1024:
                    raise ValueError("Oversized snapshot trace member")
                data = archive.extractfile(member).read()
                header = zlib.decompressobj(31).decompress(data, 1024).split(b'"trace":')[0]
                if b"SOUTHWEST AIRLINES" not in header.upper():
                    continue
                with gzip.GzipFile(fileobj=io.BytesIO(data)) as compressed:
                    decoded = compressed.read(128 * 1024 * 1024 + 1)
                if len(decoded) > 128 * 1024 * 1024:
                    raise ValueError("Oversized decoded snapshot trace")
                record = json.loads(decoded)
                points = record["trace"]
                if not points:
                    continue
                flights = sorted(
                    {str(p[8].get("flight", "")).strip() for p in points if isinstance(p[8], dict)} - {""}
                )
                utc = lambda t: datetime.fromtimestamp(t, UTC).isoformat()  # noqa: E731
                result.append(
                    [
                        record.get("r"),
                        record["icao"],
                        len(points),
                        utc(record["timestamp"] + points[0][0]),
                        utc(record["timestamp"] + points[-1][0]),
                        " ".join(flights),
                        member.name,
                        member.offset_data,
                        member.size,
                    ]
                )
    finally:
        stream.close()
    if not result:
        raise ValueError("No nonempty Southwest snapshot traces")
    return sorted(result, key=lambda row: str(row[0])), count


def rehearsal_snapshot(data, scratch, output):
    folder = data / SNAPSHOT
    meta = json.loads((folder / "release.json").read_text())
    assets = sorted(meta["assets"], key=lambda asset: asset["name"])
    if len(assets) != 2 or [a["name"] for a in assets] != [
        meta["tag_name"] + ".tar.aa",
        meta["tag_name"] + ".tar.ab",
    ]:
        raise ValueError("Unexpected snapshot release assets")
    original = [folder / "snapshot.tar.aa", folder / "snapshot.tar.ab"]
    parts = restored_parts(data, scratch, folder, original, meta)
    actual, count = snapshot_rows(parts)
    destination = output / "southwest.csv"
    with destination.open("x", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(SNAPSHOT_FIELDS)
        writer.writerows(actual)
    if rows(destination) != rows(folder / "southwest.csv"):
        raise ValueError("Snapshot Southwest rows differ from retained evidence")
    return {
        "release": meta["tag_name"],
        "trace_files": count,
        "candidates": len(actual),
        "points": sum(row[2] for row in actual),
        "parts": len(parts),
    }


def run(data, scratch, output):
    if not all(path.is_absolute() for path in (data, scratch, output)):
        raise ValueError("All paths must be absolute")
    data, scratch = data.resolve(strict=True), scratch.resolve(strict=True)
    repo = Path(__file__).resolve().parents[1]
    if (
        data.is_relative_to(repo)
        or scratch.is_relative_to(repo)
        or data.is_relative_to(scratch)
        or scratch.is_relative_to(data)
    ):
        raise ValueError("Data and scratch must be separate private directories")
    if output.exists() or output.is_symlink():
        raise ValueError("Output must be a fresh path")
    output = output.parent.resolve(strict=True) / output.name
    if any(output.is_relative_to(root) or root.is_relative_to(output) for root in (data, scratch, repo)):
        raise ValueError("Output must be separate from data and scratch")
    cohort = cases(data)
    selected = defaultdict(list)
    for record in cohort:
        for key in {event.strftime("%m%d") for event in events(record)}:
            selected[key].append(record)
    output.mkdir(mode=0o700)
    report = {"indexes": []}
    for key in KEYS:
        group = selected[key.removeprefix("alternate/")]
        if not group:
            raise ValueError(f"Empty cohort for {key}")
        report["indexes"].append(rehearsal_index(data, scratch, key, group))
    report["snapshot"] = rehearsal_snapshot(data, scratch, output)
    (output / "rehearsal.json").write_text(json.dumps(report, indent=2) + "\n")
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("data", type=Path)
    parser.add_argument("scratch", type=Path)
    parser.add_argument("fresh_output", type=Path)
    args = parser.parse_args()
    print(json.dumps(run(args.data, args.scratch, args.fresh_output), indent=2))


if __name__ == "__main__":
    main()
