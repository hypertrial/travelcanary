"""Replay reported April island matches from original archive members.

This validates reported positive witnesses, not the original search's uniqueness
or completeness. BTS and clock inputs are local projections, not original CSVs.
"""

import csv
import gzip
import hashlib
import json
import math
import os
import sys
from collections import Counter, defaultdict
from datetime import UTC, datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import duckdb

from aviation.adsb.archive import folders, parts_for
from aviation.adsb.source import address
from aviation.archive import ROOT, filehash
from scripts.rotation_history import AIRPORTS
from scripts.rotation_replay import check_bts, members, read_range

DATES = {"2026-04-21", "2026-04-22"}
AIRPORT_CODES = {"HNL", "OGG", "KOA", "LIH", "ITO"}


def distance_km(lat, lon, airport):
    a, b, c, d = map(math.radians, (lat, lon, *airport))
    h = math.sin((c - a) / 2) ** 2 + math.cos(a) * math.cos(c) * math.sin((d - b) / 2) ** 2
    return 12742 * math.asin(math.sqrt(min(1, h)))


def check_trace(data, ident, registration, flight, start, end, origin, dest, coords):
    trace = json.loads(gzip.decompress(data))
    if trace["icao"] != ident or trace.get("r") != registration or address(registration) != ident:
        raise ValueError("trace identity")
    points = []
    for p in trace["trace"]:
        if len(p) <= 8 or not isinstance(p[8], dict) or p[3] in (None, "ground") or None in p[1:3]:
            continue
        call = (p[8].get("flight") or "").strip()
        if not call.startswith("ASA") or not call[3:].isdigit() or int(call[3:]) != int(flight):
            continue
        t = trace["timestamp"] + p[0]
        if start - 60 <= t <= end + 60:
            points.append((t, p[1], p[2]))
    if len(points) < 3:
        raise ValueError("insufficient callsign points")
    for t, airport in ((start, origin), (end, dest)):
        if not any(abs(p[0] - t) <= 300 and distance_km(p[1], p[2], coords[airport]) <= 25 for p in points):
            raise ValueError("missing airport endpoint")


