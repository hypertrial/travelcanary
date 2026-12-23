"""Rebuild a supplementary Alaska edition without writing to earlier evidence."""

import json
import os
import shutil
import sys
import threading
from pathlib import Path

from aviation.archive import ROOT, filehash
from scripts import (
    rotation_alaska,
    rotation_associate,
    rotation_error,
    rotation_fleet_proof,
    rotation_island,
    rotation_raw,
    rotation_registry,
    rotation_replay,
)

DAYS = ("0105", "0119", "0217", "0330", "0422")


def extract(data, out, days):
    work = data / "rotations-v1"
    extra = data / "rotation-extra"
    raw = out / "raw"
    if out.resolve().is_relative_to(ROOT) or not set(days) <= set(DAYS):
        raise ValueError("private output and designated dates required")
    raw.mkdir(parents=True, mode=0o700, exist_ok=True)
    tails, _ = rotation_raw.population(work)
    budget = [0]
    for k in days:
        if not rotation_raw.completed(extra, raw, k, tails):
            rotation_raw.extract_day(extra, raw, k, tails, budget, threading.Lock())
        print(k, "ready", flush=True)


def rebuild(data, out):
    extract(data, out, DAYS)
    raw = out / "raw"
    work = data / "rotations-v1"
    match = out / "match"
    evidence = out / "evidence"
    island = out / "island"
    registry = out / "registry"
    if any(
        (out / name).exists()
        for name in ("match", "island", "evidence", "registry", "fleet", "error", "replay")
    ):
        raise ValueError("use a fresh edition")
    for folder in (data / "rotation-raw").glob("[0-9]" * 4):
        (raw / folder.name).symlink_to(folder.resolve(), target_is_directory=True)
    for target, old in [(match, "rotation-match-checked"), (island, "rotation-island-final")]:
        target.mkdir(mode=0o700)
        for cache in (data / old).glob("[0-9]" * 4 + ".json"):
            shutil.copyfile(cache, target / cache.name)
    rotation_alaska.prepare(work, match)
    rotation_alaska.scan(work, raw, match)
    rotation_island.run(work, raw, island)
    evidence.mkdir(mode=0o700)
    rotation_associate.analyze(raw, match, evidence)
    rotation_error.run(evidence / "observations.csv", out / "error")
    rotation_registry.run(evidence, match, registry, [])
    rotation_fleet_proof.run(data / "rotation-b43", data / "rotation-registry", registry, out / "fleet")
    rotation_replay.run(evidence, raw, data / "adsb", data / "rotation-extra", work, out / "replay")
    receipts = [
        evidence / "sources.json",
        evidence / "summary.json",
        island / "results.json",
        out / "error/receipt.json",
        out / "fleet/summary.json",
        out / "replay/summary.json",
        registry / "summary.json",
        registry / "comparisons.json",
    ]
    (out / "manifest.json").write_text(
        json.dumps({str(p.relative_to(out)): filehash(p) for p in receipts}, indent=2)
    )


if __name__ == "__main__":
    os.umask(0o077)
    data, out = (Path(p).resolve() for p in sys.argv[1:3])
    if sys.argv[3:]:
        extract(data, out, sys.argv[3:])
    else:
        rebuild(data, out)
