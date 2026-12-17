"""Exact flight-equivalent models, also shipped in the standalone replay kit."""

from __future__ import annotations

import json
import subprocess
from fractions import Fraction
from pathlib import Path

import z3

from .archive import FIELDS, ROOT, canonical, digest, validate_input
from .policy import accepted

PROOF_NAMES = (
    "late_zero_conflict",
    "return_status_conflict",
    "southwest_ahead",
    "united_ahead",
    "all_scenarios",
    "no_ties",
    "feasibility",
    "feasible_iff_attainable",
    "timing_identity",
    "rounding_bound",
    "rounding_bound_reverse",
    "allocation_conservation",
    "population_conservation",
    "fractional_ranking",
    "fractional_ranking_le",
    "aggregate_lower",
    "aggregate_upper",
    "flight_delay_identity",
)
POLICIES = ("counts", "wide", "percentages")
LEAN = ROOT / "proofs/.lake/build/bin/canary"
ASSUMPTIONS = [
    "Operating carrier, one flight month. On-time, cancelled, diverted and late are disjoint and exhaustive.",
    "Each late arrival contributes one unit across five causes. Counts are rounded once at the end.",
    "The standard allowance is half a unit per category. The wider scenario permits one unit.",
    "Percentage points are rounded to two decimals over scheduled operations. Both tie endpoints are admitted.",
    "Incompatibility is conditional. It establishes neither missing flights nor responsibility.",
]


def late(r):
    return r["scheduled"] - sum(r[k] for k in FIELDS[1:])


def interval_query(row, policy):
    """Exact integral endpoints after clearing the denominator. No quantization of inputs."""
    if policy not in POLICIES:
        raise ValueError("Unreviewed policy")
    causes = accepted(row["month"]).causes
    n = row["scheduled"]
    if policy == "percentages":
        bounds = [
            (max(0, (2 * p - 1) * n), (2 * p + 1) * n)
            for p in (int(row[k + "_pct"].replace(".", "")) for k in causes)
        ]
        scale = 20_000
    else:
        margin = 1 if policy == "counts" else 2
        bounds = [(max(0, 2 * row[k] - margin), 2 * row[k] + margin) for k in causes]
        scale = 2
    return [late(row) * scale, *(v for pair in bounds for v in pair)]


def exact(row, policy):
    """Independent rational endpoint computation, without SMT integer scaling."""
    causes = accepted(row["month"]).causes
    if policy == "percentages":
        centers = [Fraction(row[k + "_pct"]) * row["scheduled"] / 100 for k in causes]
        error = Fraction(row["scheduled"], 20000)
    else:
        centers = [Fraction(row[k]) for k in causes]
        error = Fraction(1, 2) if policy == "counts" else Fraction(1)
    possible = sum(max(0, c - error) for c in centers) <= late(row) <= sum(centers) + len(centers) * error
    return "SAT" if possible else "UNSAT"


def lean_batch(queries, executable=LEAN):
    if not queries:
        return []
    lines = [" ".join(map(str, q)) for q in queries]
    try:
        process = subprocess.run(
            [str(executable)],
            input="\n".join(lines) + "\n",
            text=True,
            capture_output=True,
            check=True,
            timeout=60,
        )
        results = process.stdout.upper().splitlines()
        if len(results) != len(lines) or not set(results) <= {"SAT", "UNSAT"}:
            raise ValueError("Malformed Lean checker output")
        return results
    except subprocess.TimeoutExpired:
        return ["TIMEOUT"] * len(lines)
    except (OSError, subprocess.CalledProcessError, ValueError):
        return ["ERROR"] * len(lines)


def smt(row, policy):
    """Use original flight units and separate real cause variables."""
    solver = z3.SolverFor("QF_LRA")
    solver.set(timeout=5000)
    keys = accepted(row["month"]).causes
    causes = z3.Reals(" ".join(keys))
    solver.add(sum(causes) == late(row))
    for key, x in zip(keys, causes, strict=True):
        solver.add(x >= 0)
        if policy == "percentages":
            difference = 100 * x - z3.RealVal(row[key + "_pct"]) * row["scheduled"]
            margin = z3.RealVal("0.005") * row["scheduled"]
        else:
            difference = x - row[key]
            margin = z3.RealVal("0.5" if policy == "counts" else "1")
        solver.add(-margin <= difference, difference <= margin)
    query = "(set-logic QF_LRA)\n" + solver.sexpr() + "(check-sat)\n"
    try:
        result = solver.check()
        if result == z3.unknown:
            return ("TIMEOUT" if "timeout" in solver.reason_unknown() else "UNKNOWN"), query
        return str(result).upper(), query
    except z3.Z3Exception:
        return "ERROR", query


