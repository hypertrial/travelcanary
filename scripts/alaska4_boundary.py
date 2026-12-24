"""Reconcile April local flights requiring May 1 UTC, without altering April pins."""

import argparse
import gzip
import json
import math
import os
import re
import shutil
import tempfile
import threading
from bisect import bisect_left, bisect_right
from collections import Counter
from pathlib import Path

from aviation.adsb.archive import parts_for
from aviation.archive import ROOT, filehash
from scripts import alaska_april, alaska_proof
from scripts.alaska_collect import AIRPORTS, CATALOG, DAYS, candidates, choose, plan, read, scan_day, transfer
from scripts.alaska_identity import unique
from scripts.alaska_study import assess, compare_sql, save, signals, table
from scripts.mainland_release import load, require
from scripts.mainland_rescan import inspect_parts
from scripts.rotation_raw import extract_day

MAY = "0501"
AUDIT = "8a738ff0275aaa2901126dbc09aedeaeb22545ae5d815eddcabe94531224f90d"
TAG = "v2026.05.01-planes-readsb-staging-0"


def edition(data):
    catalog = data / "rotation-extra/releases8.json"
    require(filehash(catalog) == CATALOG, "changed catalog")
    r = choose(load(catalog), MAY)
    require(r["tag_name"] == TAG and len(r["assets"]) == 2, "wrong May edition")
    return r


def acquire(data, base):
    r = edition(data)
    folder = base / "2026-03-10" / MAY
    require(folder.resolve() == folder, "unsafe source")
    folder.mkdir(parents=True, exist_ok=True)
    meta = folder / "release.json"
    if not meta.exists():
        with meta.open("x") as f:
            json.dump(r, f, sort_keys=True, indent=2)
    require(load(meta) == r, "edition mismatch")
    for i, a in enumerate(sorted(r["assets"], key=lambda a: a["name"])):
        transfer(folder, TAG, a, i, False)


def independent(folder, legs, coords):
    """Reconstruct every hit without the original scanner's proximity prefilter."""
    rows = []
    tails = {leg["tail"] for leg in legs}
    for p in sorted(folder.glob("*.json.gz")):
        with gzip.open(p) as f:
            decoded = f.read(128 * 1024**2 + 1)
        require(len(decoded) <= 128 * 1024**2, "oversized selected trace")
        obj = json.loads(decoded)
        if b"ASA" not in decoded and b"HAL" not in decoded:
            continue
        if obj.get("r", "") not in tails and not any(
            v[1] is not None
            and v[2] is not None
            and ((v[8] or {}).get("flight") or "").strip().startswith(("ASA", "HAL"))
            for v in obj["trace"]
        ):
            continue
        require(p.name == obj["icao"] + ".json.gz", "trace id")
        points = sorted(
            (
                (obj["timestamp"] + v[0], v)
                for v in obj["trace"]
                if v[1] is not None and v[2] is not None and v[3] not in ("ground", None)
            ),
            key=lambda x: x[0],
        )
        times = [t for t, _ in points]
        for leg in legs:
            start, end = int(leg["takeoff"]), int(leg["landing"])
            window = points[bisect_left(times, start - 90) : bisect_right(times, end + 90)]
            if len(window) < 3:
                continue

            def near(time, code, window=window):
                a, b = map(math.radians, coords[code])
                for t, v in window:
                    if abs(t - time) > 180:
                        continue
                    c, d = map(math.radians, v[1:3])
                    cosine = math.sin(a) * math.sin(c) + math.cos(a) * math.cos(c) * math.cos(b - d)
                    if cosine >= math.cos(15 / 6371):
                        return True
                return False

            origin, destination = near(start, leg["Origin"]), near(end, leg["Dest"])
            if not (origin or destination):
                continue
            calls = Counter()
            for _, v in window:
                call = ((v[8] or {}).get("flight") or "").strip()
                if call:
                    calls[re.sub(r"^([A-Z]{3})0+(?=[0-9])", r"\1", call)] += 1
            n = str(int(leg["flight"]))
            rows.append(
                dict(
                    leg=leg["leg_id"],
                    tail=obj.get("r", ""),
                    icao=obj["icao"],
                    source=MAY,
                    sha=filehash(p),
                    origin=origin,
                    destination=destination,
                    calls=dict(calls),
                    exact=calls["ASA" + n] + calls["HAL" + n] >= 2,
                    positions=len(window),
                )
            )
    return rows


def compare_hits(left, right):
    def keyed(rows):
        index = {(r["leg"], r["icao"]): r for r in rows}
        require(len(index) == len(rows), "duplicate hit")
        return index

    require(keyed(left) == keyed(right), "independent route disagreement")


def audit(data):
    p = data / "alaska-v2/audit-30/complete.json"
    require(filehash(p) == AUDIT, "changed audit")
    a = load(p)
    old = data / "alaska-v3/expanded-05/expanded"
    require(filehash(old / "manifest.json") == a["reassessment"]["expanded"], "April manifest")
    for name, h in load(old / "manifest.json")["files"].items():
        require(filehash(old / name) == h, "changed April evidence")
    return old, a["days"]


