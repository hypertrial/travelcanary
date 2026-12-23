"""Private, explicitly exploratory supplement to the original rotation reader."""

import csv
import json
import os
import sys
from pathlib import Path

import duckdb

from aviation.archive import ROOT, filehash
from scripts.rotation_prospective import verify_lock
from scripts.rotation_reader import cases, render, require


def reconcile(summary, groups, registry, fleet, replay, error):
    pairs = sum(g["cases"] for g in groups.values())
    suffix = sum(g["suffix"] for g in groups.values())
    positions = sum(g["certified"] for g in groups.values())
    if not (
        summary["pairs"] == pairs
        and suffix == summary["counts"]["suffix_pair"] == registry["cases"] == fleet["cases"]
        and registry["registrations"] == fleet["records"]
        and positions == summary["certified"] == replay["pairs"] == error["pairs"]
        and positions >= registry["position_witnesses"]
        and error["z3"] == "unsat"
        and replay["status"] == "passed"
    ):
        raise ValueError("unreconciled supplement")
    return pairs, suffix, positions


def run(root):
    root = root.resolve()
    if root.is_relative_to(ROOT):
        raise ValueError("private study required")
    base = root / "rotation-extended"
    out = root / "rotation-supplement"
    hashes = {}

    def load(name):
        p = root / name
        hashes[name] = filehash(p)
        return json.loads(p.read_bytes())

    def extension(name):
        return load("rotation-extended/" + name)

    for name, sha in extension("manifest.json").items():
        if not (base / name).resolve().is_relative_to(base):
            raise ValueError("invalid receipt path")
        require(base / name, sha)
    for folder, key in [("match", "inputs"), ("evidence", "outputs")]:
        for name, sha in extension("evidence/sources.json")[key].items():
            if Path(name).name != name:
                raise ValueError("invalid output path")
            require(base / folder / name, sha)
    rows, groups = cases(base / "match", base / "evidence")
    summary = extension("evidence/summary.json")
    registry = extension("registry/summary.json")
    fleet = extension("fleet/summary.json")
    replay = extension("replay/summary.json")
    error = extension("error/receipt.json")
    pairs, suffix, positions = reconcile(summary, groups, registry, fleet, replay, error)
    for name, sha in replay["input_sha256"].items():
        if name not in ("observations.csv", "witnesses.json"):
            raise ValueError("invalid replay reference")
        require(base / "evidence" / name, sha)
    require(base / "error/Robust.lean", error["proof"])
    require(base / "evidence/observations.csv", error["observations"])
    require(base / "fleet/Identity.lean", fleet["proof"])
    require(base / "registry/comparisons.json", fleet["inputs"]["comparisons.json"])
    transition = load("rotation-transition/summary.json")
    require(base / "island/results.json", transition["island_results_sha256"])
    require(root / "rotation-transition/Observed.lean", transition["proof_sha256"])
    verify_lock(load("rotation-prospective-v2/protocol-lock.json"))
    impact = load("rotation-impact-complete/summary.json")
    check = load("rotation-impact-proof/receipt.json")
    for name, key in [
        ("summary.json", "summary_digest"),
        ("comparison.parquet", "comparison_digest"),
        ("cap_transitions.csv", "transitions_digest"),
    ]:
        require(root / "rotation-impact-complete" / name, check[key])
    require(root / "rotation-impact-proof/ImpactObserved.lean", check["proof_digest"])
    with duckdb.connect() as db:
        changed, supported = db.execute(
            """select count(*), countif(before_screen='conditional' and after_screen='conditional')
            from read_parquet(?) where (before_previous_period,before_previous_row)
            is distinct from (after_previous_period,after_previous_row)""",
            [str(root / "rotation-impact-complete/comparison.parquet")],
        ).fetchone()
    if changed != impact["predecessor_changed"]:
        raise ValueError("predecessor count")
    history = load("rotation-historical/summary.json")
    historic_replay = load("rotation-historical-replay/summary.json")
    require(root / "rotation-historical/observations.csv", historic_replay["observations_sha256"])
    if historic_replay["pairs"] != history["pairs"].get("separated", 0):
        raise ValueError("historical coverage")
    old = load("rotation-evidence-checked/summary.json")
    day = transition["five_airport_evidence_by_local_day"]
    report = f"""Private supplement · November 2023 through October 2026 · Release withheld

Of {pairs:,} Alaska-coded overlapping flight pairs, {suffix:,} have one matching registration and one AS-to-HA suffix substitution at distinct tracking addresses. Of those, {registry["position_witnesses"]:,} have separated observations within one minute. Across all patterns, {positions:,} pairs pass the position test, compared with {old["certified"]:,} in the earlier sample. Pairs can share flights. Missing tracking remains unresolved.

The fleet check compares {fleet["records"]} registrations with 2024 inventory serials and indexed FAA records. Lean checks the supplied identities, certificate windows and address comparisons. A continuous registration history and the actual assignment of a given flight remain unverified.

The recorded interisland suffix changed across April 21 and 22. Among {day["2026-04-21"]["denominator"]} records on April 21, the stricter tracking screen found {day["2026-04-21"].get("suffix", 0)} unique suffix substitutions. Among {day["2026-04-22"]["denominator"]} on April 22 it found {day["2026-04-22"].get("same", 0)} unique agreements. Coverage is selective. The reporting mechanism remains unknown.

Hypothetical relabeling changed {impact["predecessor_changed"]:,} candidate predecessor keys under earliest-start ordering among {impact["delayed_all"]:,} positive late-aircraft reports in the affected population. Only {supported:,} of those changes passed both conditional screens. Reported minutes were held fixed. Neither actual causes nor violations follow.

The additional historical tracking screen covered {sum(history["pairs"].values())} pairs involving Delta or Frontier. Its position replay was {historic_replay["status"]} with {historic_replay["pairs"]} certificates. The prospective twelve-month test remains pending."""
    out.mkdir(mode=0o700)
    with (out / "monthly.csv").open("x", newline="") as f:
        writer = csv.writer(f)
        keys = ["cases", "distinct", "suffix", "certified", "strict"]
        writer.writerow(["month", *keys])
        for month, g in sorted(groups.items()):
            writer.writerow([month, *(g[k] for k in keys)])
    (out / "results.md").write_text(report + "\n")
    page = (
        render(rows, report)
        .replace(
            "../rotation-evidence-checked/observations.csv", "../rotation-extended/evidence/observations.csv"
        )
        .replace("../rotation-error/Robust.lean", "../rotation-extended/error/Robust.lean")
    )
    links = '<p><a href="../rotation-extended/fleet/Identity.lean">Fleet proof</a> · <a href="../rotation-transition/summary.json">Transition coverage</a> · <a href="../rotation-impact-complete/cap_transitions.csv">Delay sensitivity</a> · <a href="../rotation-historical/summary.json">Historical coverage</a> · <a href="../rotation-audit/index.html">Previous edition</a></p>'
    (out / "index.html").write_text(page.replace("</article>", "</article>" + links))
    for p in out.iterdir():
        hashes[str(p.relative_to(root))] = filehash(p)
    (out / "manifest.json").write_text(json.dumps(hashes, indent=2, sort_keys=True))


if __name__ == "__main__":
    os.umask(0o077)
    run(Path(sys.argv[1]))
