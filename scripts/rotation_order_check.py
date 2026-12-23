"""Independently replay every recorded gate order and exhibit rejected pairs."""

import csv
import json
import os
import sys
from itertools import groupby, product
from pathlib import Path

import duckdb
import z3

from aviation.archive import ROOT, filehash


def evaluate(rows):
    # Input is sorted by source identity. Each ambiguous departure has two options.
    folds = [k for k, (_, _, lo, hi, _) in enumerate(rows) if lo != hi]
    if len(folds) > 12:
        raise ValueError("unresolved")
    choices = {k: z3.Bool(f"later_{k}") for k in folds}
    solver = z3.Solver()
    active = []
    for i in sorted(range(len(rows)), key=lambda i: rows[i][2]):
        _, _, lo, hi, duration = rows[i]
        active = [j for j in active if rows[j][3] + rows[j][4] > lo]

        def instant(k):
            return z3.If(choices[k], rows[k][3], rows[k][2]) if k in choices else rows[k][2]

        for j in active:
            a, b = instant(i), instant(j)
            solver.add(z3.Or(a + duration <= b, b + rows[j][4] <= a))
        active.append(i)
    for bits in product([False, True], repeat=len(folds)):
        later = {k for k, v in zip(folds, bits, strict=True) if v}
        events = sorted(
            (hi if i in later else lo, m, r, duration) for i, (m, r, lo, hi, duration) in enumerate(rows)
        )
        conflict = next(
            ((a, b) for a, b in zip(events, events[1:], strict=False) if a[0] + a[3] > b[0]), None
        )
        outcome = solver.check(*[var == v for var, v in zip(choices.values(), bits, strict=True)])
        if outcome != (z3.sat if conflict is None else z3.unsat):
            raise ValueError("solver disagreement")
        yield sum(1 << j for j, v in enumerate(bits) if v), events, conflict


def groups(cursor):
    while batch := cursor.fetchmany(30000):
        yield from batch


def run(work, order, out):
    if out.is_relative_to(ROOT):
        raise ValueError("private output required")
    out.mkdir(mode=0o700)
    summary = json.loads((order / "summary.json").read_bytes())
    if summary["duplicate_identity_keys"] or summary["missing_row_identity_rows"]:
        raise ValueError("nonunique identity")
    checked = accepted = links = excluded = 0
    with (
        duckdb.connect(
            config={"threads": 3, "memory_limit": "3GB", "temp_directory": str(out / "spill")}
        ) as db,
        (out / "conflicts.csv").open("w") as f,
    ):
        writer = csv.writer(f)
        writer.writerow(
            [
                "tail",
                "scenario",
                "month_a",
                "row_a",
                "start_a",
                "finish_a",
                "month_b",
                "row_b",
                "start_b",
                "finish_b",
            ]
        )
        statuses = {
            r[0]: r[1:]
            for r in db.execute(
                "select tail,status,legs,scenarios_examined,feasible_scenarios from read_parquet(?)",
                [str(order / "tails.parquet")],
            ).fetchall()
        }
        source = db.cursor().execute(
            """select tail,period,csv_row,st,latest,ActualElapsedTime from read_parquet(?)
            where Cancelled=0 and Diverted=0 and regexp_full_match(tail,'N[1-9][A-Z0-9]{0,4}') order by 1,2,3""",
            [str(work / "times.parquet")],
        )
        stored = groups(
            db.cursor().execute(
                """select tail,scenario,period,csv_row,start_min,finish_min,previous_period,previous_row
            from read_parquet(?) order by tail,scenario,start_min,period,csv_row""",
                [str(order / "links.parquet")],
            )
        )
        for tail, batch in groupby(groups(source), lambda r: r[0]):
            rows = [r[1:] for r in batch]
            status, n, tried, ok = statuses.pop(tail)
            if n != len(rows):
                raise ValueError("tail population")
            if (
                any(None in r or r[2] > r[3] or r[4] <= 0 for r in rows)
                or sum(r[2] != r[3] for r in rows) > 12
            ):
                if status != "unresolved":
                    raise ValueError("unknown history")
                excluded += 1
                continue
            feasible = {}
            count = 0
            for index, events, bad in evaluate(rows):
                checked += 1
                count += 1
                if bad:
                    a, b = bad
                    writer.writerow(
                        [tail, index, a[1], a[2], a[0], a[0] + a[3], b[1], b[2], b[0], b[0] + b[3]]
                    )
                else:
                    feasible[index] = events
                    accepted += 1
            if (
                count != tried
                or len(feasible) != ok
                or status != ("feasible" if feasible else "inconsistent")
            ):
                raise ValueError("order status mismatch")
            for index, events in sorted(feasible.items()):
                prev = (None, None)
                for t, m, r, duration in events:
                    if next(stored, None) != (tail, index, m, r, t, t + duration, *prev):
                        raise ValueError("link disagreement")
                    links += 1
                    prev = (m, r)
        if statuses or next(stored, None) is not None or links != summary["scenario_leg_rows"]:
            raise ValueError("coverage mismatch")
    result = dict(
        examined=checked,
        accepted=accepted,
        rejected=checked - accepted,
        unresolved_tails=excluded,
        links=links,
        files={
            p.name: filehash(p)
            for p in (
                work / "times.parquet",
                order / "links.parquet",
                order / "tails.parquet",
                out / "conflicts.csv",
            )
        },
    )
    (out / "summary.json").write_text(json.dumps(result, indent=2))
    print(result)


if __name__ == "__main__":
    os.umask(0o077)
    run(*(Path(x).resolve() for x in sys.argv[1:]))
