"""Exact shared-stratum comparisons and paired date-cluster uncertainty."""

import csv
import json
import math
import os
import sys
from collections import defaultdict
from fractions import Fraction
from pathlib import Path

from aviation.archive import ROOT, filehash
from scripts.rotations import connect, validate_stage


def weighted(cells):
    if not cells or any(min(a, b) <= 0 for a, b, *_ in cells):
        raise ValueError("positive shared populations required")
    total = sum(a + b for a, b, *_ in cells)
    return [
        sum(Fraction(row[i] * (row[0] + row[1]), row[i % 2]) for row in cells) / total for i in range(2, 6)
    ]


def paired(days):
    n = sum(d[0] for d in days)
    change = sum(d[2] - d[1] for d in days)
    if n <= 0 or len(days) < 2:
        raise ValueError("multiple dates required")
    variance = Fraction(
        len(days) * sum(((y - x) * n - change * k) ** 2 for k, x, y in days), (len(days) - 1) * n**4
    )
    return {
        "flights": n,
        "dates": len(days),
        "net_late": change,
        "difference": change / n,
        "paired_date_cluster_se": math.sqrt(variance),
    }


def run(work, out):
    if out.is_relative_to(ROOT) or out.is_relative_to(work):
        raise ValueError("private output required")
    validate_stage(work, "schedule")
    out.mkdir(mode=0o700)
    with connect(work) as db:
        db.from_parquet(str(work / "schedule_benchmarks.parquet")).create_view("bench")
        db.execute("""create temp table matched as
        select FlightDate,l.Reporting_Airline airline,l.Origin,l.Dest,b.year,b.month,b.weekday_class,b.departure_window,
        (l.ArrDelay>14)::int observed,
        (2*(l.DepDelay+l.ActualElapsedTime-15)>=(2*b.prior_median_minutes)::bigint)::int adjusted
        from legs l join bench b on l.Reporting_Airline=b.Reporting_Airline
        and l.Origin=b.Origin and l.Dest=b.Dest and year(l.FlightDate)=b.year and month(l.FlightDate)=b.month
        and b.weekday_class=if(isodow(l.FlightDate)>5,'weekend','weekday')
        and b.departure_window=3*(l.CRSDepTime//300)
        where l.Cancelled=0 and l.Diverted=0 and l.CRSDepTime between 0 and 2359 and l.CRSDepTime%100<60
        and l.CRSElapsedTime>0 and l.ActualElapsedTime>0 and l.DepDelay is not null and l.ArrDelay is not null
        and b.prior_n is not null""")
        daily = db.execute(
            """select count(*),sum(observed),sum(adjusted) from matched group by FlightDate"""
        ).fetchall()
        summary = paired(daily)
        groups = defaultdict(list)
        for (
            year,
            a,
            b,
            *nums,
        ) in db.execute("""with totals as (select year,month,Origin,Dest,weekday_class,departure_window,
            airline,count(*) n,sum(observed) x,sum(adjusted) y from matched group by all)
            select year,a.airline,b.airline,a.n,b.n,a.x,b.x,a.y,b.y from totals a join totals b
            using(year,month,Origin,Dest,weekday_class,departure_window) where a.airline<b.airline""").fetchall():
            groups[year, a, b].append(nums)
    with (work / "schedule_pairwise.csv").open() as f:
        published = list(csv.DictReader(f))
    results = []
    for row in published:
        key = int(row["year"]), row["carrier_a"], row["carrier_b"]
        cells = groups.pop(key)
        exact = weighted(cells)
        if [len(cells), sum(c[0] for c in cells), sum(c[1] for c in cells)] != [
            int(row[k]) for k in ("common_strata", "flights_a", "flights_b")
        ]:
            raise ValueError("support disagreement")
        for value, k in zip(
            exact, ("observed_a", "observed_b", "counterfactual_a", "counterfactual_b"), strict=True
        ):
            if not math.isclose(float(value), float(row[k]), rel_tol=0, abs_tol=1e-12):
                raise ValueError("standardized rate disagreement")
        x, y, u, v = exact
        results.append([*key, len(cells), *map(str, exact), (x - y) * (u - v) < 0])
    if groups or not results:
        raise ValueError("missing comparisons")
    with (out / "exact.csv").open("w") as f:
        writer = csv.writer(f)
        writer.writerow(
            ["year", "a", "b", "strata", "observed_a", "observed_b", "adjusted_a", "adjusted_b", "reversal"]
        )
        writer.writerows(results)
    summary.update(
        comparisons=len(results),
        reversals=sum(row[-1] for row in results),
        stamp=filehash(work / "schedule.stamp"),
        exact=filehash(out / "exact.csv"),
    )
    (out / "summary.json").write_text(json.dumps(summary, indent=2))
    print(summary)


if __name__ == "__main__":
    os.umask(0o077)
    run(*(Path(x).resolve() for x in sys.argv[1:]))
