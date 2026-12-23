"""Generate private Lean certificates for the compressed suffix scenario."""

import os
import subprocess
import sys
from itertools import groupby
from pathlib import Path

from aviation.archive import ROOT, filehash
from aviation.audit_sources import save
from scripts.rotation_evidence import validate_air
from scripts.rotation_suffix import analyze
from scripts.rotations import connect

PRELUDE = """import Suffix
open Suffix
set_option maxHeartbeats 4000000
set_option maxRecDepth 65536
def ok : Int → Int → List Interval → Bool
  | _, _, [] => true
  | a, c, x :: xs =>
    decide ((if x.changed then a else c) ≤ x.start + 2) &&
    ok (max a x.finish) (if x.changed then max c x.finish else c) xs
theorem bridge (a c : Int) (xs : List Interval) (h : ok a c xs = true) : scan a c xs := by
  induction xs generalizing a c with
  | nil => exact True.intro
  | cons x xs ih =>
    simp only [ok, Bool.and_eq_true, decide_eq_true_eq] at h
    rw [scan]
    exact ⟨by split <;> simp_all, ih _ _ h.2⟩
#print axioms bridge
#print axioms Suffix.sound
"""


def compress(rows):
    for changed, block in groupby(rows, lambda r: r[2]):
        if changed:
            yield from block
        else:
            group = list(block)
            yield (min(r[0] for r in group), max(r[1] for r in group), False)


def generate(groups):
    yield PRELUDE
    for i, rows in enumerate(groups):
        if any(type(a) is not int or type(b) is not int or type(c) is not bool for a, b, c in rows):
            raise ValueError("invalid interval")
        # Each entire tail is checked together. No unchecked chunk transitions.
        yield f"def leg{i} : List Interval := [\n"
        yield ",\n".join(f"  ⟨{a},{b},{str(c).lower()}⟩" for a, b, c in rows)
        yield f"]\ntheorem checked{i} : ok 0 0 leg{i} = true := by decide\n"


def run(work, out, lean):
    if out.is_relative_to(ROOT) or out.is_relative_to(work):
        raise ValueError("use a new private folder")
    subprocess.run([ROOT / "scripts/build-suffix"], check=True, timeout=300)
    out.mkdir(mode=0o700)
    validate_air(work)
    with connect(work) as db:
        for name in ("times", "air_evidence"):
            db.from_parquet(str(work / f"{name}.parquet")).create_view(name)
        analyze(db, out)
        rows = db.execute("""select scenario_tail,start_air,end_air,scenario_tail<>Tail_Number changed
        from eligible where scenario_tail in (select distinct scenario_tail from eligible where scenario_tail<>Tail_Number)
        order by scenario_tail,start_air,end_air,period,csv_row""").fetchall()
        groups = []
        for _, group in groupby(rows, lambda r: r[0]):
            groups.append(list(compress(r[1:] for r in group)))
        if (
            not groups
            or sum(r[2] for g in groups for r in g)
            != db.execute("select count(*) from eligible where scenario_tail<>Tail_Number").fetchone()[0]
        ):
            raise ValueError("changed population")
        print(len(rows), len(groups), sum(map(len, groups)), max(map(len, groups)), flush=True)
        proof = out / "Scenario.lean"
        proof.write_text("".join(generate(groups)))
        result = subprocess.run(
            [lean, "-s262144", "-j2", str(proof)],
            env=dict(os.environ, LEAN_PATH=str(ROOT / "proofs/.lake/build/lib/lean")),
            capture_output=True,
            text=True,
            timeout=420,
        )
        if result.returncode or "sorry" in result.stdout + result.stderr:
            raise ValueError((result.stdout + result.stderr)[:1200])
        save(
            out / "receipt.json",
            dict(
                rows=len(rows),
                groups=len(groups),
                compressed=sum(map(len, groups)),
                proof=filehash(proof),
                model=filehash(ROOT / "proofs/Suffix.lean"),
                axioms=result.stdout,
            ),
        )


if __name__ == "__main__":
    os.umask(0o077)
    run(*(Path(x).resolve() for x in sys.argv[1:]))
