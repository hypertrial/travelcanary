"""Descriptive matched-route sensitivity over selected private flight evidence."""

import csv
import json
import os
import sys
from collections import Counter, defaultdict
from pathlib import Path

from aviation.archive import ROOT, filehash
from scripts.rotation_alaska import read

CUTS = ("2026-04-08", "2026-04-15", "2026-04-22", "2026-04-29", "2026-05-06")
BASE = "2026-04-22"
KNOWN = {"same", "suffix", "other"}
HAWAII = {"HNL", "OGG", "ITO", "LIH", "KOA", "JHM", "MKK", "LNY"}


def direction(route):
    a, b = route
    if (a in HAWAII) == (b in HAWAII):
        raise ValueError("route is not Hawaii–mainland")
    return "from_hawaii" if a in HAWAII else "to_hawaii"


def cohorts(flights, provider):
    by_id = {}
    for r in flights:
        if r["leg_id"] in by_id:
            raise ValueError("duplicate flight identity")
        by_id[r["leg_id"]] = r
    seen = set()
    result = {"trace": [], "provider": []}
    for r in flights:
        if r["exclusion"] == "eligible" and r["status"] in KNOWN and r["both_endpoints"] == "True":
            if not r["associated_registration"]:
                raise ValueError("missing trace registration")
            result["trace"].append(
                {**r, "classification": r["status"], "registration": r["associated_registration"]}
            )
    for p in provider:
        leg_id = p["leg_id"]
        if leg_id in seen or leg_id not in by_id:
            raise ValueError("duplicate or unknown provider identity")
        seen.add(leg_id)
        r = by_id[leg_id]
        if r["exclusion"] != "eligible" or p["era"] != ("before" if r["FlightDate"] < BASE else "after"):
            raise ValueError("inconsistent provider flight")
        if p["classification"] in KNOWN:
            if p["candidates"] != "1" or not p["registration"]:
                raise ValueError("inconsistent provider association")
            result["provider"].append(
                {**r, "classification": p["classification"], "registration": p["registration"]}
            )
    return result


def tabulate(rows, cut):
    groups = defaultdict(Counter)
    for r in rows:
        route = (r["Origin"], r["Dest"])
        era = "before" if r["FlightDate"] < cut else "after"
        groups[route, era][r["classification"]] += 1
    matched = {route for route, era in groups if era == "before" and (route, "after") in groups}
    return groups, matched


def measure(groups, routes):
    before_n = after_n = before_suffix = after_suffix = 0
    route_rows = []
    for origin, dest in sorted(routes):
        b, a = groups[(origin, dest), "before"], groups[(origin, dest), "after"]
        bn, an = sum(b.values()), sum(a.values())
        if not bn or not an:
            raise ValueError("route without both periods")
        before_n += bn
        after_n += an
        before_suffix += b["suffix"]
        after_suffix += a["suffix"]
        route_rows.append(
            dict(
                origin=origin,
                destination=dest,
                before_n=bn,
                after_n=an,
                before_suffix=b["suffix"],
                after_suffix=a["suffix"],
                before_rate=b["suffix"] / bn,
                after_rate=a["suffix"] / an,
                difference=a["suffix"] / an - b["suffix"] / bn,
            )
        )
    return dict(
        routes=len(routes),
        before_n=before_n,
        after_n=after_n,
        before_suffix=before_suffix,
        after_suffix=after_suffix,
        before_rate=before_suffix / before_n if before_n else None,
        after_rate=after_suffix / after_n if after_n else None,
        micro_difference=(after_suffix / after_n - before_suffix / before_n)
        if before_n and after_n
        else None,
        equal_route_difference=(sum(x["difference"] for x in route_rows) / len(route_rows))
        if route_rows
        else None,
    ), route_rows


def analyze(data, cut=BASE, drop_field=None, drop_value=None):
    filtered = {
        name: [r for r in rows if drop_field is None or r[drop_field] != drop_value]
        for name, rows in data.items()
    }
    tables = {name: tabulate(rows, cut) for name, rows in filtered.items()}
    common = tables["trace"][1] & tables["provider"][1]
    result = []
    details = []
    for name in ("trace", "provider"):
        groups, paired = tables[name]
        for scope, routes in [("source_paired", paired), ("common_paired", common)]:
            for heading in ("all", "from_hawaii", "to_hawaii"):
                selected = routes if heading == "all" else {r for r in routes if direction(r) == heading}
                stats, rows = measure(groups, selected)
                cohort = [
                    r
                    for r in filtered[name]
                    if heading == "all" or direction((r["Origin"], r["Dest"])) == heading
                ]
                result.append(
                    dict(
                        source=name,
                        scope=scope,
                        direction=heading,
                        cutpoint=cut,
                        drop_field=drop_field or "",
                        drop_value=drop_value or "",
                        cohort_before=sum(r["FlightDate"] < cut for r in cohort),
                        cohort_after=sum(r["FlightDate"] >= cut for r in cohort),
                        removed=sum(
                            heading == "all" or direction((r["Origin"], r["Dest"])) == heading
                            for r in data[name]
                        )
                        - len(cohort),
                        **stats,
                    )
                )
                if heading == "all":
                    for row in rows:
                        row.update(
                            source=name,
                            scope=scope,
                            direction=direction((row["origin"], row["destination"])),
                            cutpoint=cut,
                            drop_field=drop_field or "",
                            drop_value=drop_value or "",
                        )
                    details.extend(rows)
    return result, details