def evaluate(rows):
    for row in rows:
        validate_input(row)
    queries = [interval_query(r, p) for r in rows for p in POLICIES]
    lean = iter(lean_batch(queries))
    answers = []
    for row in rows:
        outcome = {}
        for policy in POLICIES:
            reference = next(lean)
            verdict, query = smt(row, policy)
            python = exact(row, policy)
            if not row["scheduled"] and policy == "percentages":
                status = "UNAVAILABLE"
            elif verdict not in ("SAT", "UNSAT"):
                status = verdict
            elif reference not in ("SAT", "UNSAT"):
                status = reference
            elif python == reference == verdict:
                status = verdict
            else:
                status = "ERROR"
            outcome[policy] = {
                "status": status,
                "z3": verdict,
                "python": python,
                "lean": reference,
                "leanInput": interval_query(row, policy),
                "smtlib": query,
            }
        answers.append(outcome)
    return answers


def seal(record):
    return {**record, "digest": digest(canonical(record))}


def identity():
    from .archive import filehash

    return {
        "policy": "delay-v1",
        "lean": "4.35.0",
        "theorems": list(PROOF_NAMES),
        "z3": z3.get_version_string(),
        "ruleSource": filehash(ROOT / "aviation/policy.py"),
        "flightSource": filehash(ROOT / "aviation/flights.py"),
        "reportSource": filehash(ROOT / "aviation/reports.py"),
        "leanSource": filehash(ROOT / "proofs/TravelCanary.lean"),
        "modelSource": filehash(ROOT / "aviation/verify.py"),
        "analysisSource": filehash(ROOT / "aviation/analysis.py"),
        "leanDriver": filehash(ROOT / "proofs/Main.lean"),
    }


def read_evidence(path: Path):
    if path.is_symlink() or not path.is_file() or path.stat().st_size > 8 * 1024**2:
        raise ValueError("Unsafe evidence file")
    evidence = json.loads(path.read_bytes())
    supplied = evidence.pop("digest")
    if supplied != digest(canonical(evidence)) or evidence["version"] != "aviation/evidence-v1":
        raise ValueError("Evidence integrity or schema failure")
    if evidence["assumptions"] != ASSUMPTIONS or evidence["proof"]["policy"] != "delay-v1":
        raise ValueError("Unreviewed interpretation")
    from .analysis import reconcile, reliability

    if any(evidence["proof"].get(k) != v for k, v in identity().items()):
        raise ValueError("Proof source or version mismatch. Use the matching kit.")
    row = validate_input(evidence["input"])
    peers = evidence["peers"]
    if len({p["carrier"] for p in peers}) != len(peers) or not any(
        all(peer[k] == row[k] for k in ("carrier", *FIELDS)) for peer in peers
    ):
        raise ValueError("Inconsistent peer population")
    if evidence["reliability"] != reliability(row, peers):
        raise ValueError("Recomputed reliability claim differs")
    if evidence["flight"] != reconcile(row, evidence["flightInput"]):
        raise ValueError("Recomputed flight comparison differs")
    return evidence


def replay(files, *, complete=False):
    records = [read_evidence(p) for p in files]
    if complete:
        by_month = {}
        for record in records:
            r = record["input"]
            by_month.setdefault(r["month"], []).append({k: r[k] for k in ("carrier", *FIELDS)})
        for record in records:
            month = record["input"]["month"]
            if sorted(map(canonical, record["peers"])) != sorted(map(canonical, by_month[month])):
                raise ValueError("Peer population differs from the complete evidence set")
    answers = evaluate([r["input"] for r in records])
    for record, derived in zip(records, answers, strict=True):
        # Never run commands embedded in an untrusted document. Rebuild the exact query instead.
        if derived != record["models"]:
            raise ValueError("Recomputed claims differ from recorded evidence")
        if any(r["status"] not in ("SAT", "UNSAT", "UNAVAILABLE") for r in derived.values()):
            raise ValueError("Inconclusive checker results")
    return len(records)


def controls():
    """A bounded implementation cross-check and intentional false property."""
    x, y, d, e = z3.Reals("x y d e")
    for broken in (False, True):
        solver = z3.Solver()
        solver.add(
            x >= 0,
            y >= 0,
            d >= -z3.RealVal("0.5"),
            d <= z3.RealVal("0.5"),
            e >= -z3.RealVal("0.5"),
            e <= z3.RealVal("0.5"),
        )
        error = (x + d) + (y + e) - (x + y)
        solver.add(error > (0 if broken else 1))
        if solver.check() != (z3.sat if broken else z3.unsat):
            raise RuntimeError("Z3 control failure")
    if lean_batch([[1, 0, 1], [2, 0, 1], [0, 1, 0]]) != ["SAT", "UNSAT", "UNSAT"]:
        raise RuntimeError("Lean reference controls failed")
    print("Lean reference and Z3 positive and negative controls passed.")
