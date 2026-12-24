"""Extract original ADS-B traces for the private rotation investigation."""

import argparse
import concurrent.futures
import gzip
import hashlib
import io
import json
import re
import shutil
import tarfile
import tempfile
import threading
import zlib
from datetime import UTC, datetime, timedelta
from pathlib import Path

import duckdb

from aviation.adsb.archive import SplitReader, folders, parts_for
from aviation.archive import ROOT

# Include interisland operators as well as Alaska, Hawaiian and Southwest.
FLIGHT = re.compile(rb'"flight"\s*:\s*"(?:ASA|HAL|MHO|FDY|AAH|TSK)[A-Z0-9 ]*"')
BROAD_FLIGHT = re.compile(rb'"flight"\s*:\s*"(?:ASA|HAL|SWA|MHO|FDY|AAH|TSK)[A-Z0-9 ]*"')
SELECTION = "ASA HAL MHO FDY AAH TSK callsigns or Alaska overlap tails"
BROAD_SELECTION = "ASA HAL SWA MHO FDY AAH TSK callsigns or Alaska overlap tails"
IDENT = re.compile(r"~?[a-f0-9]{6}\Z")
LIMIT = 15 * 1000**3
TRACE_LIMIT = 128 * 1024**2
SCAN_LIMIT = 2 * 1024**3


def _exclude_oversized(stream, first):
    """Only for the default callsign scan without tails. Require literal prefix absence."""
    size = 0
    overlap = b""
    chunk = first
    while chunk:
        size += len(chunk)
        if size > SCAN_LIMIT:
            raise ValueError("trace expansion limit")
        block = overlap + chunk
        if any(token in block for token in (b"ASA", b"HAL", b"MHO", b"FDY", b"AAH", b"TSK", b"\\u")):
            raise ValueError("oversized possible candidate")
        overlap = block[-2:]
        chunk = stream.read(1024**2)


def population(work):
    with duckdb.connect() as db:
        path = str(work / "movement.parquet")
        rows = db.execute(
            """select distinct tail,st,fin,period from read_parquet(?)
            where carrier='AS' and (overlap_minutes>1 or air_overlap>1)""",
            [path],
        ).fetchall()
    tails = {row[0].strip().upper() for row in rows if row[0]}
    dates = set()
    for _, start, end, _ in rows:
        if start is None or end is None or end < start or end - start > 7 * 1440:
            continue
        first = datetime.fromtimestamp(start * 60, UTC).date()
        last = datetime.fromtimestamp(end * 60, UTC).date()
        for n in range((last - first).days + 1):
            day = first + timedelta(days=n)
            if day.year == 2026:
                dates.add(day.strftime("%m%d"))
    return tails, dates


def extract_day(root, output, day, tails, budget, lock, broad=False, *, callsigns=None):
    flight = BROAD_FLIGHT if broad else FLIGHT
    selection = BROAD_SELECTION if broad else SELECTION
    if callsigns is not None:
        if not callsigns or any(not re.fullmatch(r"[A-Z]{3}[0-9]{1,5}", c) for c in callsigns):
            raise ValueError("invalid callsigns")
        names = "|".join(f"{c[:3]}0*{int(c[3:])}" for c in sorted(callsigns))
        flight = re.compile(rb'"flight"\s*:\s*"(?:' + names.encode() + rb')[ ]*"')
        selection = "Exact callsigns or recorded tails: " + " ".join(sorted(callsigns))
    _, raw = folders(root, day)
    parts, meta = parts_for(raw, day, True)
    source = {a["name"]: a["digest"] for a in meta["assets"]}
    target = output / day
    if target.exists():
        raise ValueError(f"Output already exists: {target}")
    temp = Path(tempfile.mkdtemp(prefix=f".{day}-", dir=output))
    written = 0
    stream = SplitReader(parts)
    bad = []
    count = 0
    matches = []
    try:
        with tarfile.open(fileobj=stream, mode="r|", bufsize=1048576) as archive:
            for member in archive:
                if not member.isfile() or "traces/" not in member.name or not member.name.endswith(".json"):
                    continue
                count += 1
                if member.size > 16 * 1024 * 1024:
                    bad.append(member.name)
                    continue
                data = archive.extractfile(member).read()
                try:
                    with gzip.GzipFile(fileobj=io.BytesIO(data)) as stream_in:
                        trace_bytes = stream_in.read(TRACE_LIMIT + 1)
                        if len(trace_bytes) > TRACE_LIMIT:
                            if tails or flight is not FLIGHT:
                                raise ValueError("expanded trace too large")
                            _exclude_oversized(stream_in, trace_bytes)
                            continue
                except (EOFError, gzip.BadGzipFile, zlib.error):
                    bad.append(member.name)
                    continue
                if not flight.search(trace_bytes) and not any(
                    t.encode() in trace_bytes[:1024] for t in tails
                ):
                    continue
                trace = json.loads(trace_bytes)
                ident = trace["icao"]
                if not IDENT.fullmatch(ident):
                    raise ValueError(f"Invalid identifier: {ident}")
                if not flight.search(trace_bytes) and trace.get("r", "").strip().upper() not in tails:
                    continue
                path = temp / (ident + ".json.gz")
                if path.exists():
                    raise ValueError(f"Duplicate identifier: {ident}")
                with lock:
                    if budget[0] + len(data) > LIMIT:
                        raise ValueError("15 GB output limit reached")
                    budget[0] += len(data)
                    written += len(data)
                path.write_bytes(data)
                matches.append(
                    {
                        "icao": ident,
                        "sha256": hashlib.sha256(data).hexdigest(),
                        "bytes": len(data),
                        "member": member.name,
                    }
                )
        receipt = {
            "day": day,
            "release": meta["html_url"],
            "source_parts": source,
            "tails": sorted(tails),
            "trace_count": count,
            "unreadable": bad,
            "selected": matches,
            "selection": selection,
        }
        receipt_bytes = (json.dumps(receipt, sort_keys=True, indent=2) + "\n").encode()
        with lock:
            if budget[0] + len(receipt_bytes) > LIMIT:
                raise ValueError("15 GB output limit reached")
            budget[0] += len(receipt_bytes)
            written += len(receipt_bytes)
        (temp / "receipt.json").write_bytes(receipt_bytes)
        temp.rename(target)
        print(f"{day}: {len(matches)} traces, {written} bytes, {len(bad)} unreadable", flush=True)
        return day
    except BaseException:
        with lock:
            budget[0] -= written
        shutil.rmtree(temp, ignore_errors=True)
        raise
    finally:
        stream.close()


