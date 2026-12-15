"""Recompute evidence and the matched descriptive study from an extracted kit."""

import json
from pathlib import Path

from aviation import analysis, verify
from aviation.archive import CAUSES, filehash

for line in Path("SHA256SUMS").read_text().splitlines():
    checksum, name = line.split("  ", 1)
    target = Path(name)
    if target.resolve().parent.is_relative_to(Path.cwd()) and not target.is_symlink():
        if filehash(target) == checksum:
            continue
    raise SystemExit(f"Invalid kit entry {name}")

files = sorted(Path("evidence").glob("*.json"))
if not files:
    raise SystemExit("No observations in this kit")
count = verify.replay(files, complete=True)
coverage = {c["month"]: c for c in json.loads(Path("coverage.json").read_bytes())}
rows = []
for file in files:
    evidence = json.loads(file.read_bytes())
    r = evidence["input"]
    source = evidence["source"]["type"]
    if file.stem != evidence["digest"] or source not in ("report", "baseline"):
        raise SystemExit("Invalid evidence label")
    expected = "available" if source == "report" else "baseline"
    if coverage[r["month"]]["report"] != expected:
        raise SystemExit("Evidence and coverage differ")
    for policy, model in evidence["models"].items():
        if (Path("queries") / file.stem / (policy + ".smt2")).read_text() != model["smtlib"]:
            raise SystemExit("Standalone query differs from the recomputed model")
    implied = verify.late(r)
    rows.append(
        {
            "month": r["month"],
            "carrier": r["carrier"],
            "impliedLate": implied,
            "gap": implied - sum(r[k] for k in CAUSES),
            "source": source,
            "checks": {"counts": evidence["models"]["counts"]["status"]},
        }
    )
if len({(r["month"], r["carrier"]) for r in rows}) != len(rows):
    raise SystemExit("Duplicate carrier-month")
if analysis.study(rows) != json.loads(Path("study.json").read_bytes()):
    raise SystemExit("Recomputed comparison differs from study")
print(f"Replayed {count} observations with three models each and reproduced the matched study.")
