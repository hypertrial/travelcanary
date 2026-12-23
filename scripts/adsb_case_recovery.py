"""Reproduce representative ADS-B findings from independently restored archives.

Usage: python -m scripts.adsb_case_recovery DATA SCRATCH OUTPUT
SCRATCH mirrors the DATA archive directories. OUTPUT must be a fresh private path.
"""

import csv
import json
import os
import threading
from pathlib import Path

from aviation.archive import ROOT, filehash
from scripts import (
    rotation_error,
    rotation_historical,
    rotation_historical_replay,
    rotation_island_replay,
    rotation_raw,
    rotation_replay,
)
from scripts.adsb_restore import independent
from scripts.rotation_tracking_proof import certify

DAYS = ("0101", "0421", "0422", "0423")


def selected(receipt):
    items = receipt["selected"]
    result = {item["icao"]: item for item in items}
    if len(result) != len(items):
        raise ValueError("duplicate receipt identifier")
    return result


def compare_day(saved, fresh):
    old = json.loads((saved / "receipt.json").read_bytes())
    new = json.loads((fresh / "receipt.json").read_bytes())
    for key in ("day", "release", "source_parts", "trace_count", "unreadable", "selection"):
        if old[key] != new[key]:
            raise ValueError(f"receipt {key} mismatch")
    if "tails" in old and old["tails"] != new["tails"]:
        raise ValueError("receipt tails mismatch")
    before, after = selected(old), selected(new)
    if before != after:
        raise ValueError("selected receipt set mismatch")
    for ident in before:
        name = ident + ".json.gz"
        if (saved / name).read_bytes() != (fresh / name).read_bytes():
            raise ValueError(f"selected trace mismatch: {name}")
    expected = {"receipt.json", *(ident + ".json.gz" for ident in before)}
    if {p.name for p in saved.iterdir()} != expected or {p.name for p in fresh.iterdir()} != expected:
        raise ValueError("unexpected trace files")


def subset_evidence(source, out):
    witnesses = json.loads((source / "witnesses.json").read_bytes())
    ids = set()
    subset = []
    for witness in witnesses:
        days = {day for side in ("first", "second") for day in witness[side]["sources"]}
        if days and days <= set(DAYS):
            case_id = witness["case"]["case_id"]
            if case_id in ids:
                raise ValueError("duplicate witness")
            ids.add(case_id)
            subset.append(witness)
    if not ids:
        raise ValueError("no position certificates on recovered days")
    out.mkdir(mode=0o700)
    (out / "witnesses.json").write_text(json.dumps(subset) + "\n")
    with (source / "observations.csv").open(newline="") as f:
        reader = csv.DictReader(f)
        fields = reader.fieldnames
        rows = [row for row in reader if row["case_id"] in ids]
    if len(rows) != len(ids) or {r["case_id"] for r in rows} != ids:
        raise ValueError("observation coverage mismatch")
    with (out / "observations.csv").open("w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)
    return len(rows)


def island_evidence(data, reference):
    evidence = data / "rotation-april-island"
    if filehash(evidence / "results.json") != reference["results_sha256"]:
        raise ValueError("island evidence hash mismatch")
    return evidence


def compare_historical(saved, fresh, expected_count):
    for name in ("details.json", "summary.json"):
        if json.loads((saved / name).read_bytes()) != json.loads((fresh / name).read_bytes()):
            raise ValueError(f"historical {name} mismatch")
    for name in ("observations.csv", "Positions.lean"):
        if (saved / name).read_bytes() != (fresh / name).read_bytes():
            raise ValueError(f"historical {name} mismatch")
    with (fresh / "observations.csv").open(newline="") as f:
        if len(list(csv.DictReader(f))) != expected_count:
            raise ValueError("historical certificate coverage mismatch")


def run(data, scratch, out):
    data, scratch, out = (p.resolve() for p in (data, scratch, out))
    if (
        out.exists()
        or any(out.is_relative_to(p) or p.is_relative_to(out) for p in (data, scratch, ROOT.resolve()))
        or data.is_relative_to(scratch)
        or scratch.is_relative_to(data)
    ):
        raise ValueError("fresh private output separate from data and scratch required")
    os.umask(0o077)
    out.mkdir(mode=0o700, parents=True)
    raw = out / "raw"
    raw.mkdir(mode=0o700)
    work = data / "rotations-v1"
    saved_raw = data / "rotation-extended/raw"
    tails, _ = rotation_raw.population(work)
    budget, lock = [0], threading.Lock()
    for day in DAYS:
        receipt = json.loads((saved_raw / day / "receipt.json").read_bytes())
        selection = receipt["selection"]
        if selection not in (rotation_raw.SELECTION, rotation_raw.BROAD_SELECTION):
            raise ValueError("unknown selection")
        source = scratch / ("rotation-extra" if day in ("0101", "0422") else "adsb")
        for part in (source / "2026-03-10" / day).glob("*.tar.*"):
            independent(data, scratch, part)
        rotation_raw.extract_day(
            source, raw, day, tails, budget, lock, selection == rotation_raw.BROAD_SELECTION
        )
        compare_day(saved_raw / day, raw / day)
    evidence = out / "evidence"
    count = subset_evidence(data / "rotation-extended/evidence", evidence)
    rotation_replay.run(evidence, raw, scratch / "adsb", scratch / "rotation-extra", work, out / "replay")
    certify(evidence / "observations.csv", evidence / "Positions.lean")
    island_reference = json.loads((data / "rotation-april-replay/summary.json").read_bytes())
    rotation_island_replay.run(
        island_evidence(data, island_reference),
        raw,
        scratch / "adsb",
        scratch / "rotation-extra",
        work,
        out / "island",
    )
    island_result = json.loads((out / "island/summary.json").read_bytes())
    if (
        island_reference["status"] != "passed"
        or not island_reference["matches"]
        or any(
            island_result[k] != island_reference[k]
            for k in ("status", "matches", "service_dates", "results_sha256", "projection_sha256")
        )
    ):
        raise ValueError("island replay coverage mismatch")
    rotation_error.run(evidence / "observations.csv", out / "position-error")
    patterns = data / "rotation-patterns"
    historic = out / "historical"
    archive = scratch / "rotation-history-extra"
    for part in archive.glob("*.tar*"):
        independent(data, scratch, part)
    rotation_historical.run(patterns, work, archive, historic)
    reference = json.loads((data / "rotation-historical-replay/summary.json").read_bytes())
    if reference["status"] != "passed" or not reference["pairs"]:
        raise ValueError("historical reference is not conclusive")
    compare_historical(data / "rotation-historical", historic, reference["pairs"])
    rotation_error.run(historic / "observations.csv", out / "historical-error")
    result = rotation_historical_replay.run(patterns, work, archive, historic, out / "historical-replay")
    if result["status"] != "passed" or result["pairs"] != reference["pairs"]:
        raise ValueError("historical replay incomplete")
    summary = {
        "status": "passed",
        "days": list(DAYS),
        "position_certificates": count,
        "island_matches": island_result["matches"],
        "historical_certificates": result["pairs"],
    }
    (out / "summary.json").write_text(json.dumps(summary, indent=2) + "\n")
    return summary


def main():
    import argparse

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("data", type=Path)
    parser.add_argument("scratch", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    print(json.dumps(run(args.data, args.scratch, args.output), indent=2))


if __name__ == "__main__":
    main()
