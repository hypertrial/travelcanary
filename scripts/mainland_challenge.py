"""Private challenge of retained Alaska witnesses; not an original-archive census."""

import csv
import json
import os
import random
import sys
from bisect import bisect_left, bisect_right
from collections import Counter, defaultdict
from datetime import date, timedelta
from functools import lru_cache
from pathlib import Path

from aviation.archive import ROOT, filehash
from scripts.rotation_alaska import assess, candidates, checked_hits, parse_trace, read
from scripts.rotation_associate import classify
from scripts.rotation_replay import check_point

SEED = 20261223


def perturb(leg, kind, wrong):
    row = dict(leg)
    if kind == "wrong_callsign":
        row["flight"] = wrong
    elif kind.startswith("shift_"):
        shift = int(kind[6:])
        row["takeoff"] = str(int(row["takeoff"]) + shift)
        row["landing"] = str(int(row["landing"]) + shift)
    return row


def endpoint_classify(leg, hits, mode):
    result = classify(leg, hits)
    if "icao" not in result:
        return result
    if mode == "both" and not (result["origin"] and result["destination"]):
        return {"status": "unresolved"}
    if mode == "origin" and not result["origin"]:
        return {"status": "unresolved"}
    if mode == "destination" and not result["destination"]:
        return {"status": "unresolved"}
    return result


def service_comparisons(leg, service_index):
    comparisons = service_index[leg["FlightDate"], leg["Origin"], leg["Dest"], str(int(leg["flight"]))]
    return [
        {
            "leg_id": r["leg_id"],
            "takeoff_delta_seconds": int(r["takeoff"]) - int(leg["takeoff"]),
            "landing_delta_seconds": int(r["landing"]) - int(leg["landing"]),
        }
        for r in comparisons
    ]


