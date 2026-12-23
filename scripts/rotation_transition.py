"""Reconcile and certify the recorded April interisland suffix transition privately."""

import csv
import json
import os
import subprocess
import sys
from collections import Counter
from pathlib import Path

import duckdb

from aviation.archive import ROOT, filehash

EIGHT = frozenset(("HNL", "OGG", "KOA", "LIH", "ITO", "JHM", "MKK", "LNY"))
FIVE = frozenset(("HNL", "OGG", "KOA", "LIH", "ITO"))
DAYS = ("2026-04-21", "2026-04-22")
MODEL = ROOT / "proofs/Transition.lean"


def classify(tail):
    if not tail:
        return "missing"
    if tail.endswith("AS"):
        return "AS"
    if tail.endswith("HA"):
        return "HA"
    return "other"


def scope(origin, dest):
    a, b = origin in EIGHT, dest in EIGHT
    return "interisland" if a and b and origin != dest else "one_island" if a != b else "other"


def reconcile(rows, csv_path):
    observed = Counter((d, c, o, t, scope(o, t), classify(tail)) for _, d, c, o, t, tail in rows)
    expected = Counter()
    with csv_path.open(newline="") as f:
        for r in csv.DictReader(f):
            if r["date"] in DAYS:
                key = (r["date"], r["carrier"], r["origin"], r["destination"], r["scope"], r["suffix"])
                n = int(r["records"])
                if n <= 0 or key in expected:
                    raise ValueError("invalid or duplicate cutover group")
                expected[key] = n
    if observed != expected:
        raise ValueError(
            f"cutover mismatch: {sum((observed - expected).values())} extra, "
            f"{sum((expected - observed).values())} missing"
        )
    return sum(observed.values())


def evidence(rows, results):
    # The independent trace process has an eligibility and archive-availability filter.
    # No detail means outside that reported evidence population, not a missing trace hit.
    selected = {
        leg: (d, tail) for leg, d, c, o, t, tail in rows if c == "AS" and o in FIVE and t in FIVE and o != t
    }
    by_day = {d: Counter(denominator=sum(day == d for day, _ in selected.values())) for d in DAYS}
    seen = set()
    for item in results["details"]:
        _, leg, tail, hits, _, result = item
        if leg not in selected:
            continue
        if leg in seen or selected[leg][1] != tail:
            raise ValueError("duplicate or inconsistent evidence leg")
        seen.add(leg)
        day = selected[leg][0]
        actual = (
            "absent"
            if not hits
            else "ambiguous"
            if len(hits) > 1
            else "same"
            if hits[0][1] == tail
            else "suffix"
            if tail and tail.endswith("AS") and hits[0][1] == tail[:-2] + "HA"
            else "other"
        )
        if actual != result:
            raise ValueError("inconsistent evidence classification")
        by_day[day][actual] += 1
    for counts in by_day.values():
        counts["not_in_results"] = counts["denominator"] - sum(
            v for k, v in counts.items() if k != "denominator"
        )
        counts["reported_details"] = counts["denominator"] - counts["not_in_results"]
    return {d: dict(c) for d, c in by_day.items()}


def generate(rows):
    values = []
    for _, day, carrier, origin, dest, tail in rows:
        if carrier == "AS" and origin in EIGHT and dest in EIGHT and origin != dest:
            values.append((DAYS.index(day), {"AS": 0, "HA": 1, "missing": 2, "other": 3}[classify(tail)]))
    if not values:
        raise ValueError("empty transition population")
    return (
        "import Transition\nopen Transition\nset_option maxRecDepth 8192\n"
        "def observed : List Row := [\n"
        + ",\n".join(f"  ⟨{d}, {s}⟩" for d, s in values)
        + "\n]\ntheorem checked : certified observed = true := by decide\n"
        "theorem all_rows : ∀ r ∈ observed, valid r = true := universal observed checked\n"
        "theorem both_days : (∃ r ∈ observed, r.day = 0) ∧ (∃ r ∈ observed, r.day = 1) := "
        "nonempty_days observed checked\n#print axioms all_rows\n#print axioms both_days\n"
    ), len(values)


def run(work, cutover, out, lean, island=None):
    if out.resolve().is_relative_to(ROOT.resolve()) or out.resolve().is_relative_to(work.resolve()):
        raise ValueError("private output outside repository and input required")
    parquet = work / "2026-04.parquet"
    if filehash(parquet) != json.loads((work / "2026-04.json").read_bytes())[1]:
        raise ValueError("parquet hash mismatch")
    with duckdb.connect() as db:
        rows = db.execute(
            """select period||'_'||csv_row, FlightDate::varchar, Reporting_Airline,
            Origin, Dest, Tail_Number from read_parquet(?) where FlightDate in
            ('2026-04-21', '2026-04-22') order by period,csv_row""",
            [str(parquet)],
        ).fetchall()
    if len({r[0] for r in rows}) != len(rows):
        raise ValueError("duplicate leg identifiers")
    reconciled = reconcile(rows, cutover / "daily_routes.csv")
    proof, count = generate(rows)
    out.mkdir(mode=0o700, parents=True, exist_ok=False)
    (out / "Observed.lean").write_text(proof)
    env = dict(os.environ, LEAN_PATH=str(out))
    subprocess.run([str(lean), "-o", str(out / "Transition.olean"), str(MODEL)], check=True, timeout=180)
    result = subprocess.run(
        [str(lean), str(out / "Observed.lean")],
        env=env,
        text=True,
        capture_output=True,
        timeout=180,
        check=True,
    )
    if result.stdout.splitlines() != [
        f"'{name}' depends on axioms: [propext, Quot.sound]" for name in ("all_rows", "both_days")
    ]:
        raise ValueError("unexpected transition proof axioms")
    counts = Counter(
        (d, classify(tail))
        for _, d, c, o, t, tail in rows
        if c == "AS" and o in EIGHT and t in EIGHT and o != t
    )
    summary = {
        "population": "all normalized AS interisland records, including cancellations and diversions",
        "eight_airports": sorted(EIGHT),
        "five_airports": sorted(FIVE),
        "cutover_rows_reconciled": reconciled,
        "certified_rows": count,
        "suffix_by_day": {
            d: dict(Counter({s: n for (day, s), n in counts.items() if day == d})) for d in DAYS
        },
        "parquet_sha256": filehash(parquet),
        "cutover_sha256": filehash(cutover / "daily_routes.csv"),
        "model_sha256": filehash(MODEL),
        "proof_sha256": filehash(out / "Observed.lean"),
        "lean_axioms": result.stdout.strip(),
    }
    if island:
        summary["five_airport_evidence_by_local_day"] = evidence(rows, json.loads(island.read_bytes()))
        summary["island_results_sha256"] = filehash(island)
    (out / "summary.json").write_text(json.dumps(summary, indent=2) + "\n")
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    os.umask(0o077)
    if len(sys.argv) not in (5, 6):
        raise SystemExit("usage: rotation_transition WORK CUTOVER PRIVATE_OUTPUT LEAN [ISLAND_RESULTS]")
    args = [Path(x).resolve() for x in sys.argv[1:]]
    run(*args)
