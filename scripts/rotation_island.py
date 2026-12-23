"""Independent callsign-first check on interisland services and post-switch controls."""

import csv
import gzip
import json
import os
import re
import sys
from collections import Counter, defaultdict
from datetime import UTC, datetime
from pathlib import Path

from aviation.adsb.reconstruct import distance
from aviation.adsb.source import address
from aviation.archive import ROOT, canonical, digest, filehash
from aviation.audit_sources import save
from scripts.rotation_history import AIRPORTS
from scripts.rotations import connect


def analyze_day(folder, by_number, coords):
    hits = defaultdict(set)
    receipt = json.loads((folder / "receipt.json").read_bytes())
    for item in receipt["selected"]:
        if not re.fullmatch(r"~?[a-f0-9]{6}", item["icao"]):
            raise ValueError("invalid address")
        path = folder / (item["icao"] + ".json.gz")
        if filehash(path) != item["sha256"]:
            raise ValueError("changed trace")
        with gzip.open(path) as f:
            raw = f.read()
        if b"ASA" not in raw:
            continue
        d = json.loads(raw)
        if d["icao"] != item["icao"]:
            raise ValueError("address mismatch")
        try:
            if address(d.get("r") or "") != d["icao"]:
                continue
        except ValueError:
            continue
        positions = defaultdict(list)
        for p in d["trace"]:
            if not p[8] or not p[8].get("flight") or p[3] in ("ground", None) or None in p[1:3]:
                continue
            call = p[8]["flight"].strip()
            if call.startswith("ASA") and call[3:].isdigit():
                num = int(call[3:])
                if num in by_number:
                    positions[num].append((d["timestamp"] + p[0], p[1], p[2]))
        for num, pts in positions.items():
            for leg, start, end, o, dest, _, _ in by_number[num]:
                sample = [p for p in pts if start - 60 <= p[0] <= end + 60]
                if len(sample) < 3:
                    continue
                if all(
                    any(abs(p[0] - t) <= 300 and distance(p, coords[code]) <= 25 for p in sample)
                    for t, code in [(start, o), (end, dest)]
                ):
                    hits[leg].add((d["icao"], d["r"]))
    return {k: sorted(v) for k, v in hits.items()}


def run(work, raw, out):
    if out.is_relative_to(ROOT):
        raise ValueError("private output required")
    out.mkdir(mode=0o700, exist_ok=True)
    if filehash(work / "airports.csv") != AIRPORTS:
        raise ValueError("airport mismatch")
    with (work / "airports.csv").open() as f:
        coords = {r["iata"]: (float(r["lat"]), float(r["lon"])) for r in csv.DictReader(f) if r["iata"]}
    with connect(work) as db:
        db.from_parquet(str(work / "times.parquet")).create_view("times")
        rows = db.execute("""select l.period||'_'||l.csv_row,(t.st+t.TaxiOut)*60,(t.fin-t.TaxiIn)*60,
        l.Origin,l.Dest,l.Tail_Number,l.FlightDate::varchar,l.Flight_Number_Reporting_Airline::int
        from legs l join times t using(period,csv_row)
        where l.Reporting_Airline='AS' and l.Origin in ('HNL','OGG','KOA','LIH','ITO')
        and l.Dest in ('HNL','OGG','KOA','LIH','ITO') and l.Origin<>l.Dest and t.st=t.latest and
        l.Cancelled=0 and l.Diverted=0 and l.DivAirportLandings=0 and l.AirTime>0
        and l.ActualElapsedTime=l.TaxiOut+l.TaxiIn+l.AirTime order by 1""").fetchall()
    grouped = defaultdict(lambda: defaultdict(list))
    for *leg, num in rows:
        day = datetime.fromtimestamp(leg[1], UTC).strftime("%m%d")
        if datetime.fromtimestamp(leg[2], UTC).strftime("%m%d") == day:
            grouped[day][num].append(leg)
    counts = defaultdict(Counter)
    details = []
    for day, by_number in sorted(grouped.items()):
        folder = raw / day
        if not (folder / "receipt.json").exists():
            continue
        cache = out / f"{day}.json"
        identity = [
            filehash(Path(__file__)),
            filehash(folder / "receipt.json"),
            AIRPORTS,
            digest(canonical(sorted(by_number.items()))),
        ]
        if not cache.exists():
            hits = analyze_day(folder, by_number, coords)
            save(cache, dict(identity=identity, hits=hits, checksum=digest(canonical(hits))))
        record = json.loads(cache.read_bytes())
        if record["identity"] != identity or record["checksum"] != digest(canonical(record["hits"])):
            raise ValueError("stale comparison")
        for legs in by_number.values():
            for leg, _, _, _, _, tail, date in legs:
                hits = record["hits"].get(leg, [])
                group = (
                    "before"
                    if date < "2026-04-22"
                    else "after_AS"
                    if tail and tail.endswith("AS")
                    else "after_other"
                )
                result = (
                    "absent"
                    if not hits
                    else "ambiguous"
                    if len(hits) > 1
                    else "same"
                    if hits[0][1] == tail
                    else "suffix"
                    if tail and tail.endswith("AS") and hits[0][1] == tail[:-2] + "HA"
                    else "other"
                )
                counts[group][result] += 1
                details.append([day, leg, tail, hits, group, result])
        print(day, flush=True)
    save(out / "results.json", dict(summary={k: dict(v) for k, v in counts.items()}, details=details))
    print(counts)


if __name__ == "__main__":
    os.umask(0o077)
    run(*(Path(x).resolve() for x in sys.argv[1:]))
