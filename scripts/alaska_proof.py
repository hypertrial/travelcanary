"""Certify arithmetic consequences of independently classified Alaska observations.

Input counts and observation dates are assertions, not source-level evidence. In
particular, this tool cannot establish that confirmation was independent.
"""

import argparse
import hashlib
import json
import os
import platform
import subprocess
from pathlib import Path

import z3

ROOT = Path(__file__).resolve().parents[1]
MODEL = ROOT / "proofs/alaska/Model.lean"
POPULATIONS = {"pairs": 952, "mainland": 1298, "before": 865, "after": 433}
FIELDS = ("population", "confirmed", "wrong", "unresolved")


def validate(data):
    if not isinstance(data, dict) or set(data) != {"groups", "old_days", "new_days"}:
        raise ValueError("Expected groups, old_days, and new_days")
    groups = data["groups"]
    if not isinstance(groups, dict) or set(groups) != set(POPULATIONS):
        raise ValueError("Unexpected groups")
    for name, population in POPULATIONS.items():
        row = groups[name]
        if not isinstance(row, dict) or set(row) != set(FIELDS):
            raise ValueError(f"Invalid fields: {name}")
        if any(type(row[k]) is not int or row[k] < 0 for k in FIELDS):
            raise ValueError(f"Invalid count: {name}")
        if row["population"] != population or sum(row[k] for k in FIELDS[1:]) != population:
            raise ValueError(f"Population or accounting mismatch: {name}")
    for field in FIELDS:
        if groups["before"][field] + groups["after"][field] != groups["mainland"][field]:
            raise ValueError(f"Period accounting mismatch: {field}")
    for name in ("old_days", "new_days"):
        days = data[name]
        if not isinstance(days, list) or any(type(day) is not int or not 1 <= day <= 30 for day in days):
            raise ValueError(f"Invalid observation days: {name}")
    possible = [
        d
        for d in range(1, 32)
        if all(o < d for o in data["old_days"]) and all(d <= n for n in data["new_days"])
    ]
    return possible


def summarize(data, days):
    return {
        "groups": {
            name: {
                **row,
                "worst_case_adverse": row["wrong"] + row["unresolved"],
                "worst_case_strictly_below_one_percent": 100 * (row["wrong"] + row["unresolved"])
                < row["population"],
            }
            for name, row in data["groups"].items()
        },
        "possible_transition_days": days,
        "unique_transition_day": days[0] if len(days) == 1 else None,
    }


def check_z3(data, summary):
    # Independently check the pair classification truth table for all inputs.
    a, b = z3.Ints("leg_a leg_b")
    confirmed, wrong, unresolved, ambiguous = range(4)
    pair = z3.If(
        z3.Or(a == wrong, b == wrong),
        wrong,
        z3.If(z3.And(a == confirmed, b == confirmed), confirmed, unresolved),
    )
    solver = z3.Solver()
    solver.add(a >= 0, a <= ambiguous, b >= 0, b <= ambiguous)
    solver.add(
        z3.Or(
            (pair == wrong) != z3.Or(a == wrong, b == wrong),
            (pair == confirmed) != z3.And(a == confirmed, b == confirmed),
            (pair == unresolved)
            != z3.And(a != wrong, b != wrong, z3.Not(z3.And(a == confirmed, b == confirmed))),
        )
    )
    if solver.check() != z3.unsat:
        raise ValueError("Z3 pair classification disagreement or inconclusive")
    # Compare independently constructed integer constraints, rather than floats.
    for name, row in data["groups"].items():
        solver = z3.Solver()
        actual = z3.Int("actual_" + name)
        solver.add(actual >= 0, actual <= row["wrong"] + row["unresolved"], 100 * actual >= row["population"])
        result = solver.check()
        if result not in (z3.sat, z3.unsat):
            raise ValueError(f"Z3 inconclusive: {name}")
        if (result == z3.unsat) != summary["groups"][name]["worst_case_strictly_below_one_percent"]:
            raise ValueError(f"Z3 disagreement: {name}")
    d = z3.Int("transition_day")
    solver = z3.Solver()
    solver.add(d >= 1, d <= 31)
    solver.add(*(d > old for old in data["old_days"]))
    solver.add(*(d <= new for new in data["new_days"]))
    solver.add(z3.And(*(d != day for day in summary["possible_transition_days"])))
    if solver.check() != z3.unsat:
        raise ValueError("Z3 transition disagreement or inconclusive")
    for day in summary["possible_transition_days"]:
        solver = z3.Solver()
        solver.add(d == day, d >= 1, d <= 31)
        solver.add(*(d > old for old in data["old_days"]))
        solver.add(*(d <= new for new in data["new_days"]))
        if solver.check() != z3.sat:
            raise ValueError("Z3 transition membership disagreement or inconclusive")


