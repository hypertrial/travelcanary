"""Reconcile the April tracking frame with the earlier identity queue.

This produces a pending-work inventory, not an independent identity review.
Inputs are pinned by the Alaska v4 lock and the earlier edition manifests.
"""

import argparse
import csv
import hashlib
import json
import os
import shutil
import sqlite3
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


LOCK_PATHS = [
    "alaska-v4/plan.md",
    "alaska-v3/review-05/manifest.json",
    "alaska-v3/expanded-05/summary.json",
    "alaska-v3/protocol.json",
    "alaska-v2/audit-30/complete.json",
    "rotation-prospective-v2/protocol-lock.json",
    "rotation-prospective/protocol-lock.json",
]


def digest(path):
    h = hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def table(path):
    with path.open(newline="", encoding="utf-8-sig") as f:
        rows = list(csv.DictReader(f))
    keys = [r["leg_id"] for r in rows]
    if any(not k for k in keys) or len(keys) != len(set(keys)):
        raise ValueError(f"duplicate or empty leg_id in {path}")
    return {r["leg_id"]: r for r in rows}


def boundary_additions(screened, boundary_rows):
    if not screened.keys() <= boundary_rows.keys():
        raise ValueError("boundary does not contain the original frame")
    for leg, original in screened.items():
        if any(boundary_rows[leg].get(k) != v for k, v in original.items()):
            raise ValueError(f"boundary changed an original screened row: {leg}")
    if any(not set(next(iter(screened.values()))) <= set(row) for row in boundary_rows.values()):
        raise ValueError("boundary schema differs from screened frame")
    return {k: v for k, v in boundary_rows.items() if k not in screened}


def selection(flights, screened):
    # One deterministic draw per excluded route/era/status stratum. Never infer prevalence.
    strata = {}
    controls = {}
    for key, f in flights.items():
        group = (f["Origin"], f["Dest"], f["FlightDate"] < "2026-04-22")
        if key not in screened:
            token = (*group, f["exclusion"], f["status"])
            strata.setdefault(token, []).append(key)
        elif screened[key]["label"] == "control":
            controls.setdefault(group, []).append(key)
    sample = {
        min(keys, key=lambda k: hashlib.sha256(("v4|" + k).encode()).digest()) for keys in strata.values()
    }
    matches = []
    for key, s in sorted(screened.items()):
        f = flights[key]
        if s["label"] == "control":
            continue
        options = controls.get((f["Origin"], f["Dest"], f["FlightDate"] < "2026-04-22"), [])
        selected = min(
            options,
            key=lambda k: (abs(int(flights[k]["FlightDate"][-2:]) - int(f["FlightDate"][-2:])), k),
            default="",
        )
        matches.append((key, selected))
    return sample, matches


