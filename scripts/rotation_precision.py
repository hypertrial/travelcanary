"""Independent exact-arithmetic audit of schedule result precision."""

import csv
import json
import math
import os
import sys
from collections import defaultdict
from decimal import Decimal, localcontext
from fractions import Fraction
from pathlib import Path

from aviation.archive import ROOT
from scripts.rotations import connect

FIELDS = {
    "observed": ("observed_date_cluster_se", "prior_date_cluster_se"),
    "pairwise": ("observed_a", "observed_b", "counterfactual_a", "counterfactual_b"),
    "standardized": (),
}
KEYS = {
    "observed": ("year", "Reporting_Airline"),
    "pairwise": ("year", "carrier_a", "carrier_b"),
    "standardized": ("year", "Reporting_Airline"),
}


def cluster_se(days, index):
    n = sum(row[0] for row in days)
    total = sum(row[index] for row in days)
    if len(days) < 2:
        return None
    variance = Fraction(
        len(days) * sum((row[index] * n - total * row[0]) ** 2 for row in days), (len(days) - 1) * n**4
    )
    with localcontext() as ctx:
        ctx.prec = 60
        return (Decimal(variance.numerator) / Decimal(variance.denominator)).sqrt()


def exact_pair(cells):
    total = sum(a + b for a, b, *_ in cells)
    return [
        sum((Fraction(row[i] * (row[0] + row[1]), row[i % 2]) for row in cells), Fraction()) / total
        for i in range(2, 6)
    ]


def sign(x):
    return (x > 0) - (x < 0)


def read_rows(db, path, keys):
    if path.suffix == ".csv":
        with path.open(newline="") as f:
            reader = csv.DictReader(f)
            names = reader.fieldnames
            rows = list(reader)
    else:
        result = db.execute("select * from read_parquet(?)", [str(path)])
        names = [col[0] for col in result.description]
        rows = [dict(zip(names, row, strict=True)) for row in result.fetchall()]
    result = {}
    for row in rows:
        key = tuple(str(row[k]) for k in keys)
        if key in result:
            raise ValueError(f"duplicate key in {path}: {key}")
        result[key] = row
    return names, result


def same_value(a, b):
    if a in (None, "") or b in (None, ""):
        return a in (None, "") and b in (None, "")
    try:
        return Decimal(str(a)) == Decimal(str(b))
    except Exception:
        return str(a) == str(b)


def audit(db, left, right, exact):
    report = {}
    for table, floating in FIELDS.items():
        datasets = {}
        for side, directory in (("left", left), ("right", right)):
            for ext in ("csv", "parquet"):
                path = directory / f"schedule_{table}.{ext}"
                datasets[f"{side}:{directory.name}/{ext}"] = read_rows(db, path, KEYS[table])
        for side, directory in (("left", left), ("right", right)):
            _, csv_rows = datasets[f"{side}:{directory.name}/csv"]
            _, parquet_rows = datasets[f"{side}:{directory.name}/parquet"]
            if csv_rows.keys() != parquet_rows.keys():
                raise ValueError(f"CSV/parquet keys differ: {table} {side}")
            for key, row in csv_rows.items():
                for name in floating:
                    a, b = row[name], parquet_rows[key][name]
                    if (a in (None, "")) != (b in (None, "")) or (
                        a not in (None, "") and float(a) != float(b)
                    ):
                        raise ValueError(f"CSV/parquet disagreement: {table} {key} {name} {side}")
        reference_names, reference = next(iter(datasets.values()))
        for label, (names, rows) in datasets.items():
            if names != reference_names or rows.keys() != reference.keys():
                raise ValueError(f"schema or keys differ: {table} {label}")
            for key, row in rows.items():
                for name in names:
                    if name not in floating and not same_value(row[name], reference[key][name]):
                        raise ValueError(f"exact disagreement: {table} {key} {name} {label}")
        if set(reference) != set(exact[table]):
            raise ValueError(f"recomputed keys disagree: {table}")
        diffs = defaultdict(int)
        max_diff = defaultdict(float)
        max_error = defaultdict(float)
        for label, (_, rows) in datasets.items():
            for key, row in rows.items():
                for name in floating:
                    value, expected = row[name], exact[table][key][name]
                    if expected is None:
                        if value not in (None, ""):
                            raise ValueError(f"expected null: {table} {key} {name}")
                        continue
                    value = float(value)
                    if not math.isfinite(value):
                        raise ValueError(f"nonfinite: {table} {key} {name}")
                    error = abs(
                        Decimal.from_float(value)
                        - (
                            Decimal(expected.numerator) / Decimal(expected.denominator)
                            if isinstance(expected, Fraction)
                            else expected
                        )
                    )
                    max_error[label] = max(max_error[label], float(error))
                    if error > Decimal("1e-12"):
                        raise ValueError(f"material error: {table} {key} {name} {label}: {error}")
                    baseline = float(reference[key][name])
                    if value != baseline:
                        diffs[label] += 1
                        max_diff[label] = max(max_diff[label], abs(value - baseline))
                if table == "pairwise":
                    ex = exact[table][key]
                    for a, b in (("observed_a", "observed_b"), ("counterfactual_a", "counterfactual_b")):
                        if sign(float(row[a]) - float(row[b])) != sign(ex[a] - ex[b]):
                            raise ValueError(f"sign or tie changed: {key} {label}")
        report[table] = {
            label: {
                "rows": len(rows),
                "differences": diffs[label],
                "max_difference": max_diff[label],
                "max_exact_error": max_error[label],
            }
            for label, (_, rows) in datasets.items()
        }
    return report


