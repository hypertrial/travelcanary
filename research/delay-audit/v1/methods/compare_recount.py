"""Compare a fresh DuckDB recount with the retained carrier-month aggregates."""
import csv
import math
import sys
from pathlib import Path

def read(path):
    with path.open(newline="", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    keyed = {(r["month"], r["carrier"]): r for r in rows}
    if len(keyed) != len(rows) or len(rows) != 503:
        raise ValueError(f"{path} does not contain 503 unique carrier-months")
    return keyed

old = read(Path(__file__).parent / "data/carrier_month.csv")
new = read(Path(sys.argv[1]))
for key, expected in old.items():
    actual = new[key]
    if actual.keys() != expected.keys():
        raise ValueError(f"Different columns for {key}")
    for col, value in expected.items():
        if col.startswith("prorated_"):
            same = math.isclose(float(value), float(actual[col]), rel_tol=0, abs_tol=1e-6)
        else:
            same = value == actual[col]
        if not same:
            raise ValueError((key, col, value, actual[col]))
print("All 503 carrier-months agree within the stated precision.")
