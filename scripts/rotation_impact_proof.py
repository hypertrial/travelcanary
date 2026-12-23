"""Independently check conditional impact arithmetic, not predecessor identity or screens."""

import csv
import json
import os
import subprocess
import sys
from pathlib import Path

import duckdb
from z3 import If, Ints, Not, Solver, unsat

from aviation.archive import ROOT, filehash


def solver_check():
    previous, late, current, scheduled, elapsed, turn = Ints("previous late current scheduled elapsed turn")
    cap = If(previous > 0, previous, 0)
    required = current - scheduled - elapsed - previous + late
    minimum = If(required > 0, required, 0)
    solver = Solver()
    solver.add(Not((cap < late) == ((0 < late) & (previous < late))))
    if solver.check() != unsat:
        raise ValueError("cap solver check failed")
    solver = Solver()
    solver.add(
        Not((minimum >= 0) & (minimum >= required) & ((turn < 0) | (turn < required) | (minimum <= turn)))
    )
    if solver.check() != unsat:
        raise ValueError("turn solver check failed")


def analyze(db):
    # The input screens and candidate predecessor identities are not rederived here.
    if db.execute(
        "select count(*) from (select period,csv_row from comparison group by 1,2 having count(*) <> 1)"
    ).fetchone()[0]:
        raise ValueError("duplicate comparison keys")
    db.execute("""create temp table checked as
      select c.*, t.LateAircraftDelay source_late, t.sched target_sched,
        b.period b_found, b.ArrDelay b_delay, b.sched b_sched, b.CRSElapsedTime b_elapsed,
        a.period a_found, a.ArrDelay a_delay, a.sched a_sched, a.CRSElapsedTime a_elapsed
      from comparison c left join times t on (c.period,c.csv_row)=(t.period,t.csv_row)
      left join times b on (c.before_previous_period,c.before_previous_row)=(b.period,b.csv_row)
      left join times a on (c.after_previous_period,c.after_previous_row)=(a.period,a.csv_row)""")
    if (
        db.execute("select count(*) from checked").fetchone()[0]
        != db.execute("select count(*) from comparison").fetchone()[0]
    ):
        raise ValueError("duplicate source keys")
    if db.execute("""select count(*) from checked where source_late is distinct from LateAircraftDelay
        or LateAircraftDelay is null or LateAircraftDelay <= 0
        or ((before_previous_period is null) <> (before_previous_row is null))
        or ((after_previous_period is null) <> (after_previous_row is null))
        or (before_previous_period is not null and b_found is null)
        or (after_previous_period is not null and a_found is null)""").fetchone()[0]:
        raise ValueError("missing or inconsistent source record")
    for prefix in ("before", "after"):
        p = prefix[0]
        if db.execute(f"""select count(*) from checked where
          ({prefix}_screen='conditional' and ({p}_found is null or {p}_delay is null))
          or {prefix}_cap is distinct from case when {prefix}_screen='conditional' then greatest(0,{p}_delay) end
          or {prefix}_min_turn is distinct from case when {prefix}_screen='conditional'
            and target_sched is not null and {p}_sched is not null and {p}_elapsed is not null
            then greatest(0,target_sched-{p}_sched-{p}_elapsed-{p}_delay+LateAircraftDelay) end""").fetchone()[
            0
        ]:
            raise ValueError(f"{prefix} arithmetic mismatch")
    counts = dict(
        zip(
            (
                "delayed_all",
                "delayed_mapped",
                "delayed_changed",
                "delayed_both_conditional",
                "changed_both_conditional",
                "predecessor_changed",
            ),
            db.execute("""select count(*), count(*) filter (where mapped), count(*) filter (where changed),
          count(*) filter (where before_screen='conditional' and after_screen='conditional'),
          count(*) filter (where changed and before_screen='conditional' and after_screen='conditional'),
          count(*) filter (where (before_previous_period,before_previous_row) is distinct from
            (after_previous_period,after_previous_row)) from checked""").fetchone(),
            strict=True,
        )
    )
    groups = db.execute("""select changed, LateAircraftDelay>before_cap, LateAircraftDelay>after_cap,
      count(*), sum(LateAircraftDelay) from checked where before_screen='conditional'
      and after_screen='conditional' group by 1,2,3 order by 1,2,3""").fetchall()
    return counts, groups


def run(impact, times, out):
    impact, times, out = (Path(p).resolve() for p in (impact, times, out))
    if (
        out.exists()
        or out.is_relative_to(ROOT)
        or out.is_relative_to(impact)
        or impact.is_relative_to(out)
        or times.is_relative_to(out)
    ):
        raise ValueError("fresh separate private output required")
    summary = json.loads((impact / "summary.json").read_text())
    if filehash(times) != summary["source_times_digest"]:
        raise ValueError("times digest mismatch")
    solver_check()
    out.mkdir(mode=0o700, parents=True)
    with duckdb.connect(
        config={
            "threads": 2,
            "memory_limit": "1GB",
            "temp_directory": str(out / "spill"),
            "max_temp_directory_size": "450MB",
        }
    ) as db:
        db.from_parquet(str(impact / "comparison.parquet")).create_view("comparison")
        db.from_parquet(str(times)).create_view("times")
        counts, groups = analyze(db)
    if any(summary[k] != v for k, v in counts.items()):
        raise ValueError("summary mismatch")
    with (impact / "cap_transitions.csv").open(newline="") as f:
        reader = csv.DictReader(f)
        if reader.fieldnames != [
            "changed",
            "before_exceeded",
            "after_exceeded",
            "records",
            "recorded_late_minutes",
        ]:
            raise ValueError("cap transition header mismatch")
        rows = list(reader)
    expected = [[str(x).lower() if isinstance(x, bool) else str(x) for x in row] for row in groups]
    if [list(r.values()) for r in rows] != expected:
        raise ValueError("cap transitions mismatch")
    # The model lists the fixed aggregate conclusions; this generated equality binds
    # the independently recomputed rows to those concrete conclusions.
    (lean,) = (ROOT / ".tools/lean").glob("lean-4.35.0-*/bin/lean")
    model = ROOT / "proofs/ImpactCases.lean"
    proof = out / "ImpactObserved.lean"
    values = ", ".join(
        f"({str(c).lower()}, {str(b).lower()}, {str(a).lower()}, {n}, {m})" for c, b, a, n, m in groups
    )
    proof.write_text(model.read_text() + f"\nexample : observed = [{values}] := by decide\n")
    result = subprocess.run(
        [lean, "-DwarningAsError=true", str(proof)], capture_output=True, text=True, timeout=120
    )
    if result.returncode:
        raise ValueError("Lean check failed: " + (result.stdout + result.stderr)[:1200])
    receipt = {
        "counts": counts,
        "groups": groups,
        "comparison_digest": filehash(impact / "comparison.parquet"),
        "times_digest": filehash(times),
        "summary_digest": filehash(impact / "summary.json"),
        "transitions_digest": filehash(impact / "cap_transitions.csv"),
        "model_digest": filehash(model),
        "proof_digest": filehash(proof),
        "scope": "Conditional arithmetic given recorded screens and candidate predecessor keys; no aircraft identity or causality established.",
    }
    (out / "receipt.json").write_text(json.dumps(receipt, indent=2) + "\n")
    return receipt


if __name__ == "__main__":
    os.umask(0o077)
    print(json.dumps(run(*sys.argv[1:]), indent=2))
