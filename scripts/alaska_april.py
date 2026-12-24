"""Private, exploratory April mainland transition audit; no network access."""

import argparse
import csv
import io
import json
import os
import zipfile
from collections import Counter, defaultdict
from datetime import date, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

from aviation.archive import ROOT, filehash
from scripts.mainland_original import compare, digest, region
from scripts.mainland_rescan import checked_rescan
from scripts.rotation_alaska import candidates, checked_hits, read
from scripts.rotation_associate import classify


def write_csv(path, rows, fields):
    with path.open("w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)


def transition(rows):
    """Feasible common local-date cutoffs conditional on both-endpoint labels."""
    labels = [
        (r["FlightDate"], r["status"] == "suffix")
        for r in rows
        if not r["utc_days_incomplete_or_missing"]
        and r["both_endpoints"]
        and r["status"] in {"suffix", "same", "other"}
    ]
    days = [(date(2026, 4, 1) + timedelta(days=i)).isoformat() for i in range(31)]

    def feasible(before):
        return [d for d in days if all(suffix == (day < d if before else day >= d) for day, suffix in labels)]

    suffix_first, suffix_last = feasible(True), feasible(False)
    return {
        "observed_suffix": sum(s for _, s in labels),
        "observed_non_suffix": sum(not s for _, s in labels),
        "suffix_before_cutoffs": suffix_first,
        "suffix_after_cutoffs": suffix_last,
        "no_change_suffix_feasible": all(s for _, s in labels),
        "no_change_non_suffix_feasible": all(not s for _, s in labels),
        "single_change_evaluated": bool(labels),
    }


def audit_source(data, population, zones):
    path = data / "frozen-20261220/2026-04.zip"
    meta = json.loads(path.with_suffix(".zip.json").read_text())
    sha = digest(path)
    if sha != meta["sha"]:
        raise ValueError("changed April BTS source")
    legs = {r["leg_id"]: r for r in population}
    expected, checked, errors = set(), set(), []
    with zipfile.ZipFile(path) as archive:
        members = [x for x in archive.infolist() if x.filename.lower().endswith(".csv") and not x.is_dir()]
        if len(members) != 1:
            raise ValueError("unexpected source CSV")
        with (
            archive.open(members[0]) as binary,
            io.TextIOWrapper(binary, encoding="utf-8-sig", newline="") as stream,
        ):
            reader = csv.DictReader(stream)
            if len(set(reader.fieldnames or [])) != len(reader.fieldnames or []):
                raise ValueError("duplicate source headers")
            for i, row in enumerate(reader, 2):
                key = f"2026-04_{i}"
                if row["Reporting_Airline"] == "AS" and {
                    region(row["OriginState"]),
                    region(row["DestState"]),
                } == {"HI", "mainland"}:
                    expected.add(key)
                if key in legs:
                    checked.add(key)
                    errors.extend({"leg_id": key, "error": e} for e in compare(row, legs[key], zones))
    for difference, error in (
        (expected - legs.keys(), "missing_from_population"),
        (legs.keys() - expected, "outside_BTS_state_frame"),
        (legs.keys() - checked, "missing_source_row"),
    ):
        errors.extend({"leg_id": k, "error": error} for k in sorted(difference))
    return {
        "sha256": sha,
        "url": meta["url"],
        "source_frame_rows": len(expected),
        "population_rows": len(legs),
        "checked_rows": len(checked),
        "error_counts": dict(Counter(e["error"] for e in errors)),
    }, errors


def run(data, out, supplement=None):
    data, out = Path(data).resolve(), Path(out).resolve()
    supplement = Path(supplement).resolve() if supplement else None
    if (
        data.is_relative_to(ROOT)
        or out.is_relative_to(ROOT)
        or out == data
        or data.is_relative_to(out)
        or out.exists()
    ):
        raise ValueError("fresh private output required")
    base = data / "mainland-v1"
    population_path, flights_path, legs_path = (
        base / "routes" / n for n in ("population.csv", "flights.csv", "legs.csv")
    )
    population, old, legs = read(population_path), read(flights_path), read(legs_path)
    if len({r["leg_id"] for r in population}) != len(population) or len({r["leg_id"] for r in old}) != len(
        old
    ):
        raise ValueError("duplicate population or flight identity")
    if {r["leg_id"] for r in population} != {r["leg_id"] for r in old}:
        raise ValueError("flight and population frames differ")
    april = [r for r in population if r["period"] == "2026-04"]
    if not april or any(not r["FlightDate"].startswith("2026-04-") for r in april):
        raise ValueError("invalid April population")
    eligible = [r for r in population if r["exclusion"] == "eligible"]
    if {r["leg_id"] for r in legs} != {r["leg_id"] for r in eligible} or len(legs) != len(eligible):
        raise ValueError("eligible frame differs")
    airports_path = data / "rotations-v1/airports.csv"
    airports = {r["iata"]: r for r in read(airports_path) if r["iata"]}
    airports["PBI"] = airports["DJT"]
    zones = {k: ZoneInfo(v["tz"]) for k, v in airports.items() if v["tz"]}
    source, errors = audit_source(data, april, zones)
    prior = {r["leg_id"]: r for r in old}
    if any(any(prior[r["leg_id"]].get(k) != v for k, v in r.items()) for r in population):
        raise ValueError("population and flight records differ")
    population_by_id = {r["leg_id"]: r for r in population}
    if any(any(population_by_id[r["leg_id"]].get(k) != v for k, v in r.items()) for r in legs):
        raise ValueError("eligible records differ from population")
    daylegs = candidates(legs)
    hits, available, complete_days, day_info = defaultdict(list), defaultdict(set), set(), []
    # Include each relevant UTC day even when no archive was retained.
    needed = sorted({k for k, group in daylegs.items() if any(r["period"] == "2026-04" for r in group)})
    april_ids = {r["leg_id"] for r in april}
    for day in needed:
        choices = []
        if supplement:
            choices.append(
                (
                    "supplement",
                    supplement / "raw" / day,
                    supplement / "routes" / f"{day}.json",
                    supplement / "rescans" / f"{day}.json",
                )
            )
        choices.append(
            (
                "mainland-v1",
                data / "rotation-extended/raw" / day,
                base / "routes" / f"{day}.json",
                base / "rescans" / f"{day}.json",
            )
        )
        selected = None
        for name, raw, index, rescan in choices:
            receipt = raw / "receipt.json"
            present = [receipt.exists(), index.exists(), rescan.exists()]
            if name == "supplement" and any(present) and not all(present):
                raise ValueError(f"incomplete supplemental evidence: {day}")
            if not all(present[:2]):
                continue
            receipt_data = json.loads(receipt.read_bytes())
            record = (
                checked_rescan(rescan, day, receipt_data, filehash(receipt))
                if rescan.exists()
                else {"complete": False, "gaps": []}
            )
            entry = (name, raw, index, rescan, receipt, record)
            if selected is None or (record["complete"] and not selected[-1]["complete"]):
                selected = entry
            if record["complete"]:
                break
        if selected is None:
            day_info.append(
                {
                    "utc_day": day,
                    "edition": "",
                    "april_candidate_hits": "",
                    "april_candidate_legs": "",
                    "complete": "",
                    "gaps": "",
                    "receipt_sha256": "",
                    "index_sha256": "",
                    "rescan_sha256": "",
                }
            )
            continue
        name, raw, index, rescan, receipt, record = selected
        day_hits = checked_hits(raw, daylegs[day], index)
        for hit in day_hits:
            hits[hit["leg"]].append(hit)
        april_hits = [h for h in day_hits if h["leg"] in april_ids]
        for leg in daylegs[day]:
            available[leg["leg_id"]].add(day)
        if record["complete"]:
            complete_days.add(day)
        day_info.append(
            {
                "utc_day": day,
                "edition": name,
                "april_candidate_hits": len(april_hits),
                "april_candidate_legs": len({h["leg"] for h in april_hits}),
                "complete": record["complete"],
                "gaps": len(record["gaps"]) if rescan.exists() else "unknown",
                "receipt_sha256": filehash(receipt),
                "index_sha256": filehash(index),
                "rescan_sha256": filehash(rescan) if rescan.exists() else "",
            }
        )
    controls = {r["control_leg"] for r in read(data / "rotation-extended/match/controls.csv")}
    rows = []
    needed_by_leg = defaultdict(set)
    for day, group in daylegs.items():
        for leg in group:
            if leg["leg_id"] in april_ids:
                needed_by_leg[leg["leg_id"]].add(day)
    for r in april:
        key = r["leg_id"]
        result = (
            {"status": "excluded"}
            if r["exclusion"] != "eligible"
            else classify(r, hits[key])
            if available[key]
            else {"status": "no_archive"}
        )
        required = needed_by_leg[key]
        row = dict(
            r,
            status=result["status"],
            both_endpoints=bool(result.get("origin") and result.get("destination")),
            origin_endpoint=bool(result.get("origin")),
            destination_endpoint=bool(result.get("destination")),
            associated_registration=result.get("registration", ""),
            associated_icao=result.get("icao", ""),
            utc_days_required=",".join(sorted(required)),
            utc_days_available=",".join(sorted(available[key])),
            utc_days_incomplete_or_missing=",".join(sorted(required - complete_days)),
            control=key in controls,
            prior_status=prior[key]["status"],
        )
        rows.append(row)
    groups = defaultdict(list)
    for r in rows:
        groups[(r["FlightDate"], r["Origin"], r["Dest"])].append(r)
    daily = []
    for (day, origin, dest), group in sorted(groups.items()):
        counts = Counter(r["status"] for r in group)
        daily.append(
            {
                "local_day": day,
                "origin": origin,
                "destination": dest,
                "records": len(group),
                "eligible": sum(r["exclusion"] == "eligible" for r in group),
                "excluded": sum(r["exclusion"] != "eligible" for r in group),
                "suffix": counts["suffix"],
                "suffix_both_endpoints": sum(r["status"] == "suffix" and r["both_endpoints"] for r in group),
                "non_suffix_both_endpoints": sum(
                    r["status"] in {"same", "other"} and r["both_endpoints"] for r in group
                ),
                "no_archive": counts["no_archive"],
                "unresolved_or_ambiguous": sum(
                    counts[k] for k in ("unresolved", "ambiguous", "unknown_registration", "address_conflict")
                ),
                "controls": sum(r["control"] for r in group),
                "eligible_incomplete_utc": sum(
                    r["exclusion"] == "eligible" and bool(r["utc_days_incomplete_or_missing"]) for r in group
                ),
            }
        )
    out.mkdir(mode=0o700, parents=True)
    write_csv(out / "flights.csv", rows, list(rows[0]))
    write_csv(out / "daily.csv", daily, list(daily[0]))
    write_csv(out / "utc-days.csv", day_info, list(day_info[0]))
    write_csv(out / "exceptions.csv", errors, ["leg_id", "error"])
    routes = defaultdict(list)
    for r in rows:
        routes[(r["Origin"], r["Dest"])].append(r)
    summary = {
        "source": source,
        "cohort": {
            "jan_oct_rows": len(population),
            "monthly_rows": dict(sorted(Counter(r["period"] for r in population).items())),
            "april_rows": len(rows),
            "april_eligible": sum(r["exclusion"] == "eligible" for r in rows),
            "april_exclusions": dict(Counter(r["exclusion"] for r in rows)),
            "april_statuses": dict(Counter(r["status"] for r in rows)),
            "controls": sum(r["control"] for r in rows),
            "control_statuses": dict(Counter(r["status"] for r in rows if r["control"])),
            "prior_status_changes": sum(r["status"] != r["prior_status"] for r in rows),
        },
        "utc_coverage": {
            "required_days": len(needed),
            "complete_days": sorted(complete_days),
            "unavailable_days": [r["utc_day"] for r in day_info if not r["edition"]],
            "incomplete_days": [r["utc_day"] for r in day_info if r["edition"] and not r["complete"]],
        },
        "conditional_transition_all_routes": transition(rows),
        "conditional_transition_by_directed_route": [
            {"origin": o, "destination": d, **transition(group)} for (o, d), group in sorted(routes.items())
        ],
        "code_sha256": filehash(Path(__file__)),
        "inputs_sha256": {
            str(p.relative_to(data)): filehash(p)
            for p in (
                population_path,
                flights_path,
                legs_path,
                airports_path,
                data / "rotation-extended/match/controls.csv",
            )
        },
        "limitations": [
            "Exploratory associations are provisional and do not establish aircraft identity.",
            "Only both-endpoint labels with complete UTC windows are treated as correct only for the conditional date scenarios; missing and weaker associations are unconstrained.",
            "Date scenarios assume one common local-date rule in each group, not a causal explanation or exact transition time.",
            "No-change and reverse-direction scenarios remain feasible where the retained labels allow them; empty labels provide no evidence.",
            "Complete rescans concern selected ASA broadcasts under the existing parser, not receiver coverage or independent labels.",
            "Candidate indexes and receipts are checked against recorded hashes; archive rescans are retained evidence, not rerun here.",
            "BTS state-frame reconciliation and clock exceptions remain visible; local recorded hashes do not independently authenticate sources.",
        ],
    }
    (out / "summary.json").write_text(json.dumps(summary, indent=2) + "\n")
    return summary


if __name__ == "__main__":
    os.umask(0o077)
    parser = argparse.ArgumentParser()
    parser.add_argument("data", type=Path)
    parser.add_argument("out", type=Path)
    parser.add_argument("--supplement", type=Path)
    args = parser.parse_args()
    print(json.dumps(run(args.data, args.out, args.supplement), indent=2))
