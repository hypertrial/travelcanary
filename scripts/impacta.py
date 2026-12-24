"""Private exploratory replay of the recorded-predecessor suffix scenario."""

import csv
import json
import os
import sys
from pathlib import Path

import duckdb

from aviation.archive import ROOT, filehash
from scripts.rotation_evidence import validate_air
from scripts.rotation_impact import analyze


def assignment_conflict(items):
    """Flag disagreement without treating duplicate editions as independent."""
    return len({x["registration"].strip().upper() for x in items if x.get("registration")}) > 1


def run(data, output):
    data, output = Path(data).resolve(), Path(output).resolve()
    if output.exists() or output.is_relative_to(ROOT) or data.is_relative_to(output):
        raise ValueError("fresh private output required")
    source = data / "rotations-v1"
    mapping = data / "rotation-envelopes-checked"
    protocol = data / "impact-v1/protocol.txt"
    paths = [
        protocol,
        source / "times.parquet",
        mapping / "mapping.csv",
        mapping / "summary.json",
        data / "rotation-impact-complete/summary.json",
        data / "rotation-impact-complete/comparison.parquet",
        source / "manifest.json",
        data / "rotation-evidence-final/associations.json",
        data / "rotation-extended/evidence/associations.json",
    ]
    hashes = {str(p.relative_to(data)): filehash(p) for p in paths}
    expected_protocol = (data / "impact-v1/protocol.sha256").read_text().split()[0]
    if hashes[str(protocol.relative_to(data))] != expected_protocol:
        raise ValueError("protocol digest mismatch")
    validate_air(source)
    manifest = json.loads((mapping / "summary.json").read_text())
    if hashes[str((mapping / "mapping.csv").relative_to(data))] != manifest["mapping"]:
        raise ValueError("mapping digest mismatch")
    prior = json.loads((data / "rotation-impact-complete/summary.json").read_text())
    if hashes[str((source / "times.parquet").relative_to(data))] != prior["source_times_digest"]:
        raise ValueError("source times digest mismatch")
    output.mkdir(mode=0o700, parents=True)
    associations = [json.loads(p.read_text()) for p in paths[-2:]]
    with duckdb.connect(
        config={
            "threads": 1,
            "memory_limit": "700MB",
            "max_temp_directory_size": "1GB",
            "temp_directory": str(output / "spill"),
        }
    ) as db:
        db.from_parquet(str(source / "times.parquet")).create_view("times")
        db.execute(
            "create temp table mapping as select * from read_csv(?, header=true, types={'period':'VARCHAR','row':'BIGINT','start':'BIGINT','end':'BIGINT','changed':'BOOLEAN'})",
            [str(mapping / "mapping.csv")],
        )
        counts = db.execute("select count(*),count(*) filter (where changed) from mapping").fetchone()
        if counts != (manifest["rows"], manifest["changed"]):
            raise ValueError("mapping coverage mismatch")
        analyze(db)
        db.from_parquet(str(data / "rotation-impact-complete/comparison.parquet")).create_view(
            "prior_comparison"
        )
        mismatch = db.execute("""select count(*) from (
            (select * from comparison except all select * from prior_comparison)
            union all (select * from prior_comparison except all select * from comparison))""").fetchone()[0]
        if mismatch:
            raise ValueError(f"comparison replay mismatch: {mismatch}")
        db.execute("""create temp table cases as select c.*, t.FlightDate, t.carrier, t.Origin, t.Dest
            from comparison c join times t using(period,csv_row)
            where (before_previous_period,before_previous_row) is distinct from
                  (after_previous_period,after_previous_row)""")
        n = db.execute("select count(*) from cases").fetchone()[0]
        if n != prior["predecessor_changed"] or n != 511:
            raise ValueError(f"predecessor replay mismatch: {n}")
        db.execute(
            """copy (select period,carrier,Origin,Dest,changed,before_screen,after_screen,
            count(*) records,sum(LateAircraftDelay) recorded_late_minutes,
            count(*) filter(where before_screen='conditional' and after_screen='conditional') both_conditional,
            count(*) filter(where before_cap is not null and after_cap is not null and before_cap <> after_cap) cap_value_changed,
            count(*) filter(where (before_cap is null) <> (after_cap is null)) cap_availability_changed,
            count(*) filter(where before_min_turn is not null and after_min_turn is not null and before_min_turn <> after_min_turn) min_turn_value_changed,
            count(*) filter(where (before_min_turn is null) <> (after_min_turn is null)) min_turn_availability_changed
            from cases group by all order by 1,2,3,4,5,6,7) to ? (header,format csv)""",
            [str(output / "impact_by_month_route.csv")],
        )
        records = db.execute("select * from cases order by period,csv_row").fetchall()
        names = [x[0] for x in db.description]
    fields = names + [
        "target_associations",
        "before_associations",
        "after_associations",
        "conflicting_assignments",
        "priority",
        "request",
    ]
    conflicts = 0
    priority_counts = {}
    with (output / "evidence_queue.csv").open("w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fields)
        writer.writeheader()
        for values in records:
            row = dict(zip(names, values, strict=True))
            all_conflicts = 0
            tracking_lead = False
            for label, period, number in [
                ("target", row["period"], row["csv_row"]),
                ("before", row["before_previous_period"], row["before_previous_row"]),
                ("after", row["after_previous_period"], row["after_previous_row"]),
            ]:
                key = f"{period}_{number}" if period is not None and number is not None else None
                items = [a[key] for a in associations if key in a] if key else []
                # These overlapping editions are not assumed to be independent.
                all_conflicts += assignment_conflict(items)
                tracking_lead |= any(item.get("registration") for item in items)
                row[label + "_associations"] = json.dumps(items, sort_keys=True, separators=(",", ":"))
            row["conflicting_assignments"] = all_conflicts
            conflicts += all_conflicts
            if all_conflicts:
                row["priority"] = "1_resolve_conflict"
            elif (
                row["before_cap"] is not None
                and row["after_cap"] is not None
                and row["before_cap"] != row["after_cap"]
            ):
                row["priority"] = "2_changed_conditional_cap"
            elif tracking_lead:
                row["priority"] = "3_tracking_lead"
            else:
                row["priority"] = "4_missing_tracking_lead"
            priority_counts[row["priority"]] = priority_counts.get(row["priority"], 0) + 1
            row["request"] = (
                "Request independent aircraft assignment and flight/rotation records for target and both recorded predecessors; retain source and uncertainty. Do not send automatically."
            )
            writer.writerow(row)
    result = {
        "predecessor_changed": n,
        "association_assignment_conflicts": conflicts,
        "priority_counts": priority_counts,
        "input_sha256": hashes,
        "outputs": {
            name: filehash(output / name) for name in ["evidence_queue.csv", "impact_by_month_route.csv"]
        },
        "limitations": [
            "Exploratory suffix scenario, not proof of aircraft identity, causation or revised official attribution.",
            "Associations are retained local screens with potentially overlapping sources, not independent assignments; missing associations are unknown.",
            "No prevalence estimate; prioritize independent corroboration. Recorded late minutes are unchanged.",
            "Newly pinned April holdout traces were not used. Requests are unsent.",
        ],
    }
    (output / "summary.json").write_text(json.dumps(result, indent=2) + "\n")
    return result


if __name__ == "__main__":
    os.umask(0o077)
    print(json.dumps(run(*sys.argv[1:]), indent=2))
