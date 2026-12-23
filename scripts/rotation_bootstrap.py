"""Private descriptive paired service-date bootstrap of matched schedule scenarios."""

import argparse
import csv
import json
import os
import random
import tempfile
from collections import defaultdict
from pathlib import Path

from aviation.archive import ROOT
from scripts.rotation_schedule import run
from scripts.rotations import connect, validate_stage

SEED = 20261222
DRAWS = 2000
SEASON = "CASE WHEN month IN (12,1,2) THEN 'winter' WHEN month IN (3,4,5) THEN 'spring' WHEN month IN (6,7,8) THEN 'summer' ELSE 'fall' END"


def percentile(values, p):
    values = sorted(values)
    position = (len(values) - 1) * p
    lo = int(position)
    hi = min(lo + 1, len(values) - 1)
    return values[lo] + (values[hi] - values[lo]) * (position - lo)


def paired_bootstrap(days, draws=DRAWS, seed=SEED):
    """Resample dates, keeping observed and scenario counts paired within a date."""
    if len(days) < 2:
        return None, None
    rng = random.Random(seed)
    effects = []
    for _ in range(draws):
        sample = rng.choices(days, k=len(days))
        denominator = sum(row[0] for row in sample)
        effects.append(sum(row[2] - row[1] for row in sample) / denominator)
    return percentile(effects, 0.025), percentile(effects, 0.975)


def analyze(db, out, draws=DRAWS, seed=SEED):
    out = Path(out)
    out.mkdir(mode=0o700, parents=True, exist_ok=True)
    db.execute(f"""CREATE OR REPLACE TEMP TABLE bootstrap_input AS
        SELECT m.*, {SEASON} AS season,
          (m.DepDelay + m.ActualElapsedTime - b.prior_actual_median_minutes >= 15)::INTEGER AS actual_late,
          CASE WHEN m.TaxiOut IS NOT NULL AND m.TaxiIn IS NOT NULL AND b.prior_taxi_minutes IS NOT NULL
            THEN m.TaxiOut + m.TaxiIn - b.prior_taxi_minutes END AS taxi_change,
          CASE WHEN m.AirTime IS NOT NULL AND b.prior_air_minutes IS NOT NULL
            THEN m.AirTime - b.prior_air_minutes END AS air_change
        FROM schedule_matched m JOIN schedule_benchmarks b
        USING (Reporting_Airline, Origin, Dest, year, month, weekday_class, departure_window)""")
    scenarios = {
        "prior_median": "prior_median_late",
        "prior_p10": "prior_p10_late",
        "prior_p90": "prior_p90_late",
        "peer_median": "peer_late",
        "prior_actual_median": "actual_late",
    }
    daily = defaultdict(list)
    for name, column in scenarios.items():
        for threshold in (1, 20):
            rows = db.execute(
                f"""SELECT year, season, Reporting_Airline, FlightDate,
                count(*) n, sum(observed_late) observed, sum({column}) scenario,
                countif(observed_late=0 AND {column}=1) newly_late,
                countif(observed_late=1 AND {column}=0) newly_on_time
                FROM bootstrap_input WHERE prior_n >= ? AND {column} IS NOT NULL
                GROUP BY ALL ORDER BY ALL""",
                [threshold],
            ).fetchall()
            for year, season, carrier, _date, n, observed, scenario, newly_late, newly_on_time in rows:
                daily[(year, season, carrier, threshold, name)].append(
                    (n, observed, scenario, newly_late, newly_on_time)
                )
    rows = []
    for (year, season, carrier, threshold, name), days in sorted(daily.items()):
        n, observed, scenario, newly_late, newly_on_time = map(sum, zip(*days, strict=True))
        lo, hi = paired_bootstrap(days, draws, seed)
        rows.append(
            dict(
                year=year,
                season=season,
                carrier=carrier,
                prior_min_n=threshold,
                scenario=name,
                flights=n,
                dates=len(days),
                observed_late=observed,
                scenario_late=scenario,
                observed_rate=observed / n,
                scenario_rate=scenario / n,
                difference=scenario / n - observed / n,
                difference_ci_low=lo,
                difference_ci_high=hi,
                newly_late=newly_late,
                newly_on_time=newly_on_time,
            )
        )
    write_csv(out / "scenario_rates.csv", rows)
    cursor = db.execute("""SELECT year, season, Reporting_Airline AS carrier, threshold AS prior_min_n,
        count(taxi_change) AS taxi_flights, avg(taxi_change) AS taxi_change_minutes,
        count(air_change) AS air_flights, avg(air_change) AS air_change_minutes
        FROM bootstrap_input CROSS JOIN (SELECT unnest([1,20]) AS threshold)
        WHERE prior_n >= threshold GROUP BY ALL ORDER BY ALL""")
    changes = [dict(zip([c[0] for c in cursor.description], row, strict=True)) for row in cursor.fetchall()]
    write_csv(out / "duration_changes.csv", changes)
    cursor = db.execute(f"""SELECT year(FlightDate) AS year, {SEASON.replace("month IN", "month(FlightDate) IN")} AS season,
        Reporting_Airline AS carrier, count(*) AS scheduled_records,
        countif(Cancelled=1) AS cancelled, countif(Diverted=1) AS diverted,
        countif(Cancelled=1 AND Diverted=1) AS both
        FROM legs WHERE FlightDate IS NOT NULL GROUP BY ALL ORDER BY ALL""")
    counts = [dict(zip([c[0] for c in cursor.description], row, strict=True)) for row in cursor.fetchall()]
    write_csv(out / "disruptions.csv", counts)
    summary = {
        "seed": seed,
        "draws": draws,
        "matched_flights": db.execute("SELECT count(*) FROM schedule_matched").fetchone()[0],
        "method": "Within carrier/calendar-year/meteorological-season/prior-sample threshold/scenario, resample service dates with replacement; paired difference in flight-weighted late rates; percentile 95% interval. Benchmarks fixed, not re-estimated.",
        "seasons": "winter Dec-Feb, spring Mar-May, summer Jun-Aug, fall Sep-Nov; December stays in calendar year",
        "denominators": "Each scenario uses only flights with that benchmark; observed and scenario rates and crossings use identical flights. Taxi and air each use flights with both current component and prior cell mean.",
        "limitations": "Descriptive sensitivity, not causal. Intervals condition on estimated benchmarks and observed matched population; do not capture benchmark estimation or source uncertainty. Date clusters are resampled within each group. Cancellations and diversions are separate raw counts and may overlap.",
    }
    (out / "summary.json").write_text(json.dumps(summary, indent=2) + "\n")
    return summary


