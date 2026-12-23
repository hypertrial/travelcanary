"""Independently audit conditional cap and turn ranges against recorded scenario inputs.

Checks arithmetic and row coverage only; it does not validate scenarios, causality,
clock assumptions, source data, or actual aircraft history.
"""

import argparse
import json
import os
import platform
import subprocess
from pathlib import Path

import duckdb
import z3

ROOT = Path(__file__).resolve().parents[1]


def solver_check():
    """Prove clamp and range-extension properties over unbounded integers."""
    x, y, lo, hi, v = z3.Ints("x y lo hi v")
    clamp = z3.If(x > 0, x, 0)
    lower = z3.If(lo < x, lo, x)
    upper = z3.If(hi > x, hi, x)
    solver = z3.Solver()
    solver.add(z3.Or(clamp < 0, clamp < x, z3.And(y >= 0, y >= x, clamp > y)))
    if solver.check() != z3.unsat:
        raise ValueError("solver did not prove arithmetic property")
    solver = z3.Solver()
    solver.add(lo <= v, v <= hi, z3.Or(lower > v, upper < v, lower > x, upper < x))
    if solver.check() != z3.unsat:
        raise ValueError("solver did not prove arithmetic property")
    return {"clamp": "unsat", "range_extension": "unsat"}


def lean_check():
    target = {
        ("Darwin", "arm64"): "darwin_aarch64",
        ("Linux", "x86_64"): "linux",
        ("Linux", "aarch64"): "linux_aarch64",
    }.get((platform.system(), platform.machine()))
    if not target:
        raise ValueError("unsupported Lean platform")
    lean = ROOT / f".tools/lean/lean-4.35.0-{target}/bin/lean"
    subprocess.run([str(lean), str(ROOT / "proofs/Cap.lean")], check=True, timeout=300)


def audit(db):
    # Reconstruct the entire candidate multiset from source and scenario links.
    db.execute("""create temp table expected as
        select r.period,r.csv_row,r.tail,r.LateAircraftDelay,l.scenario,l.start_min,
          l.previous_period,l.previous_row,l.location_screen,pl.start_min previous_start_min,
          p.ArrDelay previous_arrival_delay,
          case when p.ArrDelay is null then null when p.ArrDelay < 0 then 0 else p.ArrDelay end conditional_cap,
          case when r.sched is null or r.st is null or l.start_min is null or p.sched is null
            or p.st is null or pl.start_min is null or p.CRSElapsedTime is null or p.ArrDelay is null then null
          else greatest(0, (r.sched-r.st)+l.start_min-(p.sched-p.st)-pl.start_min
              -p.CRSElapsedTime-p.ArrDelay+r.LateAircraftDelay) end conditional_min_turn
        from times r join links l on (r.period,r.csv_row,r.tail)=(l.period,l.csv_row,l.tail)
        left join links pl on (pl.tail,pl.scenario,pl.period,pl.csv_row)=
          (l.tail,l.scenario,l.previous_period,l.previous_row)
        left join times p on (p.period,p.csv_row)=(l.previous_period,l.previous_row)
        where r.Cancelled=0 and r.Diverted=0 and r.LateAircraftDelay>0""")

    # EXCEPT ALL preserves multiplicity and uses SQL's null-equal set semantics.
    def differences(left, right):
        return db.execute(f"select count(*) from (({left}) except all ({right}))").fetchone()[0]

    candidate_expected = "select * from expected"
    candidate_observed = "select * from observed_candidates"
    result = {
        "candidates_expected": db.execute("select count(*) from expected").fetchone()[0],
        "candidates_missing": differences(candidate_expected, candidate_observed),
        "candidates_extra_or_incorrect": differences(candidate_observed, candidate_expected),
    }
    db.execute("""create temp table expected_bounds as
        with agg as (select period,csv_row, count(*) n,
          sum(case when previous_row is null then 1 else 0 end) boundaries,
          sum(case when location_screen='location_gap' then 1 else 0 end) gaps,
          sum(case when location_screen='location_unknown' then 1 else 0 end) unknowns,
          sum(case when conditional_cap is null then 1 else 0 end) missing_cap,
          sum(case when conditional_min_turn is null then 1 else 0 end) missing_turn,
          min(conditional_cap) cap_lo, max(conditional_cap) cap_hi,
          min(conditional_min_turn) turn_lo, max(conditional_min_turn) turn_hi,
          sum(case when LateAircraftDelay>conditional_cap then 1 else 0 end) exceeded
          from expected group by period,csv_row)
        select r.period,r.csv_row,coalesce(a.n,0) candidates,
          coalesce(a.boundaries,0) boundaries,coalesce(a.gaps,0) location_gaps,
          coalesce(a.unknowns,0) location_unknown,a.missing_cap,a.missing_turn,
          case when a.missing_cap=0 then a.cap_lo end cap_min,
          case when a.missing_cap=0 then a.cap_hi end cap_max,
          case when a.missing_turn=0 then a.turn_lo end turn_min,
          case when a.missing_turn=0 then a.turn_hi end turn_max,
          case when a.missing_cap=0 then a.exceeded end cap_exceeded_candidates
        from times r left join agg a on r.period=a.period and r.csv_row=a.csv_row
        where r.Cancelled=0 and r.Diverted=0 and r.LateAircraftDelay>0""")
    cols = "period,csv_row,candidates,boundaries,location_gaps,location_unknown,missing_cap,missing_turn,cap_min,cap_max,turn_min,turn_max,cap_exceeded_candidates"
    left, right = f"select {cols} from expected_bounds", f"select {cols} from observed_bounds"
    result.update(
        reports_expected=db.execute("select count(*) from expected_bounds").fetchone()[0],
        bounds_missing=differences(left, right),
        bounds_extra_or_incorrect=differences(right, left),
    )
    return result


def run(source, order, bounds, output):
    source, order, bounds, output = (Path(p).resolve() for p in (source, order, bounds, output))
    if output.exists():
        raise ValueError("output must be a fresh private directory")
    for path in (
        source / "times.parquet",
        order / "links.parquet",
        bounds / "candidates.parquet",
        bounds / "bounds.parquet",
    ):
        if not path.is_file():
            raise ValueError(f"missing input: {path}")
    output.mkdir(mode=0o700, parents=True)
    lean_check()
    solver = solver_check()
    with duckdb.connect(
        config={"threads": 2, "memory_limit": "1500MB", "temp_directory": str(output / "spill")}
    ) as db:
        for name, path in (
            ("times", source / "times.parquet"),
            ("links", order / "links.parquet"),
            ("observed_candidates", bounds / "candidates.parquet"),
            ("observed_bounds", bounds / "bounds.parquet"),
        ):
            db.from_parquet(str(path)).create_view(name)
        result = audit(db)
    result["solver"] = solver
    result["lean"] = "compiled proofs/Cap.lean"
    result["scope"] = (
        "Arithmetic and multiset coverage only; source inputs, scenario feasibility, and causal attribution are not validated."
    )
    (output / "summary.json").write_text(json.dumps(result, indent=2) + "\n")
    if any(
        result[key]
        for key in (
            "candidates_missing",
            "candidates_extra_or_incorrect",
            "bounds_missing",
            "bounds_extra_or_incorrect",
        )
    ):
        raise ValueError("audit mismatch; see summary.json")
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("source", "order", "bounds", "output"):
        parser.add_argument(name, type=Path)
    args = parser.parse_args()
    print(json.dumps(run(args.source, args.order, args.bounds, args.output), indent=2))


if __name__ == "__main__":
    os.umask(0o077)
    main()
