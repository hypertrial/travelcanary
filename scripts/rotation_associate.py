"""Tail-blind association and disjoint-position evidence, private outputs only."""

import csv
import os
import sys
from collections import Counter, defaultdict
from functools import lru_cache
from pathlib import Path

from aviation.adsb.source import address
from aviation.archive import ROOT, filehash
from aviation.audit_sources import save
from scripts.rotation_alaska import candidates, checked_hits, parse_trace, read
from scripts.rotation_tracking_proof import FIELDS, certify

ISLAND = {"HNL", "OGG", "ITO", "LIH", "KOA"}


def classify(leg, hits):
    # Select on flight callsign and endpoint proximity before examining the registration.
    wanted = "ASA" + str(int(leg["flight"]))
    hits = [h for h in hits if h["calls"].get(wanted, 0) >= 2 and (h["origin"] or h["destination"])]
    ids = {h["icao"] for h in hits}
    if not ids:
        return {"status": "unresolved"}
    if len(ids) != 1 or len({h["tail"] for h in hits}) != 1:
        return {"status": "ambiguous"}
    ident = hits[0]["icao"]
    reg = hits[0]["tail"]
    try:
        if address(reg) != ident:
            return {"status": "address_conflict"}
    except ValueError:
        return {"status": "unknown_registration"}
    tail = leg["tail"]
    status = (
        "same" if tail == reg else "suffix" if tail.endswith("AS") and reg == tail[:-2] + "HA" else "other"
    )
    return dict(
        status=status,
        icao=ident,
        registration=reg,
        origin=any(h["origin"] for h in hits),
        destination=any(h["destination"] for h in hits),
        sources={h["source"]: h["sha"] for h in hits},
    )


@lru_cache(maxsize=32)
def load_points(path, sha):
    if filehash(path) != sha:
        raise ValueError("Trace changed")
    return parse_trace(path)[1]


def observations(raw, leg, hit, lo, hi):
    return sorted(
        p
        for k, sha in hit["sources"].items()
        for p in load_points(raw / k / (hit["icao"] + ".json.gz"), sha)
        if p[5] == "adsb_icao"
        and lo <= p[0] <= hi
        and p[3] not in ("ground", None)
        and p[4] == "ASA" + str(int(leg["flight"]))
    )


def nearest(a, b):
    best = None
    j = 0
    for p in a:
        if not b:
            break
        while j + 1 < len(b) and abs(b[j + 1][0] - p[0]) < abs(b[j][0] - p[0]):
            j += 1
        q = b[j]
        dt = abs(q[0] - p[0])
        if dt <= 60 and (best is None or dt < best[0]):
            best = (dt, p, q)
    return best


def analyze(raw, match, out):
    legs = {r["leg_id"]: r for r in read(match / "legs.csv")}
    cases = read(match / "cases.csv")
    controls = {r["control_leg"] for r in read(match / "controls.csv")}
    selected = {c[k] for c in cases for k in ("leg_a", "leg_b")}
    hits = defaultdict(list)
    days = {}
    available = set()
    for k, daylegs in candidates(legs.values()).items():
        path = match / f"{k}.json"
        if not path.exists():
            if (raw / k / "receipt.json").exists():
                raise ValueError("missing daily match file " + k)
            continue
        available.update(r["leg_id"] for r in daylegs)
        receipt = raw / k / "receipt.json"
        days[k] = [filehash(receipt), filehash(path)]
        for row in checked_hits(raw / k, daylegs, path):
            hits[row["leg"]].append(row)
    results = {
        k: classify(r, hits[k]) if k in available else {"status": "no_archive"} for k, r in legs.items()
    }
    save(out / "associations.json", results)
    groups = defaultdict(Counter)
    for k, r in legs.items():
        cohort = "case" if k in selected else "control"
        if k not in selected and k not in controls:
            raise ValueError("unassigned leg")
        island = r["Origin"] in ISLAND and r["Dest"] in ISLAND
        groups[cohort + ("_island" if island else "_other")][results[k]["status"]] += 1
    counts = Counter()
    proof = []
    details = []
    for c in cases:
        keys = c["leg_a"], c["leg_b"]
        a, b = [results[k] for k in keys]
        if "icao" not in a or "icao" not in b:
            counts["incomplete"] += 1
            continue
        if a["icao"] == b["icao"]:
            counts["same_address"] += 1
            continue
        counts["distinct"] += 1
        if c["clocks_agree"] != "true":
            continue
        if {a["status"], b["status"]} == {"suffix", "same"}:
            counts["suffix_pair"] += 1
        if all(r["origin"] and r["destination"] for r in [a, b]):
            counts["both_endpoints_each"] += 1
        lo = max(int(legs[k]["takeoff"]) for k in keys)
        hi = min(int(legs[k]["landing"]) for k in keys)
        if hi <= lo:
            raise ValueError("disjoint BTS intervals")
        obs = nearest(*(observations(raw, legs[k], results[k], lo, hi) for k in keys))
        if obs is None:
            continue
        counts["within_60s"] += 1
        dt, p, q = obs
        if abs(p[1] - q[1]) <= 2:
            continue
        counts["separated"] += 1
        if all(r["origin"] and r["destination"] for r in [a, b]):
            counts["separated_both_endpoints"] += 1
        proof.append(
            [c["case_id"], a["icao"], b["icao"], f"{p[0]:.6f}", f"{q[0]:.6f}", p[1], p[2], q[1], q[2]]
        )
        details.append(
            dict(
                case=c, first=a, second=b, first_record=legs[keys[0]], second_record=legs[keys[1]], seconds=dt
            )
        )
    with (out / "observations.csv").open("w") as f:
        writer = csv.writer(f)
        writer.writerow(FIELDS)
        writer.writerows(proof)
    save(out / "witnesses.json", details)
    summary = dict(
        days=sorted(days),
        pairs=len(cases),
        counts=dict(counts),
        unique_legs={k: dict(v) for k, v in groups.items()},
    )
    if proof:
        summary["certified"] = certify(out / "observations.csv", out / "Positions.lean")
    save(out / "summary.json", summary)
    save(
        out / "sources.json",
        dict(
            days=days,
            inputs={p.name: filehash(p) for p in match.glob("*.csv")},
            analysis={
                p.name: filehash(p)
                for p in [
                    Path(__file__),
                    ROOT / "scripts/rotation_alaska.py",
                    ROOT / "scripts/rotation_tracking_proof.py",
                    ROOT / "proofs/Tracking.lean",
                ]
            },
            outputs={p.name: filehash(p) for p in out.iterdir() if p.name != "sources.json"},
        ),
    )
    print(summary)


if __name__ == "__main__":
    os.umask(0o077)
    raw, match, out = [Path(x).resolve() for x in sys.argv[1:]]
    if out.is_relative_to(ROOT):
        raise ValueError("private output required")
    out.mkdir(mode=0o700)
    analyze(raw, match, out)