def reconcile(before, after, original, current):
    require(before.keys() == after.keys(), "population drift")
    require(original.keys() <= current.keys(), "lost screened leg")
    for k, row in original.items():
        require(row == current[k], "changed earlier association")
    rows = []
    for k, r in before.items():
        if MAY not in r["utc_days_required"].split(","):
            require(r == after[k], "unrelated flight changed")
            continue
        new = after[k]
        require(
            not new["utc_days_incomplete_or_missing"] and r["utc_days_incomplete_or_missing"] == MAY,
            "coverage mismatch",
        )
        rows.append(
            dict(
                leg_id=k,
                prior=r["status"],
                now=new["status"],
                origin=new["origin_endpoint"],
                destination=new["destination_endpoint"],
                label=current.get(k, {}).get("label", "outside screen"),
                tracked=new["associated_registration"],
                icao=new["associated_icao"],
            )
        )
    require(current.keys() - original.keys() <= {r["leg_id"] for r in rows}, "unrelated addition")
    return rows


def run(data, out):
    base = data / "alaska-v4/may"
    old, reports = audit(data)
    needed = plan(data)
    r = edition(data)
    folder = base / "2026-03-10" / MAY
    require(folder.resolve() == folder and load(folder / "release.json") == r, "May metadata")
    parts, _ = parts_for(folder, MAY, True)
    require([p.name for p in parts] == [TAG + ".tar.aa", TAG + ".tar.ab"], "part order")
    for p, a in zip(parts, sorted(r["assets"], key=lambda a: a["name"]), strict=True):
        require(
            not p.is_symlink() and p.stat().st_size == a["size"] and "sha256:" + filehash(p) == a["digest"],
            "May hash",
        )
    out.mkdir(parents=True, exist_ok=False)
    for name in ("raw", "routes", "rescans"):
        (out / name).mkdir()
    extract_day(base, out / "raw", MAY, set(), [0], threading.Lock())
    raw = out / "raw" / MAY
    receipt = load(raw / "receipt.json")
    require(receipt["source_parts"] == {a["name"]: a["digest"] for a in r["assets"]}, "source mismatch")
    res = inspect_parts(parts, receipt)
    require(res["complete"] and not receipt["unreadable"], "archive gaps")
    res.update(day=MAY, tag=TAG, receipt=filehash(raw / "receipt.json"))
    save(out / "rescans/0501.json", res)
    airports = data / "rotations-v1/airports.csv"
    require(filehash(airports) == AIRPORTS, "airport drift")
    coords = {r["iata"]: (float(r["lat"]), float(r["lon"])) for r in read(airports) if r["iata"]}
    coords["PBI"] = coords["DJT"]
    legs = candidates(read(data / "mainland-v1/routes/legs.csv"))[MAY]
    scan_day(raw, legs, coords, out / "routes")
    hits = independent(raw, legs, coords)
    save(out / "independent.json", hits)
    compare_hits(load(out / "routes/0501.json")["rows"], hits)
    with tempfile.TemporaryDirectory(dir=out) as tmp:
        overlay = Path(tmp)
        for k in [*needed, MAY]:
            src = out if k == MAY else data / "alaska-v2/supplement"
            for rel in (f"raw/{k}/receipt.json", f"routes/{k}.json", f"rescans/{k}.json"):
                (overlay / rel).parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(src / rel, overlay / rel)
        result = alaska_april.run(data, out / "april", overlay)
    require(
        not result["source"]["error_counts"]
        and result["source"]["sha256"] == load(old / "april/summary.json")["source"]["sha256"],
        "BTS disagreement",
    )
    full = set(result["utc_coverage"]["complete_days"])
    require(full == set(DAYS) | {MAY}, "missing UTC day")
    for row in read(out / "april/utc-days.csv"):
        k = row["utc_day"]
        if k != MAY:
            for field, key in [("index", "route"), ("receipt", "receipt"), ("rescan", "rescan")]:
                require(row[field + "_sha256"] == reports[k][key], "April evidence drift")
    flights = out / "april/flights.csv"
    ids = unique(read(old / "identity/identities.csv"), "leg_id")
    counts, ev = assess(read(flights), ids, full)
    compare_sql(flights, counts)
    table(out / "screened.csv", ev)

    def keys(p):
        return unique(read(p), "leg_id")

    rows = reconcile(
        keys(old / "april/flights.csv"), keys(flights), keys(old / "screened.csv"), keys(out / "screened.csv")
    )
    require(len(rows) == 68, "boundary count")
    table(out / "boundary.csv", rows)
    summary = dict(
        release="withheld",
        prior=filehash(old / "manifest.json"),
        archive=res,
        screened=len(ev),
        boundary=Counter(r["label"] for r in rows),
        statuses=Counter(r["now"] for r in rows),
        labels=Counter(r["label"] for r in ev),
    )
    for name in ("conditional", "assignment"):
        p = out / (name + ".json")
        save(p, dict(groups=load(old / "summary.json")["groups"], **signals(ev, name == "assignment")))
        summary[name] = alaska_proof.certify(p, out / name)["possible_transition_days"]
    save(out / "summary.json", summary)
    save(
        out / "manifest.json",
        dict(
            files={str(p.relative_to(out)): filehash(p) for p in out.rglob("*") if p.is_file()},
            audit=AUDIT,
            airports=AIRPORTS,
            catalog=CATALOG,
            parts=receipt["source_parts"],
            code=filehash(Path(__file__)),
        ),
    )
    print(summary)


if __name__ == "__main__":
    os.umask(0o077)
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("data", type=Path)
    parser.add_argument("out", type=Path)
    parser.add_argument("--fetch", action="store_true")
    args = parser.parse_args()
    data, out = args.data.resolve(), args.out.resolve()
    require(
        not data.is_relative_to(ROOT) and not out.is_relative_to(ROOT) and not out.exists(),
        "fresh private output",
    )
    if args.fetch:
        acquire(data, data / "alaska-v4/may")
    run(data, out)
