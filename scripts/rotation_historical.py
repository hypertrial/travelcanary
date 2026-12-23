"""Private historical non-AS tracking screen; archive selection is retrospective."""

import csv
import gzip
import hashlib
import io
import json
import os
import re
import sys
import tarfile
from collections import Counter, defaultdict
from datetime import UTC, datetime
from pathlib import Path

import duckdb

from aviation.adsb.archive import SplitReader
from aviation.adsb.source import address
from aviation.archive import ROOT, filehash
from scripts.rotation_associate import nearest
from scripts.rotation_other_match import match, parse_trace
from scripts.rotation_tracking_proof import FIELDS, certify

DAYS = {"2024-03-09": "DL", "2024-03-10": "DL", "2025-09-02": "F9"}
PREFIX = {"DL": "DAL", "F9": "FFT"}


def parts(root, day):
    meta_path = root / (day.replace("-", ".") + "-prod.json")
    meta = json.loads(meta_path.read_bytes())
    tag = meta["tag_name"]
    if not re.fullmatch("v" + re.escape(day.replace("-", ".")) + r"-planes-readsb-prod-\d+", tag):
        raise ValueError("unexpected release tag")
    assets = sorted(meta["assets"], key=lambda x: x["name"])
    names = [a["name"] for a in assets]
    if names != [tag + ".tar"] and names != [tag + ".tar.a" + chr(97 + i) for i in range(len(names))]:
        raise ValueError("incomplete or unexpected parts")
    if not names or len(names) > 26:
        raise ValueError("invalid parts")
    records = []
    for item in assets:
        path = root / item["name"]
        if path.is_symlink() or path.stat().st_size != item["size"]:
            raise ValueError("part size mismatch")
        sha = filehash(path)
        upstream = item.get("digest")
        if day.startswith("2025") and upstream != "sha256:" + sha:
            raise ValueError("part digest mismatch")
        if upstream and upstream != "sha256:" + sha:
            raise ValueError("part digest mismatch")
        records.append({"name": path.name, "sha256": sha, "upstream_digest": upstream, "bytes": item["size"]})
    return [root / n for n in names], {"metadata_sha256": filehash(meta_path), "parts": records}


def selection(patterns):
    with duckdb.connect() as db:
        rs = db.execute(
            """select period,csv_row,tail,carrier,Flight_Number_Reporting_Airline,
          Origin,Dest,(st+TaxiOut)*60,(fin-TaxiIn)*60,olat,olon,dlat,dlon
          from read_parquet(?) where carrier in ('DL','F9') and st=latest
          and AirTime>0 and TaxiOut>=0 and TaxiIn>=0""",
            [str(patterns / "legs.parquet")],
        ).fetchall()
    days = defaultdict(list)
    for period, row, tail, carrier, num, o, d, start, end, olat, olon, dlat, dlon in rs:
        if not str(num).isdigit():
            continue
        leg = dict(
            period=period,
            csv_row=row,
            tail=tail,
            carrier=carrier,
            flight=num,
            Origin=o,
            Dest=d,
            takeoff=start,
            landing=end,
            olat=olat,
            olon=olon,
            dlat=dlat,
            dlon=dlon,
            call=PREFIX[carrier] + str(int(num)),
        )
        for day, c in DAYS.items():
            begin = datetime.fromisoformat(day).replace(tzinfo=UTC).timestamp()
            if c == carrier and start < begin + 86400 and end >= begin:
                days[day].append(leg)
    return days


