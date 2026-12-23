"""Cross-check distinct arithmetic inputs against Lean, Python and Z3."""

import json
import subprocess

import z3

from aviation.archive import ROOT, filehash

BINARY = ROOT / "proofs/.lake/build/bin/rotations"


RECEIPT = ROOT / "proofs/.lake/build/rotations-build.json"


def build_files():
    return {
        str(p.relative_to(ROOT)): filehash(p)
        for p in (
            BINARY,
            ROOT / "proofs/Rotations.lean",
            ROOT / "proofs/.lake/build/lib/lean/Rotations.olean",
            ROOT / "proofs/lean-toolchain",
            ROOT / "scripts/build-rotations",
        )
    }


def check_build():
    if json.loads(RECEIPT.read_bytes()) != build_files():
        raise ValueError("Rebuild rotations checker")


def solver_check():
    p, t, g, r, x, y, d, s, b = z3.Ints("p t g r x y d s b")
    cap = z3.If(p < p + t - g, p, p + t - g)
    solver = z3.Solver()
    solver.add(
        r > 0,
        t >= 0,
        z3.Or(
            (r <= z3.If(cap > 0, cap, 0)) != z3.And(p >= r, t >= z3.If(g - p + r > 0, g - p + r, 0)),
            (x - y > 1) != (x > y + 1),
            (d + s - b >= 30) != (d + s >= b + 30),
        ),
    )
    if solver.check() != z3.unsat:
        raise ValueError("solver disagreement")


def check_rows(cursor, binary=BINARY):
    count = 0
    while rows := cursor.fetchmany(30000):
        data = "".join(" ".join(map(str, row)) + "\n" for row in rows)
        result = subprocess.run([binary], input=data, text=True, capture_output=True, check=True, timeout=60)
        for (p, t, g, r, d, s, b, x, y), line in zip(rows, result.stdout.splitlines(), strict=True):
            if list(map(int, line.split())) != [
                max(0, min(p, p + t - g)),
                max(0, g - p + r),
                d + s - b,
                x - y,
            ]:
                raise ValueError("Lean disagreement")
            count += 1
    return count


def verify(db):
    check_build()
    solver_check()
    return {
        "attribution": check_rows(
            db.execute("""select distinct p,30,g,r,0,0,0,0,0 from pairs
        where screen in ('within_cap','above_previous')""")
        ),
        "movement": check_rows(db.execute("select distinct 0,0,0,0,0,0,0,prior_max,latest from movement")),
        "schedule": check_rows(
            db.execute(
                "select distinct 0,0,0,0,2*DepDelay,2*ActualElapsedTime,(2*prior_median_minutes)::int,0,0 from matched"
            )
        ),
    }
