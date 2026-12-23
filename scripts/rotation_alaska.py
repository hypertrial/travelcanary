"""Private, tail-blind aircraft association for same-registration Alaska pairs."""

import csv
import gzip
import json
import os
import re
import sys
from bisect import bisect_left, bisect_right
from collections import defaultdict
from datetime import UTC, datetime
from pathlib import Path

from aviation.adsb.reconstruct import distance
from aviation.archive import ROOT, canonical, digest, filehash
from aviation.audit_sources import save
from scripts.rotation_evidence import validate_air
from scripts.rotation_history import AIRPORTS
from scripts.rotations import connect


def prepare(work, out):
    validate_air(work)
    with connect(work) as db:
        for name in ("air_evidence", "times"):
            db.from_parquet(str(work / f"{name}.parquet")).create_view(name)
        db.execute("""create temp table alaska as select l.period,l.csv_row,l.FlightDate,
        l.Flight_Number_Reporting_Airline flight,l.Origin,l.Dest,l.Tail_Number tail,
        (t.st+t.TaxiOut)*60 takeoff,(t.fin-t.TaxiIn)*60 landing
        from legs l join times t using(period,csv_row)
        where l.Reporting_Airline='AS' and l.FlightDate>='2026-01-01'
        and t.st=t.latest and l.Cancelled=0 and l.Diverted=0 and l.DivAirportLandings=0
        and l.AirTime>0 and l.TaxiOut>=0 and l.TaxiIn>=0 and l.TaxiOut+l.TaxiIn+l.AirTime=l.ActualElapsedTime""")
        db.execute("""create temp table cases as select a_month||'_'||a_row||'_'||b_month||'_'||b_row case_id,
        a_month||'_'||a_row leg_a,b_month||'_'||b_row leg_b,clocks_agree,shared_minutes
        from air_evidence e join alaska a on a.period=e.a_month and a.csv_row=e.a_row
        join alaska b on b.period=e.b_month and b.csv_row=e.b_row where a.tail=b.tail""")
        db.execute("""create temp table population as select *, period||'_'||csv_row leg_id from alaska""")
        db.execute("""create temp table flagged as select * from population where leg_id in
        (select leg_a from cases union select leg_b from cases)""")
        db.execute("""create temp table controls as
        select a.leg_id case_leg,b.leg_id control_leg from flagged a
        join population b using(FlightDate,Origin,Dest)
        where b.leg_id not in (select leg_id from flagged) and b.tail is not null and a.tail<>b.tail
        qualify row_number() over(partition by a.leg_id order by abs(a.takeoff-b.takeoff),b.leg_id)=1""")
        for name, query in [
            ("cases", "from cases order by case_id"),
            ("controls", "from controls order by case_leg"),
            (
                "legs",
                "from population where leg_id in (select leg_id from flagged union select control_leg from controls) order by leg_id",
            ),
        ]:
            db.execute(f"copy ({query}) to ? (header,format csv)", [str(out / f"{name}.csv")])


def read(path):
    with path.open() as f:
        return list(csv.DictReader(f))


def day(t):
    return datetime.fromtimestamp(t, UTC).strftime("%m%d")


def candidates(legs):
    days = defaultdict(list)
    for r in legs:
        start, end = int(r["takeoff"]), int(r["landing"])
        for k in {day(start - 300), day(start), day(end), day(end + 300)}:
            days[k].append(r)
    return days


def assess(points, r, coords):
    start, end = int(r["takeoff"]), int(r["landing"])
    airborne = [p for p in points if start - 90 <= p[0] <= end + 90 and p[3] != "ground" and p[3] is not None]
    if len(airborne) < 3:
        return None
    origin, dest = coords[r["Origin"]], coords[r["Dest"]]
    near1 = [p for p in airborne if abs(p[0] - start) <= 180 and distance(p, origin) <= 15]
    near2 = [p for p in airborne if abs(p[0] - end) <= 180 and distance(p, dest) <= 15]
    if not near1 and not near2:
        return None
    calls = defaultdict(int)
    for p in airborne:
        if p[4]:
            calls[p[4]] += 1
    exact = {f"{op}{int(r['flight'])}" for op in ("ASA", "HAL")}
    good = sum(n for k, n in calls.items() if k in exact)
    return dict(
        origin=bool(near1),
        destination=bool(near2),
        calls=dict(calls),
        exact=good >= 2,
        positions=len(airborne),
    )