def lean_source(data, summary):
    lines = [MODEL.read_text(), "open Alaska", "set_option maxRecDepth 8192"]
    for name, row in data["groups"].items():
        nums = ", ".join(str(row[k]) for k in FIELDS)
        lines.append(f"def {name} : Counts := ⟨{nums}⟩")
        lines.append(f"theorem {name}_accounted : accounted {name} := by unfold accounted; decide")
        proposition = f"belowOnePercent {name}"
        if not summary["groups"][name]["worst_case_strictly_below_one_percent"]:
            proposition = "¬ " + proposition
        lines.append(f"theorem {name}_bound : {proposition} := by unfold belowOnePercent; decide")
    for field in FIELDS:
        lines.append(
            f"theorem period_{field} : before.{field} + after.{field} = mainland.{field} := by decide"
        )
    old = ", ".join(map(str, data["old_days"]))
    new = ", ".join(map(str, data["new_days"]))
    days = ", ".join(map(str, summary["possible_transition_days"]))
    lines.extend(
        [
            f"def oldDays : List Nat := [{old}]",
            f"def newDays : List Nat := [{new}]",
            f"def possibleDays : List Nat := [{days}]",
            "theorem transition_complete : ∀ d, possible oldDays newDays d ↔ d ∈ possibleDays := by",
            "  intro d",
            "  simp [possible, oldDays, newDays, possibleDays]",
            "  all_goals omega",
            "#print axioms transition_complete",
        ]
    )
    return "\n".join(lines) + "\n"


def certify(input_path, output):
    input_path, output = input_path.resolve(), output.resolve()
    if output.is_relative_to(ROOT) or input_path.is_relative_to(output) or output == input_path:
        raise ValueError("Output must be a separate private directory")
    raw = input_path.read_bytes()
    data = json.loads(raw)
    days = validate(data)
    summary = summarize(data, days)
    check_z3(data, summary)
    targets = {
        ("Darwin", "arm64"): "darwin_aarch64",
        ("Linux", "x86_64"): "linux",
        ("Linux", "aarch64"): "linux_aarch64",
    }
    target = targets.get((platform.system(), platform.machine()))
    if target is None:
        raise ValueError("Unsupported Lean platform")
    lean = ROOT / f".tools/lean/lean-4.35.0-{target}/bin/lean"
    output.mkdir(mode=0o700, parents=True, exist_ok=False)
    source = output / "AlaskaCertificate.lean"
    source.write_text(lean_source(data, summary))
    result = subprocess.run(
        [lean, "-DwarningAsError=true", source], capture_output=True, text=True, timeout=300
    )
    (output / "lean.log").write_text(result.stdout + result.stderr)
    if result.returncode or "sorry" in result.stdout + result.stderr:
        raise ValueError("Lean certificate rejected: " + (result.stdout + result.stderr)[:1200])
    summary.update(
        {
            "input_sha256": hashlib.sha256(raw).hexdigest(),
            "model_sha256": hashlib.sha256(MODEL.read_bytes()).hexdigest(),
            "certificate_sha256": hashlib.sha256(source.read_bytes()).hexdigest(),
            "lean": "checked",
            "z3": "checked",
            "z3_version": z3.get_version_string(),
            "scope": "Conditional on supplied aggregate classifications and observation dates; source correctness and independent evidence are not established.",
        }
    )
    (output / "proof.json").write_text(json.dumps(summary, indent=2) + "\n")
    return summary


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    os.umask(0o077)
    print(json.dumps(certify(args.input, args.output)))


if __name__ == "__main__":
    main()
