"""Private aggregate screens of five reported delay causes, not compliance findings."""

import csv
import hashlib
import json
import os
import sys
from pathlib import Path

import duckdb

CAUSES = ("CarrierDelay", "WeatherDelay", "NASDelay", "SecurityDelay", "LateAircraftDelay")
MONTHS = tuple(
    f"{year:04d}-{month:02d}"
    for year in range(2023, 2027)
    for month in range(1, 13)
    if "2023-11" <= f"{year:04d}-{month:02d}" <= "2026-10"
)
ROOT = Path(__file__).resolve().parents[1]


def summarize(db, paths):
    db.from_parquet([str(p) for p in paths]).create_view("legs")
    cols = ", ".join(CAUSES)
    complete = " and ".join(f"{c} is not null and {c} >= 0" for c in CAUSES)
    total = " + ".join(CAUSES)
    db.execute(f"""create temp view screened as select *,
      case when Cancelled is null or Diverted is null or Cancelled not in (0,1) or Diverted not in (0,1) or (Cancelled=1 and Diverted=1) then 'unknown_status'
      when Cancelled=1 then 'cancelled' when Diverted=1 then 'diverted'
      when ArrDelay is null or ArrDel15 is null or ArrDel15 not in (0,1) then 'unknown_arrival'
      when (ArrDelay>=15) != (ArrDel15=1) then 'arrival_flag_conflict'
      when ArrDelay>=15 then 'late' else 'not_late' end population,
      case when DivAirportLandings is null then 'unknown' when DivAirportLandings=0 then 'no_recorded_landing'
      when DivAirportLandings=9 then 'code_9_review' else 'recorded_landing_review' end exception_screen,
      ({complete}) complete, ({total}) cause_total, NASDelay nas_value
      from legs""")
    population = db.execute("""select period, population, exception_screen, count(*) row_count
      from screened group by all order by all""")
    pop_rows = population.fetchall()
    causes = db.execute(f"""select period, exception_screen, cause,
      count(*) late_rows, countif(value is null) missing, countif(value<0) negative,
      countif(value=0) zero, countif(value>0) positive,
      countif(value>ArrDelay) above_arrival,
      countif(complete) complete_rows,
      countif(complete and cause_total=ArrDelay) conserved_rows,
      countif(complete and cause_total<>ArrDelay) different_rows,
      countif(complete and cause_total=ArrDelay and DepDelay is null) departure_unknown,
      countif(complete and cause_total=ArrDelay and DepDelay is not null and ArrDelay>DepDelay) growth_rows,
      countif(complete and cause_total=ArrDelay and DepDelay is not null and ArrDelay>DepDelay and nas_value < ArrDelay-greatest(0,DepDelay)) growth_nas_below_conditional_floor,
      countif(complete and cause_total=ArrDelay and DepDelay is not null and DepDelay>ArrDelay) recovery_rows,
      countif(complete and cause_total=ArrDelay and DepDelay=ArrDelay) equal_delay_rows,
      sum(case when complete and cause_total=ArrDelay then value::double/ArrDelay else 0 end) allocated_flight_equivalents
      from screened unpivot include nulls (value for cause in ({cols}))
      where population='late' group by all order by all""")
    return pop_rows, causes.fetchall()


def write_csv(path, header, rows):
    with path.open("w", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(header)
        writer.writerows(rows)


def run(source, output):
    source, output = source.resolve(), output.resolve()
    if (
        output.exists()
        or output == source
        or output.is_relative_to(source)
        or source.is_relative_to(output)
        or output.is_relative_to(ROOT)
    ):
        raise ValueError("output must be a fresh private directory outside the source and repository")
    paths = sorted(source.glob("20??-??.parquet"))
    if tuple(p.stem for p in paths) != MONTHS:
        raise ValueError("expected exactly the 36 registered monthly partitions")
    output.mkdir(mode=0o700, parents=True)
    with duckdb.connect(
        config={"threads": 2, "memory_limit": "1500MB", "temp_directory": str(output / "spill")}
    ) as db:
        population, causes = summarize(db, paths)
    write_csv(output / "populations.csv", ("period", "population", "exception_screen", "rows"), population)
    write_csv(
        output / "causes.csv",
        (
            "period",
            "exception_screen",
            "cause",
            "late_rows",
            "missing",
            "negative",
            "zero",
            "positive",
            "above_arrival",
            "complete_rows",
            "conserved_rows",
            "different_rows",
            "departure_unknown",
            "growth_rows",
            "growth_nas_below_conditional_floor",
            "recovery_rows",
            "equal_delay_rows",
            "allocated_flight_equivalents",
        ),
        causes,
    )
    hashes = {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in paths}
    (output / "manifest.json").write_text(
        json.dumps(
            {
                "inputs_sha256": hashes,
                "script_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
                "duckdb": duckdb.__version__,
                "scope": "Exploratory aggregate screens; exception eligibility, event causes and proration are unresolved.",
            },
            indent=2,
        )
        + "\n"
    )


if __name__ == "__main__":
    os.umask(0o077)
    if len(sys.argv) != 3:
        raise SystemExit("usage: python -m scripts.rotation_rules SOURCE OUTPUT")
    run(Path(sys.argv[1]), Path(sys.argv[2]))
