"""Recheck position separation under simultaneous clock and latitude errors."""

import json
import os
import subprocess
import sys
from pathlib import Path

import z3

from aviation.archive import ROOT, filehash
from scripts.rotation_tracking_proof import read_rows


def solver_check():
    a, b, t, u, x, y, s, r = z3.Ints("a b t u x y s r")
    solver = z3.Solver()
    solver.add(z3.Abs(a - b) > 2_000_000_000, z3.Abs(t - u) <= 60_000_000)
    for left, right, bound in [
        (a, x, 100_000_000),
        (b, y, 100_000_000),
        (t, s, 60_000_000),
        (u, r, 60_000_000),
    ]:
        solver.add(z3.Abs(left - right) <= bound)
    solver.add(500 * z3.Abs(s - r) >= 110 * z3.Abs(x - y))
    if solver.check() != z3.unsat:
        raise ValueError("speed model not excluded")


def generate(rows):
    yield """
open PositionError
set_option maxRecDepth 8192
set_option maxHeartbeats 2000000
abbrev PointPair := Int × Int × Int × Int
def test (p : PointPair) := decide (screen p.1 p.2.1 p.2.2.1 p.2.2.2)
theorem bridge (ps : List PointPair) (ok : ps.all test = true)
    (p : PointPair) (hp : p ∈ ps) (x y s r : Int)
    (ha : (x - p.1).natAbs ≤ 100000000) (hb : (y - p.2.1).natAbs ≤ 100000000)
    (ht : (s - p.2.2.1).natAbs ≤ 60000000) (hu : (r - p.2.2.2).natAbs ≤ 60000000) :
    500 * (s - r).natAbs < 110 * (x - y).natAbs := by
  have h := List.all_eq_true.mp ok p hp
  simp only [test, decide_eq_true_eq] at h
  exact robust _ _ _ _ _ _ _ _ h ha hb ht hu
#print axioms bridge
"""
    for i in range(0, len(rows), 64):
        yield f"def points{i} : List PointPair := [\n"
        yield ",\n".join(str(row[2:]) for row in rows[i : i + 64])
        yield f"]\ntheorem checked{i} : points{i}.all test = true := by decide\n#print axioms checked{i}\n"


def run(source, out):
    if out.resolve().is_relative_to(ROOT):
        raise ValueError("private output required")
    solver_check()
    rows = read_rows(source)
    model = ROOT / "proofs/PositionError.lean"
    out.mkdir(mode=0o700)
    proof = out / "Robust.lean"
    proof.write_text(model.read_text() + "".join(generate(rows)))
    (lean,) = (ROOT / ".tools/lean").glob("lean-4.35.0-*/bin/lean")
    result = subprocess.run(
        [lean, "-DwarningAsError=true", proof], check=True, capture_output=True, text=True, timeout=300
    )
    reports = result.stdout.splitlines()
    if len(reports) != 1 + (len(rows) + 63) // 64 or any(
        "sorry" in line or "native" in line for line in reports
    ):
        raise ValueError("unverified theorem")
    receipt = dict(
        pairs=len(rows),
        model=filehash(model),
        observations=filehash(source),
        proof=filehash(proof),
        axioms=reports,
        z3="unsat",
    )
    (out / "receipt.json").write_text(json.dumps(receipt, indent=2))
    print(len(rows), "pairs checked")


if __name__ == "__main__":
    os.umask(0o077)
    run(*map(Path, sys.argv[1:]))
