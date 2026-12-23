"""Compile a Lean certificate for encoded ADS-B observation pairs.

This checks arithmetic on supplied observations, not CSV parsing, airport-region
membership, address ownership, flight identity, BTS records, or source accuracy.
The physical conclusion assumes correct positions and UTC times, at least 110 km
per degree of latitude, and a maximum ground speed of 350 m/s. Distinct ICAO
addresses alone do not prove distinct physical aircraft.
"""

import argparse
import csv
import os
import platform
import re
import subprocess
import tempfile
from decimal import Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FIELDS = ("case_id", "icao_a", "icao_b", "time_a", "time_b", "lat_a", "lon_a", "lat_b", "lon_b")
NUMBER = re.compile(r"[+-]?\d{1,12}(?:\.\d{1,9})?\Z")
ICAO = re.compile(r"[0-9a-fA-F]{6}\Z")


def scaled(text, scale, limit=None):
    if not NUMBER.fullmatch(text):
        raise ValueError("Invalid decimal value")
    value = Decimal(text)
    if limit is not None and abs(value) > limit:
        raise ValueError("Coordinate out of range")
    exact = value * scale
    if exact != exact.to_integral_value():
        raise ValueError("Too many decimal places")
    return int(exact)


def read_rows(path):
    rows = []
    with Path(path).open(newline="", encoding="utf-8") as source:
        reader = csv.DictReader(source)
        if (
            reader.fieldnames is None
            or len(set(reader.fieldnames)) != len(reader.fieldnames)
            or not set(FIELDS) <= set(reader.fieldnames)
        ):
            raise ValueError("Missing or duplicate CSV columns")
        for row in reader:
            if None in row or any(row.get(k) is None for k in FIELDS) or not row["case_id"].strip():
                raise ValueError("Malformed CSV row")
            a, b = row["icao_a"], row["icao_b"]
            if not ICAO.fullmatch(a) or not ICAO.fullmatch(b):
                raise ValueError("Invalid ICAO address")
            t1, t2 = (scaled(row[k], 1_000_000) for k in ("time_a", "time_b"))
            if t1 < 0 or t2 < 0:
                raise ValueError("Negative UTC timestamp")
            lat1, lat2 = (scaled(row[k], 1_000_000_000, 90) for k in ("lat_a", "lat_b"))
            for k in ("lon_a", "lon_b"):
                scaled(row[k], 1_000_000_000, 180)
            rows.append((int(a, 16), int(b, 16), lat1, lat2, t1, t2))
    if not rows:
        raise ValueError("No observation pairs")
    return rows


def generate(rows):
    yield """import Tracking
open Tracking
set_option maxRecDepth 8192
set_option maxHeartbeats 2000000
abbrev Pair := Nat × Nat × Int × Int × Int × Int
def valid (p : Pair) : Bool :=
  decide (p.1 ≠ p.2.1 ∧ separated p.2.2.1 p.2.2.2.1 p.2.2.2.2.1 p.2.2.2.2.2)
theorem sound (ps : List Pair) (h : ps.all valid = true) (p : Pair) (hp : p ∈ ps)
    (same : Prop)
    (speed : same → 110 * (p.2.2.1 - p.2.2.2.1).natAbs ≤
      350 * (p.2.2.2.2.1 - p.2.2.2.2.2).natAbs) : ¬ same := by
  have he := List.all_eq_true.mp h p hp
  simp only [valid, decide_eq_true_eq] at he
  exact incompatible _ _ _ _ he.2 same speed
#print axioms sound
"""
    for i in range(0, len(rows), 64):
        yield f"def batch{i} : List Pair := [\n"
        yield ",\n".join("  (" + ", ".join(map(str, row)) + ")" for row in rows[i : i + 64])
        yield f"]\ntheorem checked{i} : batch{i}.all valid = true := by decide\n"


def certify(csv_path, output):
    csv_path, output = Path(csv_path).resolve(), Path(output).resolve()
    if csv_path == output:
        raise ValueError("Output must differ from input")
    rows = read_rows(csv_path)
    platforms = {
        ("Darwin", "arm64"): "darwin_aarch64",
        ("Linux", "x86_64"): "linux",
        ("Linux", "aarch64"): "linux_aarch64",
        ("Linux", "arm64"): "linux_aarch64",
    }
    target = platforms.get((platform.system(), platform.machine()))
    if target is None:
        raise ValueError("Unsupported Lean platform")
    subprocess.run([ROOT / "scripts/build-tracking"], check=True, capture_output=True, text=True, timeout=300)
    lean = ROOT / f".tools/lean/lean-4.35.0-{target}/bin/lean"
    env = dict(os.environ, LEAN_PATH=str(ROOT / "proofs/.lake/build/lib/lean"))
    with tempfile.NamedTemporaryFile(
        mode="w", encoding="utf-8", suffix=".lean", dir=output.parent, delete=False
    ) as tmp:
        name = Path(tmp.name)
        try:
            tmp.writelines(generate(rows))
        except BaseException:
            name.unlink(missing_ok=True)
            raise
    try:
        result = subprocess.run([lean, str(name)], env=env, capture_output=True, text=True, timeout=300)
        if result.returncode or "sorry" in result.stdout + result.stderr:
            raise ValueError("Lean certificate rejected: " + (result.stdout + result.stderr)[:1200])
        name.replace(output)
    finally:
        name.unlink(missing_ok=True)
    return len(rows)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("csv", type=Path)
    parser.add_argument("output", type=Path, help="generated, kernel-checked Lean source")
    args = parser.parse_args()
    print(f"Certified {certify(args.csv, args.output)} observation pairs")


if __name__ == "__main__":
    main()
