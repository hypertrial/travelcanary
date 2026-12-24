"""Link the final 30-day rescan to an immutable April interim edition."""

import argparse
import os
import time
from pathlib import Path

from aviation.archive import ROOT, filehash
from scripts.alaska_collect import DAYS, plan
from scripts.alaska_identity import unique
from scripts.alaska_study import run as rebuild
from scripts.alaska_study import save
from scripts.alaska_v3 import LOCK, RECEIPTS, check
from scripts.alaska_v3_sources import read, write
from scripts.mainland_release import load, require


def changes(initial, final, markers):
    require(initial.keys() <= final.keys(), "lost screened observations")
    result = []
    for k in sorted(final):
        before = initial.get(k, {})
        after = final[k]
        fields = ["tracked", "icao", "label", "day", "route", "reported"]
        diff = [f for f in fields if before.get(f) != after.get(f)]
        result.append(
            dict(
                leg_id=k,
                change="added" if not before else "changed" if diff else "same",
                fields=",".join(diff),
                prior=before.get("tracked", ""),
                now=after["tracked"],
                dual=markers[k]["dual"],
                flag=markers[k]["flag"],
                label=after["label"],
            )
        )
    return result


def verify_interim(interim, manifest):
    require(manifest.get("protocol") == LOCK and manifest.get("receipts") == RECEIPTS, "stale study")
    pins = manifest["files"]
    require(
        "checks.csv" in pins and pins.get("protocol.json") == LOCK and pins.get("receipts.json") == RECEIPTS,
        "missing pins",
    )
    for name, h in pins.items():
        path = (interim / name).resolve()
        require(path.is_relative_to(interim) and filehash(path) == h, "changed interim file")


def checked_markers(markers, models):
    april = {k for k in markers if k.startswith("2026-04_")}
    require(april == models.keys(), "interim April keys differ")
    for k, model in models.items():
        marker = markers[k]
        for field, original in (
            ("flag", "restored"),
            ("dual", "both_listed"),
            ("reported", "reported"),
            ("day", "date"),
        ):
            require(field in marker and marker[field] == model[original], f"interim {field} mismatch: {k}")
    return markers


def run(data, interim, out, wait=False):
    data, interim, out = [p.resolve() for p in (data, interim, out)]
    require(
        not any(p.is_relative_to(ROOT) for p in (data, interim, out)) and not out.exists(),
        "fresh private replay required",
    )
    base = check(data)
    original = filehash(interim / "manifest.json")
    manifest = load(interim / "manifest.json")

    def index(path):
        return unique(read(path), "leg_id")

    def validate():
        require(filehash(interim / "manifest.json") == original, "changed interim manifest")
        verify_interim(interim, manifest)
        return checked_markers(index(interim / "checks.csv"), index(base / "fixed-2026-04-21/models.csv"))

    validate()
    supplement = data / "alaska-v2/supplement"
    needed = plan(data)
    while not all((supplement / "pins" / f"{d}.json").is_file() for d in needed):
        require(wait, "April incomplete")
        time.sleep(180)
    if wait:
        check(data)
        validate()
    out.mkdir(mode=0o700, parents=True)
    final = rebuild(data, out / "expanded", supplement)
    require(set(final["utc_complete"]) == set(DAYS), "incomplete UTC evidence")

    check(data)
    markers = validate()
    rows = changes(index(base / "screened.csv"), index(out / "expanded/screened.csv"), markers)
    write(out / "reassessment.csv", rows)
    save(
        out / "summary.json",
        dict(
            interim=original,
            expanded=filehash(out / "expanded/manifest.json"),
            reassessment=filehash(out / "reassessment.csv"),
            total=len(rows),
            changed=sum(r["change"] == "changed" for r in rows),
            added=sum(r["change"] == "added" for r in rows),
            dual=sum(r["dual"] == "True" for r in rows),
            release="withheld",
            scope="Tracking only. No independent labels inferred. May 1 coverage remains outside scope.",
        ),
    )


if __name__ == "__main__":
    os.umask(0o077)
    parser = argparse.ArgumentParser(description=__doc__)
    for field in ("data", "interim", "out"):
        parser.add_argument(field, type=Path)
    parser.add_argument("--wait", action="store_true")
    run(**vars(parser.parse_args()))