def run(evidence, raw, adsb, extra, work, out):
    if out.exists() or out.resolve().is_relative_to(ROOT):
        raise ValueError("fresh private output required")
    if filehash(work / "airports.csv") != AIRPORTS:
        raise ValueError("airport mismatch")
    with (work / "airports.csv").open() as f:
        airports = {r["iata"]: r for r in csv.DictReader(f) if r["iata"]}
    coords = {k: (float(v["lat"]), float(v["lon"])) for k, v in airports.items()}
    zones = {k: ZoneInfo(v["tz"]) for k, v in airports.items()}
    result_path = evidence / "results.json"
    results = json.loads(result_path.read_bytes())
    positives = [x for x in results["details"] if x[-1] in ("same", "suffix", "other")]
    if len({x[1] for x in positives}) != len(positives):
        raise ValueError("duplicate positive leg")
    selected = []
    with duckdb.connect() as db:
        for day, leg, tail, hits, group, outcome in positives:
            period, row = leg.split("_")
            if period != "2026-04" or len(hits) != 1:
                raise ValueError("unexpected positive")
            query = db.execute(
                """select l.FlightDate::varchar,l.Origin,l.Dest,l.Tail_Number,
                l.Flight_Number_Reporting_Airline::varchar,(t.st+t.TaxiOut)*60,
                (t.fin-t.TaxiIn)*60,t.st=t.latest from read_parquet(?) l
                join read_parquet(?) t using(period,csv_row) where l.period=? and l.csv_row=?""",
                [str(work / (period + ".parquet")), str(work / "times.parquet"), period, int(row)],
            ).fetchall()
            if len(query) != 1:
                raise ValueError("projection identity")
            date, origin, dest, btail, flight, start, end, unique_clock = query[0]
            if date not in DATES:
                continue
            if (
                tail != btail
                or not unique_clock
                or origin not in AIRPORT_CODES
                or dest not in AIRPORT_CODES
                or origin == dest
            ):
                raise ValueError("projection mismatch")
            record = dict(
                FlightDate=date,
                Origin=origin,
                Dest=dest,
                tail=tail,
                flight=flight,
                period=period,
                csv_row=int(row),
                leg_id=leg,
                takeoff=start,
                landing=end,
            )
            check_bts(db, work, record, zones)
            if any(datetime.fromtimestamp(t, UTC).strftime("%m%d") != day for t in (start, end)):
                raise ValueError("UTC day mismatch")
            ident, reg = hits[0]
            expected_group = (
                "before" if date == "2026-04-21" else ("after_AS" if tail.endswith("AS") else "after_other")
            )
            expected_result = (
                "same"
                if reg == tail
                else "suffix"
                if tail.endswith("AS") and reg == tail[:-2] + "HA"
                else "other"
            )
            if (group, outcome) != (expected_group, expected_result):
                raise ValueError("classification mismatch")
            selected.append((day, ident, reg, flight, start, end, origin, dest, date))
    if len(selected) != 19 or Counter(x[-1] for x in selected) != {"2026-04-21": 11, "2026-04-22": 8}:
        raise ValueError("unexpected service-date coverage")
    wanted = defaultdict(set)
    for day, ident, *_ in selected:
        wanted[day].add(ident)
    traces = {}
    receipt_hashes = {}
    for day, ids in sorted(wanted.items()):
        receipt_path = raw / day / "receipt.json"
        receipt = json.loads(receipt_path.read_bytes())
        _, folder = folders(extra if day == "0422" else adsb, day)
        parts, meta = parts_for(folder, day, False)
        if receipt["day"] != day or receipt["source_parts"] != {
            a["name"]: a["digest"] for a in meta["assets"]
        }:
            raise ValueError("receipt release mismatch")
        items = [x for x in receipt["selected"] if x["icao"] in ids]
        if (
            len(items) != len(ids)
            or {x["icao"] for x in items} != ids
            or len({x["member"] for x in items}) != len(ids)
        ):
            raise ValueError("receipt coverage")
        offsets = members(parts, {x["member"] for x in items})
        for item in items:
            offset, size = offsets[item["member"]]
            if size != item["bytes"]:
                raise ValueError("member size")
            data = read_range(parts, offset, size)
            if (
                hashlib.sha256(data).hexdigest() != item["sha256"]
                or data != (raw / day / (item["icao"] + ".json.gz")).read_bytes()
            ):
                raise ValueError("member digest or local copy mismatch")
            traces[day, item["icao"]] = data
        receipt_hashes[day] = filehash(receipt_path)
        print(day, len(items), flush=True)
    for day, ident, reg, flight, start, end, origin, dest, _ in selected:
        check_trace(traces[day, ident], ident, reg, flight, start, end, origin, dest, coords)
    out.mkdir(mode=0o700, parents=True)
    summary = dict(
        status="passed",
        matches=len(selected),
        service_dates=dict(Counter(x[-1] for x in selected)),
        archive_members=len(traces),
        receipt_sha256=receipt_hashes,
        results_sha256=filehash(result_path),
        projection_sha256={
            p: filehash(work / p) for p in ("2026-04.parquet", "times.parquet", "airports.csv")
        },
        assumptions="Reported single candidates only; ASA numeric flight match, at least three airborne positioned points within takeoff-60s to landing+60s, each endpoint within 300s and 25km. No uniqueness or completeness rescan. Original BTS CSV not checked; split part digests compared with release receipts, not rehashed.",
    )
    (out / "summary.json").write_text(json.dumps(summary, indent=2) + "\n")
    print(summary, flush=True)


if __name__ == "__main__":
    os.umask(0o077)
    if len(sys.argv) != 7:
        raise SystemExit("usage: rotation_island_replay.py evidence raw adsb extra work private-output")
    run(*(Path(x).resolve() for x in sys.argv[1:]))
