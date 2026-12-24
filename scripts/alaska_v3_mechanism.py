"""Offline, private descriptive audit of the April 2026 reporting series."""

import argparse
import csv
import io
import json
import re
import zipfile
from collections import Counter, defaultdict
from pathlib import Path

from scripts.mainland_original import ROOT, digest, num, region


def cohort(row):
    a, b = region(row["OriginState"]), region(row["DestState"])
    if a == b == "HI":
        return "interisland"
    if {a, b} == {"HI", "mainland"}:
        return "hawaii_mainland"
    if a != "HI" and b != "HI":
        return "non_hawaii"
    return "other_hawaii"


def suffix(tail):
    tail = tail.strip().upper()
    if not tail:
        return "missing"
    match = re.fullmatch(r"N[0-9]+(AS|HA)", tail)
    return match.group(1) if match else "other"


def run(data, out):
    data, out = Path(data), Path(out)
    if not data.is_absolute() or not out.is_absolute():
        raise ValueError("absolute data and output paths required")
    data, out = data.resolve(), out.resolve()
    if (
        data.is_relative_to(ROOT)
        or out.is_relative_to(ROOT)
        or out == data
        or data.is_relative_to(out)
        or out.exists()
    ):
        raise ValueError("fresh private output required")
    base = data / "alaska-v2/review-01"
    source = data / "frozen-20261220/2026-04.zip"
    meta = json.loads(source.with_suffix(".zip.json").read_text())
    sha = digest(source)
    if sha != meta["sha"]:
        raise ValueError("changed April BTS source")
    manifest = json.loads((base / "manifest.json").read_text())
    normalized = base / "april/flights.csv"
    if digest(normalized) != manifest["files"]["april/flights.csv"]:
        raise ValueError("changed normalized baseline")
    with normalized.open(newline="") as f:
        baseline = {row["leg_id"]: row for row in csv.DictReader(f)}
    models = {}
    for snapshot in ("2026-04-21", "2026-04-22"):
        rel = f"fixed-{snapshot}/models.csv"
        path = base / rel
        if digest(path) != manifest["files"][rel]:
            raise ValueError("changed fixed registry comparison")
        with path.open(newline="") as f:
            models[snapshot] = {r["leg_id"]: r for r in csv.DictReader(f)}
    daily, routes, errors, registry = Counter(), Counter(), Counter(), Counter()
    raw_unmatched = []
    endpoint_hawaii, endpoint_controls = Counter(), Counter()
    matched = set()
    fields = [
        "leg_id",
        "date",
        "reporting_carrier",
        "operating_carrier",
        "origin",
        "destination",
        "origin_state",
        "destination_state",
        "cohort",
        "flight",
        "tail",
        "tail_class",
        "cancelled",
        "diverted",
        "normalized_match",
        "normalized_differences",
        "tracking_status",
        "both_endpoints",
    ]
    out.mkdir(parents=True, mode=0o700)
    with zipfile.ZipFile(source) as archive, (out / "rows.csv").open("w", newline="") as output:
        members = [m for m in archive.infolist() if m.filename.lower().endswith(".csv") and not m.is_dir()]
        if len(members) != 1:
            raise ValueError("expected exactly one CSV in BTS ZIP")
        writer = csv.DictWriter(output, fieldnames=fields)
        writer.writeheader()
        with (
            archive.open(members[0]) as binary,
            io.TextIOWrapper(binary, encoding="utf-8-sig", newline="") as stream,
        ):
            reader = csv.DictReader(stream)
            if not reader.fieldnames or len(reader.fieldnames) != len(set(reader.fieldnames)):
                raise ValueError("missing or duplicate headers")
            required = {
                "FlightDate",
                "Reporting_Airline",
                "Origin",
                "Dest",
                "OriginState",
                "DestState",
                "Tail_Number",
                "Flight_Number_Reporting_Airline",
                "Cancelled",
                "Diverted",
            }
            if not required <= set(reader.fieldnames):
                raise ValueError("missing required BTS columns")
            operator_field = next(
                (x for x in ("Operating_Airline", "OP_UNIQUE_CARRIER") if x in reader.fieldnames), None
            )
            source_rows = 0
            for i, row in enumerate(reader, 2):
                source_rows += 1
                carrier = row["Reporting_Airline"].strip().upper()
                group = cohort(row)
                if carrier != "AS" and group not in ("hawaii_mainland", "interisland", "other_hawaii"):
                    continue
                key = f"2026-04_{i}"
                leg = baseline.get(key)
                diffs = []
                if carrier == "AS" and group == "hawaii_mainland" and not leg:
                    raw_unmatched.append(key)
                if leg:
                    matched.add(key)
                    for src, dst in [
                        ("FlightDate", "FlightDate"),
                        ("Origin", "Origin"),
                        ("Dest", "Dest"),
                        ("Flight_Number_Reporting_Airline", "flight"),
                        ("Tail_Number", "tail"),
                    ]:
                        if row[src].strip().upper() != leg[dst].strip().upper():
                            diffs.append(dst)
                    if carrier != "AS" or group != "hawaii_mainland":
                        diffs.append("source_frame")
                    errors.update(diffs)
                tail_class = suffix(row["Tail_Number"])
                cancelled, diverted = num(row["Cancelled"]), num(row["Diverted"])
                eligibility = "eligible" if cancelled == diverted == 0 else "excluded_or_unknown"
                day = row["FlightDate"]
                if not day.startswith("2026-04-"):
                    raise ValueError("source contains non-April service date")
                operator = row.get(operator_field, "").strip() if operator_field else ""
                daily[(day, carrier, operator, group, eligibility, tail_class)] += 1
                if group in ("hawaii_mainland", "interisland", "other_hawaii"):
                    routes[(day, row["Origin"], row["Dest"], carrier)] += 1
                if carrier == "AS" and group == "hawaii_mainland":
                    endpoint = row["Origin"] if region(row["OriginState"]) == "mainland" else row["Dest"]
                    endpoint_hawaii[(day, endpoint)] += 1
                if carrier == "AS" and group == "non_hawaii":
                    for endpoint in {row["Origin"], row["Dest"]}:
                        endpoint_controls[(day, endpoint)] += 1
                for snapshot, entries in models.items():
                    if key in entries:
                        m = entries[key]
                        registry[
                            (
                                snapshot,
                                day,
                                m["direct"],
                                m["manufacturer"],
                                m["alternate"],
                                m["alt_manufacturer"],
                                m["both_listed"],
                            )
                        ] += 1
                writer.writerow(
                    dict(
                        leg_id=key,
                        date=day,
                        reporting_carrier=carrier,
                        operating_carrier=operator,
                        origin=row["Origin"],
                        destination=row["Dest"],
                        origin_state=row["OriginState"],
                        destination_state=row["DestState"],
                        cohort=group,
                        flight=row["Flight_Number_Reporting_Airline"],
                        tail=row["Tail_Number"].strip().upper(),
                        tail_class=tail_class,
                        cancelled=row["Cancelled"],
                        diverted=row["Diverted"],
                        normalized_match=bool(leg),
                        normalized_differences=";".join(diffs),
                        tracking_status=leg["status"] if leg else "",
                        both_endpoints=leg["both_endpoints"] if leg else "",
                    )
                )
    # Route/day comparisons retain counts and unmatched routes; they are not aircraft matches.
    route_days = defaultdict(dict)
    for (day, origin, dest, carrier), count in routes.items():
        route_days[(day, origin, dest)][carrier] = count
    route_matches = Counter()
    peer_details = []
    for (day, origin, dest), carriers in sorted(route_days.items()):
        if "AS" in carriers:
            peers = {k: v for k, v in sorted(carriers.items()) if k != "AS"}
            route_matches["AS_route_days"] += 1
            route_matches["AS_route_days_with_peer"] += bool(peers)
            route_matches["AS_route_days_without_peer"] += not peers
            peer_details.append(
                dict(
                    date=day,
                    origin=origin,
                    destination=dest,
                    alaska_records=carriers["AS"],
                    peer_records=peers,
                )
            )
    endpoint_details = [
        dict(
            date=d,
            mainland_endpoint=endpoint,
            hawaii_records=n,
            non_hawaii_records=endpoint_controls[(d, endpoint)],
        )
        for (d, endpoint), n in sorted(endpoint_hawaii.items())
    ]
    # Explore every cutoff in the inspected month, including days with no eligible records.
    placebo = []
    for group in ("hawaii_mainland", "interisland", "non_hawaii"):
        for cutoff in range(1, 32):
            counts = Counter()
            for (day, carrier, _operator, cohort_name, eligibility, tail_class), n in daily.items():
                if carrier != "AS" or cohort_name != group or eligibility != "eligible":
                    continue
                period = "before" if int(day[-2:]) < cutoff else "after"
                counts[(period, tail_class)] += n
            placebo.append(
                dict(
                    cohort=group,
                    cutoff=f"2026-04-{cutoff:02d}" if cutoff <= 30 else "2026-05-01",
                    before_AS=counts["before", "AS"],
                    before_HA=counts["before", "HA"],
                    after_AS=counts["after", "AS"],
                    after_HA=counts["after", "HA"],
                    before_other_or_missing=counts["before", "other"] + counts["before", "missing"],
                    after_other_or_missing=counts["after", "other"] + counts["after", "missing"],
                )
            )
    summary = {
        "source": {
            "path": str(source.relative_to(data)),
            "sha256": sha,
            "url": meta["url"],
            "csv_member": members[0].filename,
            "source_rows": source_rows,
            "operator_field": operator_field,
        },
        "baseline": {
            "path": str(normalized.relative_to(data)),
            "sha256": digest(normalized),
            "rows": len(baseline),
            "matched": len(matched),
            "unmatched_ids": sorted(set(baseline) - matched),
            "source_frame_unmatched_ids": raw_unmatched,
            "difference_counts": dict(errors),
        },
        "daily": [
            dict(date=d, carrier=c, operating_carrier=o, cohort=g, eligibility=e, tail_class=t, count=n)
            for (d, c, o, g, e, t), n in sorted(daily.items())
        ],
        "route_day_peer_coverage": dict(route_matches),
        "route_day_peers": peer_details,
        "mainland_endpoint_controls": endpoint_details,
        "placebo_cutoffs": placebo,
        "reversal_definition": "At each cutoff, HA before and AS on or after are descriptive suffix reversals; other and missing remain separate, not assigned aircraft.",
        "fixed_registry_daily": [
            dict(
                snapshot=s,
                date=d,
                direct=direct,
                manufacturer=m,
                alternate=alt,
                alternate_manufacturer=am,
                both_listed=b,
                count=n,
            )
            for (s, d, direct, m, alt, am, b), n in sorted(registry.items())
        ],
        "revision_inventory": {
            "editions_examined": 1,
            "path": str(source.relative_to(data)),
            "submission_history": "not examined",
        },
        "limits": [
            "Retrospective descriptive comparison; April 22 was selected after inspection.",
            "Reporting carrier is not evidence of operating carrier or aircraft identity.",
            "Peer route-day and non-Hawaii endpoint comparisons are descriptive aggregate coverage, not matched individual flights or aircraft; records can contribute to both endpoint controls.",
            "A single source edition cannot distinguish submission transformations from later revisions.",
            "Missing or excluded flights and incomplete tracking cannot establish assignment.",
            "No causal inference from timing; tail suffix is not manufacturer or operational confirmation.",
        ],
    }
    (out / "summary.json").write_text(json.dumps(summary, indent=2, sort_keys=True) + "\n")
    return summary


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("data", type=Path)
    parser.add_argument("out", type=Path)
    args = parser.parse_args()
    run(args.data, args.out)


if __name__ == "__main__":
    main()
