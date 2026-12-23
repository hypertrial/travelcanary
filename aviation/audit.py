"""Private 36-month audit. No command changes an approved edition."""

import argparse
import csv
import fcntl
import json
import os
from collections import Counter
from pathlib import Path
from tempfile import TemporaryDirectory

from . import audit_batch, audit_dashboard, audit_sources, audit_supplement
from .archive import ROOT, canonical, digest, filehash
from .audit_compare import compare, table5_airports
from .audit_history import recover_footnotes
from .audit_sources import WINDOW, original, save
from .audit_totals import totals


def build_identity():
    paths = [
        "proofs/Audit.lean",
        "proofs/TravelCanary.lean",
        "proofs/Main.lean",
        "proofs/lean-toolchain",
        "proofs/lakefile.lean",
        "scripts/build-audit",
        "scripts/lean-toolchain",
        "proofs/.lake/build/bin/audit",
        "proofs/.lake/build/bin/canary",
    ]
    return {path: filehash(ROOT / path) for path in paths}


def checked_build():
    identity = build_identity()
    if json.loads((ROOT / "proofs/.lake/build/audit-build.json").read_bytes()) != identity:
        raise ValueError("Checker sources or binaries differ. Run scripts/build-audit.")
    return identity


def snapshot():
    paths = [
        *sorted((ROOT / "aviation").glob("*.py")),
        ROOT / "proofs/Audit.lean",
        ROOT / "proofs/TravelCanary.lean",
        ROOT / "scripts/build-audit",
        ROOT / "uv.lock",
        ROOT / "docs/audit36.md",
    ]
    return {str(p.relative_to(ROOT)): filehash(p) for p in paths}


def read_checkpoint(work, stage, month):
    item = json.loads((work / stage / f"{month}.json").read_bytes())
    if item["inputs"]["month"] != month or item["digest"] != digest(canonical(item["results"])):
        raise ValueError(f"Bad {stage} checkpoint for {month}")
    return item["results"]


def assemble(recovery, work, month, manifest):
    parsed = json.loads((work / "inputs" / f"{month}.json").read_bytes())
    if parsed["month"] != month or parsed["sources"] != manifest[month]:
        raise ValueError("Mismatched month or source")
    tables = read_checkpoint(work, "tables", month)
    checked = read_checkpoint(work, "checked", month)
    rules = read_checkpoint(work, "rules", month)
    pdf = original(recovery, manifest[month]["report"])
    recover_footnotes(pdf, month, tables["claims"])
    for name, group in rules.items():
        total = checked["groups"][name]["scheduled"]
        if any(sum(c.values()) != total for c in group["checks"].values()):
            raise ValueError("Rule population differs")
    result = compare(parsed, checked, tables, rules, table5_airports(pdf))
    result["cells"].extend(totals(pdf, parsed))
    result["flagged"] = {
        name: group["flagged"] for name, group in parsed["flights"].items() if group["flagged"]
    }
    return result


def summarize(result):
    return {
        "records": sum(r["scheduled"] for r in result["groups"].values()),
        "carriers": len(result["groups"]),
        "cells": len(result["cells"]),
        "outcomes": dict(Counter(c["status"] for c in result["cells"])),
        "displayedCountFits": sum(
            c["status"] == "UNSAT" and c["detail"].get("displayedCountFits", False) for c in result["cells"]
        ),
        "tables": {
            t: dict(Counter(c["status"] for c in result["cells"] if c["table"] == t))
            for t in sorted({c["table"] for c in result["cells"]})
        },
        "exceptions": dict(Counter(rule for e in result["exceptions"] for rule in e["issues"])),
        "additional": dict(
            Counter(rule for g in result["extra"].values() for e in g["exceptions"] for rule in e["rules"])
        ),
    }


def unchanged(code, build):
    if snapshot() != code or checked_build() != build:
        raise ValueError("Analysis changed during audit")


def aggregate_csv(overview):
    import io

    buf = io.StringIO()
    writer = csv.writer(buf, lineterminator="\n")
    writer.writerow(
        [
            "month",
            "table",
            "compatible",
            "different",
            "unknown",
            "unavailable",
            "different_but_fits_displayed_counts",
        ]
    )
    for month, m in sorted(overview.items()):
        for table, values in sorted(m["tables"].items()):
            writer.writerow(
                [
                    month,
                    table,
                    *(values.get(k, 0) for k in ("SAT", "UNSAT", "UNKNOWN", "UNAVAILABLE")),
                    m["displayedCountFits"] if table == "7A" else 0,
                ]
            )
    return buf.getvalue()


