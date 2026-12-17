"""Regression of the signed-off research extract when present locally."""

import os
from collections import Counter
from pathlib import Path

from aviation.archive import BASE_SHA, DATA, ROOT, baseline
from aviation.verify import POLICIES, evaluate, late

path = Path(
    os.environ.get("TRAVELCANARY_BASELINE", ROOT.parent.parent / "Travel verification/carrier-months.csv")
)
if not path.exists() and "TRAVELCANARY_BASELINE" not in os.environ:
    path = DATA / "private" / "originals" / BASE_SHA
if not path.exists():
    print(
        "Baseline not installed. Supply TRAVELCANARY_BASELINE or import the pinned CSV before full verification."
    )
    raise SystemExit(1)
rows = [r for carriers in baseline(path).values() for r in carriers]
assert len(rows) == 125 and sum(r["scheduled"] for r in rows) == 5922035
models = evaluate(rows)
for policy, expected in zip(POLICIES, [8, 8, 1], strict=True):
    assert Counter(m[policy]["status"] for m in models) == {"SAT": 125 - expected, "UNSAT": expected}
failures = [r for r, m in zip(rows, models, strict=True) if m["counts"]["status"] == "UNSAT"]
assert {r["carrier"] for r in failures} == {"SOUTHWEST AIRLINES"}
assert [r["month"] for r in failures] == [f"2026-{i:02d}" for i in range(3, 11)]
assert all(m["counts"]["status"] == m["wide"]["status"] for m in models)
assert [
    (r["carrier"], r["month"])
    for r, m in zip(rows, models, strict=True)
    if m["percentages"]["status"] == "UNSAT"
] == [("SOUTHWEST AIRLINES", "2026-10")]
assert sum(late(r) for r in failures) == 268927
gaps = [
    late(r) - sum(r[k] for k in ("carrier_delay", "weather", "nas", "security", "late_aircraft"))
    for r in rows
    if r["carrier"] == "SOUTHWEST AIRLINES"
]
assert gaps == [0, 1, 20, 20, 19, 18, 26, 29, 13, 21] and sum(gaps[2:]) == 166
print("Pinned baseline verified: 125 observations, 375 checks, 8/8/1 incompatible, March–October gap 166.")
