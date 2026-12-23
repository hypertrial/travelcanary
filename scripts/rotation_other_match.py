"""Tail-blind screen of preserved callsigns for remaining overlap pairs."""

import csv
import gzip
import json
import os
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

import duckdb

from aviation.adsb.source import address
from aviation.archive import ROOT, filehash
from scripts.rotation_alaska import assess
from scripts.rotation_associate import nearest
from scripts.rotation_other import select
from scripts.rotation_tracking_proof import FIELDS, certify


def parse_trace(path):
    with gzip.open(path, "rb") as f:
        data = json.loads(f.read(128 * 1024**2 + 1))
    if path.name != data["icao"] + ".json.gz":
        raise ValueError("trace identity")
    points = []
    for p in data["trace"]:
        if p[1] is None or p[2] is None:
            continue
        call = re.sub(r"^([A-Z]{3})0+(?=[0-9])", r"\1", ((p[8] or {}).get("flight") or "").strip())
        points.append((data["timestamp"] + p[0], p[1], p[2], p[3], call, p[9]))
    return data.get("r", "").strip().upper(), points


def match(leg, points):
    coords = {leg["Origin"]: (leg["olat"], leg["olon"]), leg["Dest"]: (leg["dlat"], leg["dlon"])}
    hit = assess(points, leg, coords)
    if hit and hit["calls"].get(leg["call"], 0) >= 2:
        return [
            p for p in points if p[4] == leg["call"] and p[5] == "adsb_icao" and p[3] not in ("ground", None)
        ]
    return None


def run(patterns, work, raw, out):
    if out.is_relative_to(ROOT):
        raise ValueError("private output required")
    days = json.loads((raw / "selection.json").read_bytes())
    if days != select(patterns, work):
        raise ValueError("changed selection")
    hits = defaultdict(lambda: defaultdict(list))
    selected = {}
    sources = {}
    for day, legs in days.items():
        folder = raw / day
        receipt = json.loads((folder / "receipt.json").read_bytes())
        sources[day] = filehash(folder / "receipt.json")
        for r in legs:
            selected[r["period"], r["csv_row"]] = r
        for trace in receipt["selected"]:
            ident = trace["icao"]
            if len(ident) != 6 or any(c not in "abcdef0123456789" for c in ident):
                continue
            path = folder / (ident + ".json.gz")
            if filehash(path) != trace["sha256"]:
                raise ValueError("changed member")
            tail, points = parse_trace(path)
            for leg in legs:
                result = match(leg, points)
                if result is not None:
                    hits[leg["period"], leg["csv_row"]][ident, tail].extend(result)
    resolved = {}
    records = []
    for key, leg in selected.items():
        candidates = hits[key]
        status = "ambiguous" if candidates else "missing"
        if len(candidates) == 1:
            (((ident, tail), pts),) = candidates.items()
            try:
                consistent = address(tail) == ident
            except ValueError:
                consistent = False
            if consistent:
                resolved[key] = (ident, pts)
                status = "same" if tail == leg["tail"] else "different"
            else:
                status = "address_unverified"
        records.append(dict(leg=leg, candidates=list(candidates), status=status))
    with duckdb.connect() as db:
        pairs = db.execute(
            "select a_month,a_row,b_month,b_row,greatest(a_start,b_start)*60,least(a_end,b_end)*60,clocks_agree from read_parquet(?) order by 1,2,3,4",
            [str(patterns / "cases.parquet")],
        ).fetchall()
    results = {}
    observations = []
    for ma, ra, mb, rb, start, end, agree in pairs:
        a, b = (ma, ra), (mb, rb)
        key = f"{ma}_{ra}_{mb}_{rb}"
        status = "outside_selection" if a not in selected and b not in selected else "incomplete"
        if a in resolved and b in resolved:
            (ida, pa), (idb, pb) = resolved[a], resolved[b]
            status = "same_address" if ida == idb else "distinct"
            if ida != idb and agree:
                obs = nearest(
                    *[
                        sorted((p for p in points if start <= p[0] <= end), key=lambda p: p[0])
                        for points in (pa, pb)
                    ]
                )
                if obs and abs(obs[1][1] - obs[2][1]) > 2:
                    _, p, q = obs
                    observations.append([key, ida, idb, f"{p[0]:.6f}", f"{q[0]:.6f}", p[1], p[2], q[1], q[2]])
                    status = "separated"
        results[key] = status
    out.mkdir(mode=0o700)
    with (out / "observations.csv").open("w") as f:
        writer = csv.writer(f)
        writer.writerow(FIELDS)
        writer.writerows(observations)
    if observations:
        certify(out / "observations.csv", out / "Positions.lean")
    summary = dict(
        pairs=Counter(results.values()), legs_including_controls=Counter(r["status"] for r in records)
    )
    (out / "details.json").write_text(json.dumps(dict(records=records, results=results, sources=sources)))
    (out / "summary.json").write_text(json.dumps(summary, indent=2))
    print(summary)


if __name__ == "__main__":
    os.umask(0o077)
    run(*(Path(x).resolve() for x in sys.argv[1:]))
