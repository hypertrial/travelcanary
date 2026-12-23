"""Generate kernel-checked integer witnesses from private airborne pair evidence."""

import os
import subprocess
import sys
from pathlib import Path

import duckdb

from aviation.archive import ROOT, filehash
from aviation.audit_sources import WINDOW, save
from scripts.rotation_verify import check_build


def generate(rows):
    for ma, ra, mb, rb, a, b, c, d in rows:
        if (
            ma not in WINDOW
            or mb not in WINDOW
            or any(type(v) is not int for v in (ra, rb, a, b, c, d))
            or min(ra, rb) < 2
        ):
            raise ValueError("invalid witness")
    yield """import Rotations
open Rotations
set_option maxHeartbeats 2000000
set_option maxRecDepth 8192
abbrev Pair := Int × Int × Int × Int
def conflict (p : Pair) : Bool :=
  decide (p.2.1 > p.2.2.1 + 2 ∧ p.2.2.2 > p.1 + 2)
theorem sound (ps : List Pair) (h : ps.all conflict = true) (p : Pair) (hp : p ∈ ps)
    (a b c d : Int) (ha : a ≤ p.1 + 1) (hb : p.2.1 - 1 ≤ b)
    (hc : c ≤ p.2.2.1 + 1) (hd : p.2.2.2 - 1 ≤ d) : ¬ (b ≤ c ∨ d ≤ a) := by
  have he := List.all_eq_true.mp h p hp
  simp only [conflict, decide_eq_true_eq] at he
  exact incompatible _ _ _ _ _ _ _ _ he.1 he.2 ha hb hc hd
#print axioms sound
"""
    for i in range(0, len(rows), 64):
        records = rows[i : i + 64]
        yield f"def batch{i} : List Pair := [\n"
        yield ",\n".join(
            f"  /- {ma} row {ra}, {mb} row {rb} -/ ({a},{b},{c},{d})"
            for ma, ra, mb, rb, a, b, c, d in records
        )
        yield f"]\ntheorem checked{i} : batch{i}.all conflict = true := by decide\n"


def certify(work, lean):
    if work.is_relative_to(ROOT) or work.stat().st_mode & 0o077:
        raise ValueError("private directory required")
    check_build()
    src = work / "air_evidence.parquet"
    with duckdb.connect() as db:
        rows = db.execute(
            """select a_month,a_row,b_month,b_row,a_start,a_end,b_start,b_end
        from read_parquet(?) order by 1,2,3,4""",
            [str(src)],
        ).fetchall()
    if not rows:
        raise ValueError("No evidence")
    path = work / "AirProof.lean"
    path.write_text("".join(generate(rows)))
    run = subprocess.run(
        [lean, str(path)],
        env=dict(os.environ, LEAN_PATH=str(ROOT / "proofs/.lake/build/lib/lean")),
        capture_output=True,
        text=True,
        timeout=300,
    )
    if run.returncode or "sorry" in run.stdout or "sorry" in run.stderr:
        raise ValueError((run.stdout + run.stderr)[:800])
    save(
        work / "air-proof.json",
        dict(
            pairs=len(rows),
            evidence=filehash(src),
            proof=filehash(path),
            theorem=filehash(ROOT / "proofs/Rotations.lean"),
            axioms=run.stdout,
        ),
    )
    print(len(rows), run.stdout)


if __name__ == "__main__":
    os.umask(0o077)
    certify(Path(sys.argv[1]).resolve(), sys.argv[2])