def write_csv(path, rows):
    if not rows:
        raise ValueError(f"No rows for {path.name}")
    with path.open("w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("data", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    os.umask(0o077)
    data, out = args.data.resolve(), args.output.resolve()
    if data.is_relative_to(ROOT) or out.is_relative_to(ROOT) or data.stat().st_mode & 0o077:
        raise ValueError("private directories required")
    out.mkdir(mode=0o700, parents=True, exist_ok=True)
    if out.stat().st_mode & 0o077:
        raise ValueError("private output directory required")
    validate_stage(data, "schedule")
    with tempfile.TemporaryDirectory(dir=out) as scratch, connect(data) as db:
        rebuilt = run(db, Path(scratch))
        frozen = json.loads((data / "schedule.json").read_text())
        if rebuilt != frozen:
            raise ValueError("Rebuilt schedule summary differs from validated output")
        for name in ("benchmarks", "observed"):
            # Exclude floating point cluster SEs, which vary with parallel summation.
            cols = (
                "*"
                if name == "benchmarks"
                else "year, Reporting_Airline, flights, observed_late_rate, prior_median_late_rate, prior_p10_late_rate, prior_p90_late_rate"
            )
            query = f"SELECT count(*) FROM ((SELECT {cols} FROM schedule_{name} EXCEPT ALL SELECT {cols} FROM read_parquet(?)) UNION ALL (SELECT {cols} FROM read_parquet(?) EXCEPT ALL SELECT {cols} FROM schedule_{name}))"
            path = str(data / f"schedule_{name}.parquet")
            if db.execute(query, [path, path]).fetchone()[0]:
                raise ValueError(f"Rebuilt {name} differs from validated output")
        print(json.dumps(analyze(db, out), indent=2))


if __name__ == "__main__":
    main()