def run(data, out, boundary=None):
    data, out = data.resolve(), out.resolve()
    if out.is_relative_to(ROOT) or out.exists():
        raise ValueError("output must be a new directory outside the repository")
    lock = data / "alaska-v4/lock.sha256"
    # Restrict lock entries to the explicitly authorized files; never scan sealed data.
    if (
        lock.resolve() != lock
        or digest(lock) != "7e3731398b1be64519b90c1a5258523b2ca34ea3cca52a5dabb93f8c98c8dd02"
    ):
        raise ValueError("unexpected study lock")
    locked = {}
    for line in lock.read_text().splitlines():
        value, name = line.split("  ", 1)
        if not name.startswith("../travelcanary-data/"):
            raise ValueError("unexpected study root")
        resolved = data / name.removeprefix("../travelcanary-data/")
        if resolved.resolve() != resolved:
            raise ValueError("linked source")
        if not resolved.is_relative_to(data):
            raise ValueError("lock path outside data directory")
        rel = resolved.relative_to(data).as_posix()
        if rel in locked:
            raise ValueError("duplicate lock entry")
        locked[rel] = value
    if set(locked) != set(LOCK_PATHS):
        raise ValueError("unexpected lock entries")
    for rel, expected in locked.items():
        if digest(data / rel) != expected:
            raise ValueError(f"locked input changed: {rel}")
    base = data / "alaska-v3/expanded-05/expanded"
    expansion = json.loads((data / "alaska-v3/expanded-05/summary.json").read_text())
    if digest(base / "manifest.json") != expansion["expanded"]:
        raise ValueError("expanded manifest changed")
    manifest = json.loads((base / "manifest.json").read_text())["files"]
    for name in ("screened.csv", "summary.json", "april/flights.csv"):
        if digest(base / name) != manifest[name]:
            raise ValueError(f"expanded file changed: {name}")
    review_base = data / "alaska-v3/review-05"
    review_manifest = json.loads((review_base / "manifest.json").read_text())["files"]
    for name in ("flight/rows.csv", "receipts.json"):
        if digest(review_base / name) != review_manifest[name]:
            raise ValueError(f"prior review file changed: {name}")
    screened, prior = table(base / "screened.csv"), table(review_base / "flight/rows.csv")
    flights = table(base / "april/flights.csv")
    if len(screened) != expansion["total"] or not screened.keys() <= flights.keys():
        raise ValueError("screened frame incomplete")
    for leg in prior.keys() & flights.keys():
        p, f = prior[leg], flights[leg]
        if tuple(p[k] for k in ("flight_date", "flight", "origin", "destination")) != tuple(
            f[k] for k in ("FlightDate", "flight", "Origin", "Dest")
        ):
            raise ValueError(f"prior flight key disagrees: {leg}")
    # Distinct SQL aggregation independently checks the Python set reconciliation.
    conn = sqlite3.connect(":memory:")
    conn.execute("CREATE TABLE screened (id TEXT PRIMARY KEY)")
    conn.execute("CREATE TABLE prior (id TEXT PRIMARY KEY)")
    conn.executemany("INSERT INTO screened VALUES (?)", ((k,) for k in screened))
    conn.executemany("INSERT INTO prior VALUES (?)", ((k,) for k in prior))
    sql_total, sql_matched = conn.execute(
        "SELECT COUNT(*), COUNT(p.id) FROM screened s LEFT JOIN prior p ON s.id=p.id"
    ).fetchone()
    conn.close()
    matched = len(screened.keys() & prior.keys())
    if (sql_total, sql_matched) != (len(screened), matched):
        raise ValueError("SQL and Python reconciliation disagree")
    boundary_rows = table(boundary.resolve()) if boundary else {}
    additional = boundary_additions(screened, boundary_rows) if boundary else {}
    adjacent = {tuple(x) for x in json.loads((base / "summary.json").read_text())["adjacent"]}
    all_screened = {**screened, **additional}
    if boundary:
        root = boundary.resolve().parent
        m = json.loads((root / "manifest.json").read_text())
        if m["audit"] != locked["alaska-v2/audit-30/complete.json"]:
            raise ValueError("unlinked boundary evidence")
        for f in ("screened.csv", "april/flights.csv", "summary.json"):
            if digest(root / f) != m["files"][f]:
                raise ValueError("changed boundary data")
        if (
            digest(boundary) != m["files"]["screened.csv"]
            or json.loads((root / "summary.json").read_text())["prior"] != expansion["expanded"]
        ):
            raise ValueError("wrong supplement")
        updated = table(root / "april/flights.csv")
        if updated.keys() != flights.keys():
            raise ValueError("population drift")
        flights = updated
    sample, matches = selection(flights, all_screened)
    rows = []
    for leg in sorted(all_screened.keys() | prior.keys() | sample):
        s, f, p = all_screened.get(leg, {}), flights.get(leg, {}), prior.get(leg, {})
        in_adjacent = (s.get("tracked"), s.get("icao")) in adjacent and s.get("day") in {"21", "22"}
        rows.append(
            {
                "leg_id": leg,
                "flight_date": f.get("FlightDate", p.get("flight_date", "")),
                "flight": f.get("flight", p.get("flight", "")),
                "origin": f.get("Origin", p.get("origin", "")),
                "destination": f.get("Dest", p.get("destination", "")),
                "takeoff_epoch": f.get("takeoff", ""),
                "landing_epoch": f.get("landing", ""),
                "in_original_screen": leg in screened,
                "excluded_sample": leg in sample,
                "in_boundary": leg in additional,
                "tracking_label": s.get("label", ""),
                "adjacent_aircraft": in_adjacent,
                "in_prior_queue": bool(p),
                "prior_status": p.get("status", ""),
                "prior_priority": p.get("priority", ""),
                "review_status": "pending",
                "independent_evidence": "not established",
                "reviewer_1": "pending",
                "reviewer_2": "pending",
            }
        )
    summary = {
        "screened": len(screened),
        "excluded_sample": len(sample),
        "matched_cases": sum(bool(k) for _, k in matches),
        "unmatched_cases": sum(not k for _, k in matches),
        "in_prior_queue": matched,
        "not_in_prior_queue": len(screened) - matched,
        "prior_queue": len(prior),
        "all_pending_legs": len(rows),
        "prior_priority_counts": dict(Counter(r["priority"] for r in prior.values())),
        "adjacent_aircraft": len(adjacent),
        "boundary_rows": len(additional),
        "boundary_sha256": digest(boundary.resolve()) if boundary else None,
        "tracking_labels": dict(Counter(r["label"] for r in screened.values())),
        "independent_confirmations": 0,
        "completed_blind_reviews": 0,
        "release": "withheld",
        "confidence_bounds": None,
        "limitation": "Inventory only; no independent source review, confirmations, or statistical reliability claims.",
        "proof_scope": "Retained Z3 census checks the original 3832-leg inventory, not boundary additions.",
        "lock_sha256": digest(lock),
        "expanded_manifest_sha256": digest(base / "manifest.json"),
        "prior_manifest_sha256": digest(review_base / "manifest.json"),
        "sql_reconciliation": {"screened": sql_total, "in_prior_queue": sql_matched},
    }
    previous = data / "alaska-v4/id4/edition-02"
    carry = (
        "search-notes.md",
        "airport-request-DRAFT.txt",
        "airline-request-DRAFT.txt",
        "bts-request-DRAFT.txt",
        "check_z3.py",
        "z3.log",
        "lean.log",
    )
    checked = {
        ROOT
        / "proofs/alaska/Identity4.lean": "edf3ae090bad635ef28c253ebe84f6c32ca1bd72943ee67e61ed4b953eb184cc",
        previous / "check_z3.py": "a30ab875cfa754dfee6abbce3dd87547a63b4aae04ae0ddf0ff193fd3af3000d",
        previous / "z3.log": "18f1d1c044ac08f4d259c5ba9d517242571d8745797fe06e959441b194e89bbb",
        previous / "lean.log": "6cc7c35ac2a06cd7717d035dae6697bfb901224bb18332d8f7dc5e6243c518d6",
    }
    for path, expected in checked.items():
        if digest(path) != expected:
            raise ValueError(f"proof or retained log changed: {path.name}")
    out.mkdir(parents=True, mode=0o700, exist_ok=False)
    with (out / "matches.csv").open("x", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(["case", "control"])
        writer.writerows(matches)
    with (out / "pending.csv").open("x", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=rows[0].keys())
        writer.writeheader()
        writer.writerows(rows)
    # Separate mapping from reviewer packets. No tracking labels, prior outcomes,
    # leg IDs, registrations, ICAOs or priority flags appear in either packet.
    priority = {"adjacent_identity": 0, "dual_candidate": 1}
    ordered = sorted(rows, key=lambda r: (priority.get(r["prior_priority"], 2), r["leg_id"]))
    blind = []
    mapping = []
    for index, row in enumerate(ordered, 1):
        key = f"R{index:05d}"
        blind.append(
            {
                k: row[k]
                for k in ("flight_date", "flight", "origin", "destination", "takeoff_epoch", "landing_epoch")
            }
            | {"review_key": key}
        )
        mapping.append({"review_key": key, "leg_id": row["leg_id"]})
    for name in ("reviewer-1.csv", "reviewer-2.csv"):
        with (out / name).open("x", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=blind[0].keys())
            writer.writeheader()
            writer.writerows(blind)
    with (out / "review-key-private.csv").open("x", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=("review_key", "leg_id"))
        writer.writeheader()
        writer.writerows(mapping)
    summary["blind_packets"] = "prepared only; independent reviewers and source reviews pending"
    # Carry the previous evidence bundle forward without overwriting its edition.
    for name in carry:
        shutil.copyfile(previous / name, out / name)
    shutil.copyfile(review_base / "receipts.json", out / "prior-receipts.json")
    shutil.copyfile(ROOT / "proofs/alaska/Identity4.lean", out / "Identity4.lean")
    summary["carried_artifact_sha256"] = {
        name: digest(out / name) for name in (*carry, "prior-receipts.json", "Identity4.lean")
    }
    summary["output_sha256"] = {
        name: digest(out / name)
        for name in (
            "pending.csv",
            "matches.csv",
            "reviewer-1.csv",
            "reviewer-2.csv",
            "review-key-private.csv",
        )
    }
    summary["script_sha256"] = digest(Path(__file__))
    (out / "summary.json").write_text(json.dumps(summary, indent=2) + "\n")
    return summary


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("data", type=Path)
    parser.add_argument("out", type=Path)
    parser.add_argument("--boundary", type=Path)
    args = parser.parse_args()
    print(json.dumps(run(args.data, args.out, args.boundary), indent=2))


if __name__ == "__main__":
    os.umask(0o077)
    main()