def completed(root, output, day, tails, broad=False):
    target = output / day
    if not target.exists():
        return False
    receipt = json.loads((target / "receipt.json").read_text())
    _, raw = folders(root, day)
    _, meta = parts_for(raw, day, False)
    source = {a["name"]: a["digest"] for a in meta["assets"]}
    selection = BROAD_SELECTION if broad else SELECTION
    if (receipt["day"], receipt["source_parts"], receipt["selection"]) != (day, source, selection):
        raise ValueError(f"Existing receipt does not match inputs: {target}")
    if "tails" in receipt and receipt["tails"] != sorted(tails):
        raise ValueError(f"Existing receipt tails do not match inputs: {target}")
    if "tails" not in receipt:
        if not broad:
            raise ValueError(f"Existing receipt lacks tails: {target}")
        print(
            f"{day}: legacy receipt lacks recorded tails; completeness assumes unchanged population",
            flush=True,
        )
    selected = receipt["selected"]
    names = set()
    for item in selected:
        ident = item["icao"]
        if not IDENT.fullmatch(ident) or ident in names:
            raise ValueError(f"Invalid receipt identifier in {target}")
        names.add(ident)
        data = (target / (ident + ".json.gz")).read_bytes()
        if len(data) != item["bytes"] or hashlib.sha256(data).hexdigest() != item["sha256"]:
            raise ValueError(f"Changed output trace in {target}")
    if {p.name for p in target.iterdir()} != {"receipt.json", *(ident + ".json.gz" for ident in names)}:
        raise ValueError(f"Unexpected output files in {target}")
    return True


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("adsb", type=Path)
    parser.add_argument("work", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--workers", type=int, default=2)
    parser.add_argument("--broad", action="store_true", help="also retain SWA callsigns")
    parser.add_argument("--days", help="comma-separated case dates (MMDD)")
    args = parser.parse_args()
    if args.workers < 1 or args.workers > 4:
        parser.error("workers must be between 1 and 4")
    if args.output.resolve().is_relative_to(ROOT):
        parser.error("private output required")
    tails, cases = population(args.work)
    args.output.mkdir(mode=0o700, parents=True, exist_ok=True)
    keys = [
        p.name for p in (args.adsb / "2026-03-10").iterdir() if p.is_dir() and re.fullmatch(r"\d{4}", p.name)
    ]
    keys += [
        "06" + p.name
        for p in (args.adsb / "2026-06-expanded").glob("*")
        if p.is_dir() and re.fullmatch(r"\d{2}", p.name)
    ]
    keys = sorted(set(keys) & cases, key=lambda k: (k[:2] not in ("03", "04"), k[:2] != "07", k))
    if args.days:
        requested = set(args.days.split(","))
        if not requested <= set(keys):
            parser.error("requested days must be available Alaska overlap case dates")
        keys = [key for key in keys if key in requested]
    budget = [sum(p.stat().st_size for p in args.output.rglob("*") if p.is_file())]
    lock = threading.Lock()
    if budget[0] > LIMIT:
        raise ValueError("Existing output exceeds 15 GB limit")
    keys = [key for key in keys if not completed(args.adsb, args.output, key, tails, args.broad)]
    with concurrent.futures.ThreadPoolExecutor(max_workers=args.workers) as pool:
        futures = {
            pool.submit(extract_day, args.adsb, args.output, k, tails, budget, lock, args.broad): k
            for k in keys
        }
        for future in concurrent.futures.as_completed(futures):
            try:
                future.result()
            except BaseException:
                for pending in futures:
                    pending.cancel()
                raise


if __name__ == "__main__":
    main()
