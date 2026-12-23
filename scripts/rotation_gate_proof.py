"""Witness why each rejected recorded-order scenario fails strict disjointness."""

import csv
import json
import os
import subprocess
import sys
from pathlib import Path

from aviation.archive import ROOT, filehash


def run(folder, out):
    if out.is_relative_to(ROOT):
        raise ValueError("private output required")
    report = json.loads((folder / "summary.json").read_bytes())
    path = folder / "conflicts.csv"
    if filehash(path) != report["files"][path.name]:
        raise ValueError("changed exclusions")
    with path.open() as f:
        rows = list(csv.DictReader(f))
    if (
        not rows
        or len(rows) != report["rejected"]
        or len({(r["tail"], r["scenario"]) for r in rows}) != len(rows)
    ):
        raise ValueError("exclusion coverage")
    subprocess.run([ROOT / "scripts/build-orders"], check=True, timeout=300)
    out.mkdir(mode=0o700)
    proof = out / "Gate.lean"
    source = ["import Orders", "open Orders"]
    for i, r in enumerate(rows):
        a, b, c, d = [int(r[k]) for k in ("start_a", "finish_a", "start_b", "finish_b")]
        source.append(
            f"theorem rejected{i} : ¬feasible [({a},{b}),({c},{d})] ∧ ¬feasible [({c},{d}),({a},{b})] := by decide"
        )
        source.append(f"#print axioms rejected{i}")
    proof.write_text("\n".join(source) + "\n")
    (lean,) = (ROOT / ".tools/lean").glob("lean-4.35.0-*/bin/lean")
    result = subprocess.run(
        [lean, "-DwarningAsError=true", proof],
        env=dict(os.environ, LEAN_PATH=str(ROOT / "proofs/.lake/build/lib/lean")),
        capture_output=True,
        text=True,
        timeout=240,
    )
    if result.returncode or result.stdout.splitlines() != [
        f"'rejected{i}' does not depend on any axioms" for i in range(len(rows))
    ]:
        raise ValueError((result.stdout + result.stderr)[:600])
    receipt = dict(
        rejected=len(rows),
        model=filehash(ROOT / "proofs/Orders.lean"),
        proof=filehash(proof),
        conflicts=filehash(path),
    )
    (out / "receipt.json").write_text(json.dumps(receipt, indent=2))
    print(receipt)


if __name__ == "__main__":
    os.umask(0o077)
    run(*(Path(x).resolve() for x in sys.argv[1:]))