def parse_trace(path):
    raw = gzip.decompress(path.read_bytes())
    if b"ASA" not in raw and b"HAL" not in raw:
        return "", []
    data = json.loads(raw)
    if path.name != data["icao"] + ".json.gz":
        raise ValueError("trace identity")
    points = []
    for p in data["trace"]:
        if None in p[1:3]:
            continue
        call = re.sub(r"^([A-Z]{3})0+(?=[0-9])", r"\1", ((p[8] or {}).get("flight") or "").strip())
        points.append((data["timestamp"] + p[0], p[1], p[2], p[3], call, p[9]))
    return data.get("r", ""), points


def scan_day(folder, legs, coords, out):
    rows = []
    receipt = json.loads((folder / "receipt.json").read_bytes())
    expected = {r["icao"]: r["sha256"] for r in receipt["selected"]}
    if receipt["day"] != folder.name or {p.name.split(".")[0] for p in folder.glob("*.json.gz")} != set(
        expected
    ):
        raise ValueError("coverage mismatch")
    for path in sorted(folder.glob("*.json.gz")):
        if path.is_symlink() or filehash(path) != expected[path.name.split(".")[0]]:
            raise ValueError("changed trace")
        tail, points = parse_trace(path)
        points.sort(key=lambda p: p[0])
        times = [p[0] for p in points]
        calls = {p[4] for p in points if p[4].startswith(("ASA", "HAL"))}
        if not calls and tail not in {r["tail"] for r in legs}:
            continue
        nearby = {int(p[0] // 300) for p in points if p[3] != "ground"}
        for r in legs:
            if not any(
                int(int(r[f]) // 300) + d in nearby for f in ("takeoff", "landing") for d in (-1, 0, 1)
            ):
                continue
            start, end = int(r["takeoff"]), int(r["landing"])
            if not any(
                abs(p[0] - t) <= 180 and p[3] != "ground" and distance(p, coords[code]) <= 15
                for t, code in [(start, r["Origin"]), (end, r["Dest"])]
                for p in points[bisect_left(times, t - 180) : bisect_right(times, t + 180)]
            ):
                continue
            hit = assess(points[bisect_left(times, start - 90) : bisect_right(times, end + 90)], r, coords)
            if hit:
                rows.append(
                    dict(
                        leg=r["leg_id"],
                        tail=tail,
                        icao=path.name.split(".")[0],
                        source=folder.name,
                        sha=filehash(path),
                        **hit,
                    )
                )
    save(
        out / f"{folder.name}.json",
        dict(inputs=scan_key(folder, legs), rows=rows, checksum=digest(canonical(rows))),
    )


def scan_key(folder, legs):
    return [filehash(Path(__file__)), filehash(folder / "receipt.json"), digest(canonical(legs))]


def checked_hits(folder, legs, path):
    record = json.loads(path.read_bytes())
    if record["inputs"] != scan_key(folder, legs) or record["checksum"] != digest(canonical(record["rows"])):
        raise ValueError("stale or damaged match evidence")
    return record["rows"]


def scan(work, raw, out):
    coords = {r["iata"]: (float(r["lat"]), float(r["lon"])) for r in read(work / "airports.csv") if r["iata"]}
    coords["PBI"] = coords["DJT"]
    if filehash(work / "airports.csv") != AIRPORTS:
        raise ValueError("airport edition")
    for k, legs in sorted(candidates(read(out / "legs.csv")).items()):
        folder = raw / k
        if not folder.is_dir():
            continue
        if (out / f"{k}.json").exists():
            checked_hits(folder, legs, out / f"{k}.json")
        else:
            scan_day(folder, legs, coords, out)
            print(k, len(legs), flush=True)


if __name__ == "__main__":
    os.umask(0o077)
    work, raw, out = map(lambda x: Path(x).resolve(), sys.argv[1:4])
    if out.is_relative_to(ROOT) or out.is_relative_to(work) or out.is_relative_to(raw):
        raise ValueError("private output required")
    out.mkdir(exist_ok=True, mode=0o700)
    prepare(work, out)
    scan(work, raw, out)
