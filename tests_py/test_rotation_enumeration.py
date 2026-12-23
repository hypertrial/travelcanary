"""Synthetic checks of SQL bit-mask enumeration against an independent oracle."""

from itertools import product

import duckdb

from scripts.rotation_order import run


def test_fold_masks_and_all_prior_overlap(tmp_path):
    source, output = tmp_path / "times.parquet", tmp_path / "output"
    # The long first interval catches overlap that checking only the immediately
    # preceding interval would miss. Some choices also meet exactly at endpoints.
    legs = [(0, 30, 25), (5, 35, 5), (10, 40, 5)]
    with duckdb.connect() as db:
        db.execute("""create table inputs (period varchar, csv_row integer, tail varchar,
            Origin varchar, Dest varchar, Cancelled integer, Diverted integer,
            st integer, latest integer, fin integer, lastfin integer, ActualElapsedTime integer)""")
        db.executemany(
            "insert into inputs values (?, ?, 'N1', 'AAA', 'AAA', 0, 0, ?, ?, ?, ?, ?)",
            [
                ("2025-01", i, start, later, start + duration, later + duration, duration)
                for i, (start, later, duration) in enumerate(legs, 1)
            ],
        )
        db.execute("copy inputs to ? (format parquet)", [str(source)])
    run(source, output)

    expected = {}
    for bits in product((0, 1), repeat=len(legs)):
        selected = [
            (later if bit else start, i, duration)
            for i, ((start, later, duration), bit) in enumerate(zip(legs, bits, strict=True), 1)
        ]
        selected.sort()
        if all(a[0] + a[2] <= b[0] for index, a in enumerate(selected) for b in selected[index + 1 :]):
            mask = sum(bit << index for index, bit in enumerate(bits))
            expected[mask] = [(i, start, start + duration) for start, i, duration in selected]

    with duckdb.connect() as db:
        count, feasible = db.execute(
            "select scenarios_examined, feasible_scenarios from read_parquet(?)",
            [str(output / "tails.parquet")],
        ).fetchone()
        rows = db.execute(
            "select scenario, csv_row, start_min, finish_min from read_parquet(?) order by scenario, start_min, period, csv_row",
            [str(output / "links.parquet")],
        ).fetchall()
    observed = {}
    for mask, row, start, finish in rows:
        observed.setdefault(mask, []).append((row, start, finish))
    assert count == 2 ** len(legs)
    assert feasible == len(expected)
    assert observed == expected