def write_csv(path, rows):
    with path.open("w", newline="") as f:
        if not rows:
            raise ValueError("no results")
        writer = csv.DictWriter(f, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def run(flight_path, provider_path, out):
    flight_path, provider_path, out = (Path(p).resolve() for p in (flight_path, provider_path, out))
    if (
        out.exists()
        or out.is_relative_to(ROOT)
        or any(out.is_relative_to(p.parent) for p in (flight_path, provider_path))
    ):
        raise ValueError("fresh separate private output required")
    flights, provider = read(flight_path), read(provider_path)
    data = cohorts(flights, provider)
    all_rows = [r for rows in data.values() for r in rows]
    scenarios, base_routes = [], []
    for cut in CUTS:
        result, details = analyze(data, cut)
        scenarios.extend(result)
        base_routes.extend(details)
    for field in ("FlightDate", "registration", "tail"):
        for value in sorted({r[field] for r in all_rows if r[field]}):
            result, _ = analyze(data, drop_field=field, drop_value=value)
            scenarios.extend(result)
    out.mkdir(mode=0o700, parents=True)
    write_csv(out / "scenarios.csv", scenarios)
    baseline = [r for r in scenarios if r["cutpoint"] == BASE and not r["drop_field"]]
    extremes = {}
    for name in data:
        for scope in ("source_paired", "common_paired"):
            for field in ("FlightDate", "registration", "tail"):
                rows = [
                    r
                    for r in scenarios
                    if r["source"] == name
                    and r["scope"] == scope
                    and r["drop_field"] == field
                    and r["direction"] == "all"
                    and r["micro_difference"] is not None
                ]
                if rows:
                    low, high = (
                        min(rows, key=lambda x: x["micro_difference"]),
                        max(rows, key=lambda x: x["micro_difference"]),
                    )
                    extremes[f"{name}/{scope}/{field}"] = {"minimum": low, "maximum": high}
    # Route shares explicitly expose changes in route mix; each denominator is the
    # total matched-cohort count in that source, scope, period, and cutpoint.
    denominators = {
        (r["source"], r["scope"], r["cutpoint"]): r
        for r in [r for r in baseline if r["direction"] == "all"]
        + [r for r in scenarios if not r["drop_field"] and r["cutpoint"] != BASE and r["direction"] == "all"]
    }
    for r in base_routes:
        d = denominators[r["source"], r["scope"], r["cutpoint"]]
        r["before_mix_share"] = r["before_n"] / d["before_n"]
        r["after_mix_share"] = r["after_n"] / d["after_n"]
    write_csv(out / "routes.csv", base_routes)
    summary = dict(
        inputs={
            "flights_sha256": filehash(flight_path),
            "provider_sha256": filehash(provider_path),
            "code_sha256": filehash(Path(__file__)),
        },
        input_counts={
            "flight_rows": len(flights),
            "eligible_flight_rows": sum(r["exclusion"] == "eligible" for r in flights),
            "provider_rows": len(provider),
            "cohort_rows": {k: len(v) for k, v in data.items()},
        },
        baseline=baseline,
        omission_extrema=extremes,
        limitations=[
            "Descriptive selected-evidence associations, not prevalence, causation, or strict acceptance.",
            "Retained trace selections are incomplete; provider sample covers first-of-month records and omits unmatched flights.",
            "Trace and provider may share broadcast sources. Both-endpoint and provider associations are provisional.",
            "Routes are directed; source-paired and common-paired route sets are recomputed for each omission and cutpoint.",
            "Micro differences use flight-weighted cohort proportions; equal-route differences weight each matched directed route equally.",
            "Aircraft omission uses associated registration or reported tail as distinct proxies, not verified aircraft identity.",
            "Placebo cutpoints retain the entire January–October sample, so period lengths and route composition differ.",
        ],
    )
    (out / "summary.json").write_text(json.dumps(summary, indent=2, sort_keys=True) + "\n")
    print(
        json.dumps(
            {"baseline": baseline, "scenarios": len(scenarios), "route_rows": len(base_routes)}, indent=2
        )
    )


if __name__ == "__main__":
    os.umask(0o077)
    run(*sys.argv[1:])