def report(recovery, work, manifest, code, build):
    unchanged(code, build)
    with TemporaryDirectory(dir=work) as tmp:
        target = Path(tmp) / "candidate"
        target.mkdir(mode=0o700)
        overview = {}
        for month in WINDOW:
            result = assemble(recovery, work, month, manifest)
            save(target / f"{month}.json", result)
            (target / f"{month}.html").write_text(audit_dashboard.render(result))
            overview[month] = summarize(result)
        if (
            sum(m["carriers"] for m in overview.values()) != 503
            or sum(m["records"] for m in overview.values()) != 21136886
        ):
            raise ValueError("Recheck changed frozen populations")
        unchanged(code, build)
        save(
            target / "summary.json",
            {
                "status": "private candidate",
                "coverage": overview,
                "sources": manifest,
                "code": code,
                "checkers": build,
                "limits": [
                    "Extraction is empirical. Formal proofs begin at normalized fields.",
                    "Review historical exceptions and source revisions before attributing discrepancies.",
                    "Airport figures are provisional. See docs/audit36.md for coverage.",
                ],
            },
        )
        (target / "index.html").write_text(audit_dashboard.index(overview))
        (target / "coverage.csv").write_text(aggregate_csv(overview))
        hashes = {p.name: filehash(p) for p in target.iterdir()}
        save(target / "hashes.json", hashes)
        identity = filehash(target / "hashes.json")
        edition = work / identity
        unchanged(code, build)
        if not edition.exists():
            target.rename(edition)
        replay(edition)
        return edition


def replay(edition):
    expected = {
        "coverage.csv",
        "summary.json",
        "index.html",
        *(f"{m}.{ext}" for m in WINDOW for ext in ("json", "html")),
    }
    if filehash(edition / "hashes.json") != edition.name:
        raise ValueError("Edition identity mismatch")
    hashes = json.loads((edition / "hashes.json").read_bytes())
    if set(hashes) != expected or any(filehash(edition / f) != h for f, h in hashes.items()):
        raise ValueError("Altered or incomplete evidence")
    summary = json.loads((edition / "summary.json").read_bytes())
    if summary["code"] != snapshot() or set(summary["coverage"]) != set(WINDOW):
        raise ValueError("Use the matching analysis revision")
    for month in WINDOW:
        result = json.loads((edition / f"{month}.json").read_bytes())
        if (
            result["month"] != month
            or result["sources"] != summary["sources"][month]
            or summarize(result) != summary["coverage"][month]
        ):
            raise ValueError("Evidence and coverage differ")
        if audit_dashboard.render(result) != (edition / f"{month}.html").read_text():
            raise ValueError("Dashboard differs from evidence")
    if aggregate_csv(summary["coverage"]) != (edition / "coverage.csv").read_text():
        raise ValueError("Coverage export differs from evidence")
    if audit_dashboard.index(summary["coverage"]) != (edition / "index.html").read_text():
        raise ValueError("Index differs from evidence")


def run(recovery, work, jobs):
    if work.is_relative_to(ROOT) or work.is_relative_to(recovery) or recovery.is_relative_to(work):
        raise ValueError("Use a separate private directory outside the repository and originals")
    work.mkdir(mode=0o700, parents=True, exist_ok=True)
    if work.stat().st_mode & 0o077:
        raise ValueError("Work directory must be private")
    with (work / ".lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        code = snapshot()
        build = checked_build()
        manifest = audit_sources.prepare(recovery, work / "inputs", jobs)
        audit_batch.batch(recovery, work / "checked", manifest, jobs)
        audit_supplement.prepare_tables(recovery, work / "tables", manifest)
        audit_batch.additional(recovery, work / "rules", manifest)
        return report(recovery, work, manifest, code, build)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="action", required=True)
    build = sub.add_parser("run")
    build.add_argument("recovery", type=Path)
    build.add_argument("work", type=Path)
    build.add_argument("--jobs", type=int, choices=range(1, 5), default=2)
    sub.add_parser("replay").add_argument("edition", type=Path)
    args = parser.parse_args()
    os.umask(0o077)
    if args.action == "run":
        print(run(args.recovery.resolve(), args.work.resolve(), args.jobs))
    else:
        replay(args.edition.resolve())
        print("Evidence and dashboard match the pinned edition")


if __name__ == "__main__":
    main()