def run(patterns, work, archive, out):
    if (
        out.exists()
        or out.resolve().is_relative_to(ROOT.resolve())
        or out.resolve().is_relative_to(work.resolve())
    ):
        raise ValueError("fresh private output required")
    days = selection(patterns)
    out.mkdir(mode=0o700, parents=True)
    hits = defaultdict(lambda: defaultdict(list))
    selected = {}
    sources = {}
    unreadable = {}
    for day in DAYS:
        legs = days.get(day, [])
        for leg in legs:
            selected[(leg["period"], leg["csv_row"])] = leg
        paths, sources[day] = parts(archive, day)
        calls = {leg["call"] for leg in legs}
        pattern = (
            re.compile(
                rb'"flight"\s*:\s*"(?:'
                + b"|".join(re.escape(c[:3].encode()) + b"0*" + c[3:].encode() for c in sorted(calls))
                + rb') *"'
            )
            if calls
            else None
        )
        folder = out / day
        folder.mkdir(mode=0o700)
        bad = []
        selected_members = []
        stream = SplitReader(paths)
        try:
            with tarfile.open(fileobj=stream, mode="r|", bufsize=1048576) as tar:
                for member in tar:
                    if (
                        not member.isfile()
                        or "traces/" not in member.name
                        or not member.name.endswith(".json")
                    ):
                        continue
                    if member.size > 16 * 1024**2:
                        bad.append(member.name)
                        continue
                    data = tar.extractfile(member).read()
                    try:
                        with gzip.GzipFile(fileobj=io.BytesIO(data)) as gz:
                            raw = gz.read(128 * 1024**2 + 1)
                        if len(raw) > 128 * 1024**2:
                            raise ValueError("expanded trace too large")
                    except (OSError, EOFError, ValueError):
                        bad.append(member.name)
                        continue
                    if pattern is None or not pattern.search(raw):
                        continue
                    trace = json.loads(raw)
                    ident = trace["icao"]
                    if not re.fullmatch(r"~?[a-f0-9]{6}", ident):
                        raise ValueError("invalid ICAO")
                    path = folder / (ident + ".json.gz")
                    if path.exists():
                        raise ValueError("duplicate ICAO")
                    path.write_bytes(data)
                    selected_members.append(
                        {"icao": ident, "member": member.name, "sha256": hashlib.sha256(data).hexdigest()}
                    )
                    tail, points = parse_trace(path)
                    for leg in legs:
                        result = match(leg, points)
                        if result is not None:
                            hits[(leg["period"], leg["csv_row"])][(ident, tail)].extend(result)
        finally:
            stream.close()
        sources[day]["selected_members"] = selected_members
        unreadable[day] = bad
    resolved = {}
    records = []
    for key, leg in selected.items():
        candidates = hits[key]
        status = "missing" if not candidates else "ambiguous"
        if len(candidates) == 1:
            (ident, tail), points = next(iter(candidates.items()))
            try:
                consistent = address(tail) == ident
            except ValueError:
                consistent = False
            if consistent:
                resolved[key] = (ident, points)
                status = "same" if tail == leg["tail"] else "different"
            else:
                status = "address_unverified"
        records.append({"leg": leg, "candidates": list(candidates), "status": status})
    with duckdb.connect() as db:
        pairs = db.execute(
            "select a_month,a_row,b_month,b_row,greatest(a_start,b_start)*60,least(a_end,b_end)*60,clocks_agree from read_parquet(?)",
            [str(patterns / "cases.parquet")],
        ).fetchall()
    results = {}
    observations = []
    for ma, ra, mb, rb, start, end, agree in pairs:
        a = (ma, ra)
        b = (mb, rb)
        if a not in selected and b not in selected:
            continue
        key = f"{ma}_{ra}_{mb}_{rb}"
        status = "incomplete"
        if a in resolved and b in resolved:
            (ia, pa), (ib, pb) = resolved[a], resolved[b]
            status = "same_address" if ia == ib else "distinct"
            if ia != ib and agree:
                obs = nearest(
                    *[
                        sorted((p for p in points if start <= p[0] <= end), key=lambda p: p[0])
                        for points in (pa, pb)
                    ]
                )
                if obs and abs(obs[1][1] - obs[2][1]) > 2:
                    _, p, q = obs
                    observations.append([key, ia, ib, f"{p[0]:.6f}", f"{q[0]:.6f}", p[1], p[2], q[1], q[2]])
                    status = "separated"
        results[key] = status
    with (out / "observations.csv").open("w", newline="") as f:
        w = csv.writer(f)
        w.writerow(FIELDS)
        w.writerows(observations)
    if observations:
        certify(out / "observations.csv", out / "Positions.lean")
    (out / "details.json").write_text(
        json.dumps({"records": records, "results": results, "sources": sources, "unreadable": unreadable})
    )
    (out / "summary.json").write_text(
        json.dumps(
            {
                "legs": dict(Counter(r["status"] for r in records)),
                "pairs": dict(Counter(results.values())),
                "unreadable_counts": {d: len(v) for d, v in unreadable.items()},
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    os.umask(0o077)
    if len(sys.argv) != 5:
        raise SystemExit("usage: rotation_historical PATTERNS WORK ARCHIVE OUTPUT")
    run(*(Path(x).resolve() for x in sys.argv[1:]))