def standardized_keys(db):
    rows = db.execute("""with carrier_counts as (
        select year, count(distinct airline) n from cells group by year
    ), common as (
        select c.year, c.month, c.Origin, c.Dest, c.weekday_class, c.departure_window
        from cells c join carrier_counts n on c.year=n.year
        group by c.year,c.month,c.Origin,c.Dest,c.weekday_class,c.departure_window,n.n
        having count(distinct c.airline)=n.n
    ) select distinct c.year,c.airline from cells c join common
        using(year,month,Origin,Dest,weekday_class,departure_window)""").fetchall()
    return {(str(year), airline): {} for year, airline in rows}


def recompute(db):
    db.execute("""create temp table matched as
        select l.FlightDate, year(l.FlightDate) AS "year", l.Reporting_Airline airline,
            l.Origin, l.Dest, month(l.FlightDate) AS "month",
            if(isodow(l.FlightDate)>5,'weekend','weekday') weekday_class,
            3*(l.CRSDepTime//300) departure_window,
            (l.ArrDelay>14)::int observed,
            (2*(l.DepDelay+l.ActualElapsedTime-15)>=(2*b.prior_median_minutes)::bigint)::int adjusted
        from legs l join bench b on l.Reporting_Airline=b.Reporting_Airline
        and l.Origin=b.Origin and l.Dest=b.Dest and year(l.FlightDate)=b.year and month(l.FlightDate)=b.month
        and b.weekday_class=if(isodow(l.FlightDate)>5,'weekend','weekday')
        and b.departure_window=3*(l.CRSDepTime//300)
        where l.Cancelled=0 and l.Diverted=0 and l.CRSDepTime between 0 and 2359 and l.CRSDepTime%100<60
        and l.CRSElapsedTime>0 and l.ActualElapsedTime>0 and l.DepDelay is not null and l.ArrDelay is not null
        and b.prior_n is not null""")
    days = defaultdict(list)
    for year, airline, n, x, y in db.execute("""select year,airline,count(*),sum(observed),sum(adjusted)
        from matched group by year,airline,FlightDate""").fetchall():
        days[str(year), airline].append((n, x, y))
    observed = {
        key: dict(zip(FIELDS["observed"], (cluster_se(rows, 1), cluster_se(rows, 2)), strict=True))
        for key, rows in days.items()
    }
    db.execute("""create temp table cells as select year,month,Origin,Dest,weekday_class,departure_window,
        airline,count(*) n,sum(observed) x,sum(adjusted) y from matched group by all""")
    db.execute("drop table matched")
    standardized = standardized_keys(db)
    cursor = db.execute("""select a.year,a.airline,b.airline,a.n,b.n,a.x,b.x,a.y,b.y
        from cells a join cells b using(year,month,Origin,Dest,weekday_class,departure_window)
        where a.airline<b.airline order by a.year,a.airline,b.airline""")
    pairwise = {}
    key, cells = None, []
    while True:
        batch = cursor.fetchmany(10000)
        if not batch:
            break
        for year, a, b, *numbers in batch:
            current = (str(year), a, b)
            if key is not None and current != key:
                pairwise[key] = dict(zip(FIELDS["pairwise"], exact_pair(cells), strict=True))
                cells = []
            key = current
            cells.append(numbers)
    if key is not None:
        pairwise[key] = dict(zip(FIELDS["pairwise"], exact_pair(cells), strict=True))
    return {"observed": observed, "pairwise": pairwise, "standardized": standardized}


def run(left, right, out):
    if out.is_relative_to(ROOT) or out.is_relative_to(left) or out.is_relative_to(right):
        raise ValueError("private output required")
    out.mkdir(mode=0o700)
    with connect(left) as db:
        db.execute("set temp_directory = ?", [str(out / "spill")])
        db.execute("set max_temp_directory_size = '900MB'")
        db.from_parquet(str(left / "schedule_benchmarks.parquet")).create_view("bench")
        exact = recompute(db)
        report = audit(db, left, right, exact)
    (out / "summary.json").write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    os.umask(0o077)
    run(*(Path(x).resolve() for x in sys.argv[1:]))