def write_csv(path, rows, fields):
    with path.open("w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)


def load_inventory(folder, points):
    if not (folder / "receipt.json").exists():
        return None
    receipt = json.loads((folder / "receipt.json").read_text())
    selected = receipt["selected"]
    expected = {r["icao"]: r["sha256"] for r in selected}
    if (
        len(expected) != len(selected)
        or receipt["day"] != folder.name
        or {p.name.split(".")[0] for p in folder.glob("*.json.gz")} != set(expected)
    ):
        raise ValueError("retained trace coverage")
    records = []
    for ident, sha in expected.items():
        ps = sorted(points(folder.name, ident, sha), key=lambda p: p[0])
        registration = parse_trace(folder / (ident + ".json.gz"))[0]
        calls = defaultdict(list)
        for point in ps:
            if point[3] not in ("ground", None) and point[4].startswith("ASA"):
                calls[point[4]].append(point[0])
        records.append((ident, sha, registration, ps, [p[0] for p in ps], calls))
    if len(records) != len(expected) or {r[0] for r in records} != set(expected):
        raise ValueError("retained inventory coverage")
    return records


def run(base, airports, out):
    if out.exists() or out.resolve().is_relative_to(ROOT):
        raise ValueError("new private output required")
    match, raw, evidence = (base / x for x in ("match", "raw", "evidence"))
    legs = {r["leg_id"]: r for r in read(match / "legs.csv")}
    controls = read(match / "controls.csv")
    cases = {r["case_id"]: r for r in read(match / "cases.csv")}
    witnesses = json.loads((evidence / "witnesses.json").read_text())
    observations = {r["case_id"]: r for r in read(evidence / "observations.csv")}
    if len(witnesses) != len(observations) or len({w["case"]["case_id"] for w in witnesses}) != len(
        witnesses
    ):
        raise ValueError("witness coverage")
    coords = {r["iata"]: (float(r["lat"]), float(r["lon"])) for r in read(airports) if r["iata"]}
    coords["PBI"] = coords["DJT"]
    hits = defaultdict(list)
    available = set()
    for day, daylegs in candidates(legs.values()).items():
        path = match / (day + ".json")
        if path.exists():
            available.update(r["leg_id"] for r in daylegs)
            for h in checked_hits(raw / day, daylegs, path):
                hits[h["leg"]].append(h)
        elif (raw / day / "receipt.json").exists():
            raise ValueError("missing daily match file " + day)
    associations = {
        k: classify(r, hits[k]) if k in available else {"status": "no_archive"} for k, r in legs.items()
    }
    expected = json.loads((evidence / "associations.json").read_text())
    if associations != expected:
        raise ValueError("association replay differs")

    @lru_cache(maxsize=128)
    def points(day, ident, sha):
        path = raw / day / (ident + ".json.gz")
        if path.is_symlink() or filehash(path) != sha:
            raise ValueError("changed retained trace")
        return parse_trace(path)[1]

    @lru_cache(maxsize=8)
    def inventory(day):
        return load_inventory(raw / day, points)

    ledger = []
    for w in witnesses:
        case = w["case"]
        cid = case["case_id"]
        row = observations[cid]
        if cases[cid] != case or case["clocks_agree"] != "true":
            raise ValueError("case changed")
        records = [w["first_record"], w["second_record"]]
        sides = [w["first"], w["second"]]
        if [r["leg_id"] for r in records] != [case["leg_a"], case["leg_b"]] or any(
            legs[r["leg_id"]] != r for r in records
        ):
            raise ValueError("leg changed")
        if any(associations[r["leg_id"]] != h for r, h in zip(records, sides, strict=True)):
            raise ValueError("association changed")
        lo = max(int(r["takeoff"]) for r in records)
        hi = min(int(r["landing"]) for r in records)
        if (
            hi <= lo
            or hi - lo != int(case["shared_minutes"]) * 60
            or records[0]["tail"] != records[1]["tail"]
        ):
            raise ValueError("interval or reported tail changed")
        for suffix, record, hit in zip(("a", "b"), records, sides, strict=True):
            if row["icao_" + suffix] != hit["icao"] or not lo <= float(row["time_" + suffix]) <= hi:
                raise ValueError("observation identity or time")
            found = False
            for day, sha in hit["sources"].items():
                points(day, hit["icao"], sha)
                data = (raw / day / (hit["icao"] + ".json.gz")).read_bytes()
                try:
                    check_point(
                        data,
                        hit["icao"],
                        hit["registration"],
                        record["flight"],
                        row["time_" + suffix],
                        row["lat_" + suffix],
                        row["lon_" + suffix],
                    )
                    found = True
                except ValueError as exc:
                    if str(exc) != "position/callsign not found in original member":
                        raise
            if not found:
                raise ValueError("missing observation")
        delta = abs(float(row["time_a"]) - float(row["time_b"]))
        lat_delta = abs(float(row["lat_a"]) - float(row["lat_b"]))
        if row["icao_a"] == row["icao_b"] or delta > 60 or lat_delta <= 2:
            raise ValueError("separation")
        ledger.append(
            {
                "case_id": cid,
                "leg_a": case["leg_a"],
                "leg_b": case["leg_b"],
                "icao_a": row["icao_a"],
                "icao_b": row["icao_b"],
                "sources_a": json.dumps(sides[0]["sources"], sort_keys=True),
                "sources_b": json.dumps(sides[1]["sources"], sort_keys=True),
                "time_delta_seconds": delta,
                "latitude_delta_degrees": lat_delta,
                "both_endpoints_a": sides[0]["origin"] and sides[0]["destination"],
                "both_endpoints_b": sides[1]["origin"] and sides[1]["destination"],
                "result": "passed_retained_evidence",
                "uncertainty": "retained selection; no independent label or full archive completeness",
            }
        )
    rng = random.Random(SEED)
    pool = defaultdict(set)
    route_pool = defaultdict(set)
    route_dates = defaultdict(set)
    service_index = defaultdict(list)
    for leg in legs.values():
        pool[leg["FlightDate"]].add(leg["flight"])
        route_pool[leg["FlightDate"], leg["Origin"], leg["Dest"]].add(leg["flight"])
        route_dates[leg["Origin"], leg["Dest"]].add(leg["FlightDate"])
        service_index[leg["FlightDate"], leg["Origin"], leg["Dest"], str(int(leg["flight"]))].append(leg)
    challenge = []
    requests = []
    by_day = defaultdict(list)
    certificate_legs = sorted(
        {w[k]["leg_id"] for w in witnesses for k in ("first_record", "second_record")},
        key=lambda k: (legs[k]["FlightDate"], k),
    )
    for leg_id in certificate_legs:
        leg = legs[leg_id]
        choices = sorted(x for x in pool[leg["FlightDate"]] if x != leg["flight"] and x.isdigit())
        if not choices:
            raise ValueError("no plausible wrong callsign")
        route_choices = sorted(
            x
            for x in route_pool[leg["FlightDate"], leg["Origin"], leg["Dest"]]
            if x != leg["flight"] and x.isdigit()
        )
        wrong = rng.choice(route_choices or choices)
        wrong_scope = "same_route_same_date" if route_choices else "same_date_fallback"
        dates = sorted(x for x in route_dates[leg["Origin"], leg["Dest"]] if x != leg["FlightDate"])
        swap_date = (
            min(
                dates,
                key=lambda x: (abs((date.fromisoformat(x) - date.fromisoformat(leg["FlightDate"])).days), x),
            )
            if dates
            else ""
        )
        for kind in (
            "wrong_callsign",
            "shift_-86400",
            "shift_86400",
            "shift_-3600",
            "shift_3600",
            "swapped_service_date",
        ):
            mutated = perturb(leg, kind, wrong)
            if kind == "swapped_service_date" and swap_date:
                seconds = (date.fromisoformat(swap_date) - date.fromisoformat(leg["FlightDate"])).days * 86400
                mutated = perturb(leg, "shift_" + str(seconds), wrong)
                mutated["FlightDate"] = swap_date
            if kind.startswith("shift_"):
                seconds = int(kind[6:])
                if abs(seconds) >= 86400:
                    mutated["FlightDate"] = str(
                        date.fromisoformat(leg["FlightDate"]) + timedelta(days=seconds // 86400)
                    )
            days = list(candidates([mutated])) if kind != "swapped_service_date" or swap_date else []
            request = {
                "leg": mutated,
                "hits": [],
                "missing": [],
                "covered": False,
                "row": {
                    "leg_id": leg_id,
                    "kind": kind,
                    "wrong_flight": wrong if kind == "wrong_callsign" else "",
                    "status": "no_comparison_date" if not days else "no_archive",
                    "both_endpoint_status": "no_comparison_date" if not days else "no_archive",
                    "bts_comparisons": "",
                    "scope": "all retained traces on available candidate days",
                    "missing_days": "",
                    "wrong_scope": wrong_scope if kind == "wrong_callsign" else "",
                    "swap_date": swap_date if kind == "swapped_service_date" else "",
                    "label": "unlabeled perturbation",
                },
            }
            requests.append(request)
            for day in days:
                by_day[day].append(request)
        for mode in ("origin", "destination", "both"):
            result = endpoint_classify(leg, hits[leg_id], mode)
            challenge.append(
                {
                    "leg_id": leg_id,
                    "kind": "endpoint_" + mode,
                    "wrong_flight": "",
                    "status": result["status"],
                    "both_endpoint_status": "",
                    "bts_comparisons": "",
                    "scope": "retained candidate index",
                    "missing_days": "",
                    "wrong_scope": "",
                    "swap_date": "",
                    "label": "sensitivity, not independent truth",
                }
            )
    for day, day_requests in sorted(by_day.items()):
        records = inventory(day)
        for request in day_requests:
            if records is None:
                request["missing"].append(day)
                continue
            request["covered"] = True
            mutated = request["leg"]
            start, end = int(mutated["takeoff"]), int(mutated["landing"])
            wanted = "ASA" + str(int(mutated["flight"]))
            for ident, sha, registration, ps, times, calls in records:
                call_times = calls.get(wanted, [])
                if bisect_right(call_times, end + 90) - bisect_left(call_times, start - 90) < 2:
                    continue
                subset = ps[bisect_left(times, start - 90) : bisect_right(times, end + 90)]
                result = assess(subset, mutated, coords)
                if result:
                    request["hits"].append(
                        {"icao": ident, "tail": registration, "source": day, "sha": sha, **result}
                    )
    retained_hits = []
    for request in requests:
        row = request["row"]
        row["missing_days"] = ",".join(sorted(request["missing"]))
        if request["covered"]:
            result = classify(request["leg"], request["hits"])
            row["status"] = result["status"]
            row["both_endpoint_status"] = endpoint_classify(request["leg"], request["hits"], "both")["status"]
            if "icao" in result:
                retained_hits.append(
                    {
                        "leg_id": row["leg_id"],
                        "kind": row["kind"],
                        "mutated_leg": request["leg"],
                        "association": result,
                        "hits": request["hits"],
                    }
                )
        leg = request["leg"]
        row["bts_comparisons"] = json.dumps(service_comparisons(leg, service_index), sort_keys=True)
        challenge.append(row)
    control_rows = []
    for c in controls:
        leg_id = c["control_leg"]
        a = associations[leg_id]
        status = a["status"]
        group = (
            "unavailable"
            if status == "no_archive"
            else "unmatched"
            if status == "unresolved"
            else "ambiguous"
            if status in ("ambiguous", "address_conflict", "unknown_registration")
            else "accepted"
        )
        control_rows.append(
            {
                "case_leg": c["case_leg"],
                "control_leg": leg_id,
                "stratum": group,
                "status": status,
                "label": "ordinary comparison; not independently verified negative",
            }
        )
    out.mkdir(mode=0o700, parents=True)
    write_csv(out / "certificates.csv", ledger, list(ledger[0]))
    write_csv(out / "perturbations.csv", challenge, list(challenge[0]))
    write_csv(out / "controls.csv", control_rows, list(control_rows[0]))
    (out / "perturbation_hits.json").write_text(json.dumps(retained_hits, indent=2, sort_keys=True) + "\n")
    summary = {
        "seed": SEED,
        "certificates_checked": len(ledger),
        "certificate_legs": len(certificate_legs),
        "control_strata": dict(Counter(r["stratum"] for r in control_rows)),
        "perturbation_counts": {
            kind: dict(Counter(r["status"] for r in challenge if r["kind"] == kind))
            for kind in sorted({r["kind"] for r in challenge})
        },
        "both_endpoint_counts": {
            kind: dict(Counter(r["both_endpoint_status"] for r in challenge if r["kind"] == kind))
            for kind in sorted({r["kind"] for r in challenge if not r["kind"].startswith("endpoint_")})
        },
        "input_sha256": {
            str(p.relative_to(base)): filehash(p)
            for p in (
                evidence / "witnesses.json",
                evidence / "observations.csv",
                evidence / "associations.json",
                match / "legs.csv",
                match / "cases.csv",
                match / "controls.csv",
            )
        },
        "airport_sha256": filehash(airports),
        "script_sha256": filehash(Path(__file__)),
        "limitations": [
            "Retained traces and candidate index are selected, not a complete archive search.",
            "Perturbations are unlabeled decoys, not true negatives; ordinary controls are not independently labeled.",
            "BTS source replay and complete archive verification are separate operations.",
            "These checks do not establish uniqueness or physical aircraft identity.",
            "BTS comparisons cover only retained selected legs; matching service records are not operational truth labels.",
        ],
    }
    (out / "summary.json").write_text(json.dumps(summary, indent=2, sort_keys=True) + "\n")
    (out / "run.log").write_text(
        "Retained-evidence challenge completed; see summary.json for scope and limitations.\n"
    )
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    os.umask(0o077)
    if len(sys.argv) != 4:
        raise SystemExit("usage: mainland_challenge.py EXTENDED AIRPORTS PRIVATE_OUTPUT")
    run(*(Path(x).resolve() for x in sys.argv[1:]))
