"""Conservative ranks on a common pooled distribution of prior-year-matched strata.

These are descriptive partial-identification bounds, not estimates of missing cells.
Rank uses SQL RANK semantics: one plus the number of strictly lower rates.
"""

import csv
import json
import os
import sys
from collections import defaultdict
from fractions import Fraction
from pathlib import Path

from aviation.archive import ROOT, filehash
from scripts.rotations import connect, validate_stage


def intervals(cells):
    """Return exact lower/upper rates per carrier and metric for weighted cells.

    Each cell is (weight, {carrier: (n, observed_late, adjusted_late)}).
    """
    carriers = {carrier for _, cell in cells for carrier in cell}
    total = sum(weight for weight, _ in cells)
    if not carriers or total <= 0:
        raise ValueError("positive target population required")
    sums = {c: [Fraction(), Fraction(), 0] for c in carriers}
    for weight, cell in cells:
        if weight <= 0 or weight != sum(row[0] for row in cell.values()):
            raise ValueError("invalid pooled weight")
        for c, (n, observed, adjusted) in cell.items():
            if n <= 0 or not (0 <= observed <= n and 0 <= adjusted <= n):
                raise ValueError("invalid cell counts")
            sums[c][0] += Fraction(weight * observed, n)
            sums[c][1] += Fraction(weight * adjusted, n)
            sums[c][2] += weight
    return {c: [(s[i] / total, (s[i] + total - s[2]) / total) for i in range(2)] for c, s in sums.items()}


def rank_bounds(bounds):
    """Bound strict-rank convention, including ties at interval endpoints."""
    for low, high in bounds.values():
        if not 0 <= low <= high <= 1:
            raise ValueError("invalid rate interval")
    return {
        c: (
            1 + sum(other_high < low for other, (_, other_high) in bounds.items() if other != c),
            1 + sum(other_low < high for other, (other_low, _) in bounds.items() if other != c),
        )
        for c, (low, high) in bounds.items()
    }


def run(work, out):
    if out.is_relative_to(ROOT) or out.is_relative_to(work):
        raise ValueError("private output required")
    validate_stage(work, "schedule")
    out.mkdir(mode=0o700)
    with connect(work) as db:
        db.from_parquet(str(work / "schedule_benchmarks.parquet")).create_view("bench")
        rows = db.execute("""
            SELECT year(l.FlightDate) AS flight_year, month(l.FlightDate) AS flight_month, l.Origin, l.Dest,
              if(isodow(l.FlightDate)>5,'weekend','weekday') weekday_class,
              3*(l.CRSDepTime//300) departure_window, l.Reporting_Airline,
              count(*) n, sum((l.ArrDelay >= 15)::int) observed,
              sum((10::BIGINT * (l.DepDelay::BIGINT + l.ActualElapsedTime)
                >= round(10 * b.prior_median_minutes)::BIGINT + 150)::int) adjusted
            FROM legs l JOIN bench b ON l.Reporting_Airline=b.Reporting_Airline
              AND l.Origin=b.Origin AND l.Dest=b.Dest AND year(l.FlightDate)=b.year
              AND month(l.FlightDate)=b.month
              AND b.weekday_class=if(isodow(l.FlightDate)>5,'weekend','weekday')
              AND b.departure_window=3*(l.CRSDepTime//300)
            WHERE l.Cancelled=0 AND l.Diverted=0 AND l.CRSDepTime BETWEEN 0 AND 2359
              AND l.CRSDepTime%100<60 AND l.CRSElapsedTime>0 AND l.ActualElapsedTime>0
              AND l.DepDelay IS NOT NULL AND l.ArrDelay IS NOT NULL AND b.prior_n IS NOT NULL
            GROUP BY ALL ORDER BY ALL
        """)
        years = defaultdict(dict)
        while batch := rows.fetchmany(50000):
            for year, month, origin, dest, day, window, carrier, n, observed, adjusted in batch:
                cell = years[year].setdefault((month, origin, dest, day, window), {})
                if carrier in cell:
                    raise ValueError("duplicate cell")
                cell[carrier] = (n, observed, adjusted)
    results = []
    for year, strata in sorted(years.items()):
        cells = [(sum(row[0] for row in cell.values()), cell) for cell in strata.values()]
        rates = intervals(cells)
        ranks = [rank_bounds({c: value[i] for c, value in rates.items()}) for i in range(2)]
        total = sum(weight for weight, _ in cells)
        for carrier in sorted(rates):
            for i, metric in enumerate(("observed", "prior_median")):
                low, high = rates[carrier][i]
                first, last = ranks[i][carrier]
                results.append([year, carrier, metric, len(strata), total, str(low), str(high), first, last])
    if not results:
        raise ValueError("no matched carrier years")
    with (out / "rank_bounds.csv").open("w", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(
            [
                "year",
                "carrier",
                "metric",
                "target_strata",
                "target_flights",
                "rate_lower",
                "rate_upper",
                "rank_lower",
                "rank_upper",
            ]
        )
        writer.writerows(results)
    summary = {
        "method": "Pooled matched-flight weights on the union of strata within year; missing carrier rates range from 0 to 1. Exact rational rates; rank is 1 plus the number of strictly lower carrier rates. Bounds can be conservative and need not be jointly attainable.",
        "scope": "Prior-year matched completed flights only; descriptive and not causal. Partial calendar years are not annual estimates.",
        "schedule_stamp_sha256": filehash(work / "schedule.stamp"),
        "rank_bounds_sha256": filehash(out / "rank_bounds.csv"),
        "carrier_years": len(results) // 2,
        "years": sorted(years),
    }
    (out / "summary.json").write_text(json.dumps(summary, indent=2) + "\n")
    print(summary)


if __name__ == "__main__":
    os.umask(0o077)
    run(*(Path(x).resolve() for x in sys.argv[1:]))
