"""Private exploratory cause arithmetic and bounded predecessor scenarios.

The three preceding recorded legs are scenarios, not an exhaustive aircraft history.
Unobserved flights, substitutions and record gaps remain possible for every row.
"""

import json
import os
import sys
from pathlib import Path

import duckdb

CAUSES = ("CarrierDelay", "WeatherDelay", "NASDelay", "SecurityDelay", "LateAircraftDelay")


def attribution(db, output):
    fields = ", ".join(CAUSES)
    total = "+".join(CAUSES)
    screens = ",\n".join(
        f"""case when {name} is null then 'unknown' when {name}<0 then 'negative'
        when {name}>ArrDelay then 'above_arrival' else 'within_arrival' end {name}_screen,
        case when complete and total=ArrDelay and {name}>=0 then {name}::double/ArrDelay end {name}_fraction"""
        for name in CAUSES
    )
    db.execute(
        f"""copy (with base as (
        select period,csv_row,Reporting_Airline,ArrDelay,DepDelay,DivAirportLandings,
        {fields}, {total} total, ({" and ".join(f"{c} is not null and {c}>=0" for c in CAUSES)}) complete
        from legs where Cancelled=0 and Diverted=0 and ArrDelay>=15 and ArrDel15=1
    ) select *, case when period between '2023-11' and '2024-12' then '31 (carrier lists 37/38)'
        when period between '2025-01' and '2025-12' then '39'
        when period between '2026-01' and '2026-10' then '40' else 'unreviewed' end rule_edition,
        case when DivAirportLandings is null then 'unknown' when DivAirportLandings<>0 then 'possible_exception'
        else 'no_recorded_intermediate_landing' end exception_screen,
        case when total is null then 'unknown' when not complete then 'negative'
        when total=ArrDelay then 'equal' else 'different' end conservation,
        case when DepDelay is null or NASDelay is null then 'unknown'
        when NASDelay<ArrDelay-greatest(0,DepDelay) then 'below_conditional_floor'
        else 'within_conditional_floor' end nas_conditional, {screens}
        from base) to ? (format parquet)""",
        [str(output / "attribution.parquet")],
    )


def alternatives(db, output):
    # Window first over all eligible legs; target filtering occurs afterwards.
    lag_fields = (
        "period",
        "csv_row",
        "Dest",
        "st",
        "latest",
        "fin",
        "lastfin",
        "ArrDelay",
        "sched",
        "CRSElapsedTime",
    )
    lagged = ", ".join(f"lag({field},{n}) over w p{n}_{field}" for n in range(1, 4) for field in lag_fields)
    structs = ", ".join(
        "struct_pack(" + ", ".join(f"{field}:=p{n}_{field}" for field in lag_fields) + f", rank:={n})"
        for n in range(1, 4)
    )
    db.execute(
        f"""copy (with ordered as (
        select period,csv_row,tail,Origin,st,latest,sched,LateAircraftDelay, {lagged}
        from times where regexp_full_match(tail,'N[1-9][A-Z0-9]{{0,4}}')
        and Cancelled=0 and Diverted=0 and st is not null and ActualElapsedTime>0
        window w as (partition by tail order by st,period,csv_row)
    ), candidates as (
        select period,csv_row,tail,Origin,st,latest,sched,LateAircraftDelay,
        unnest([{structs}]) p from ordered where LateAircraftDelay>0
    ) select period,csv_row,tail,Origin,st,latest,LateAircraftDelay,
        p.rank candidate_rank,p.period previous_period,p.csv_row previous_row,p.Dest previous_destination,
        p.st previous_start,p.latest previous_latest_start,p.fin previous_finish,p.lastfin previous_latest_finish,
        p.ArrDelay previous_arrival_delay,
        case when p.csv_row is null then 'outside_recorded_window'
        when p.st=st or p.latest>=st then 'order_ambiguous'
        when p.fin>latest+1 then 'overlap'
        when p.Dest is null or Origin is null then 'location_unknown'
        when p.Dest<>Origin then 'location_gap'
        when p.lastfin>st+1 then 'timing_ambiguous'
        else 'recorded_candidate' end candidate_screen,
        case when p.ArrDelay is null then 'unknown' when LateAircraftDelay>greatest(0,p.ArrDelay)
        then 'above_previous_delay' else 'within_previous_delay' end conditional_cap,
        case when p.sched is not null and p.CRSElapsedTime is not null and p.ArrDelay is not null
        then greatest(0,sched-p.sched-p.CRSElapsedTime-p.ArrDelay+LateAircraftDelay) end conditional_min_turn,
        'unknown' swap_or_unobserved_gap
        from candidates) to ? (format parquet)""",
        [str(output / "predecessor_scenarios.parquet")],
    )


def run(source, output):
    source, output = source.resolve(), output.resolve()
    if output.exists():
        raise ValueError("output must be a fresh private directory")
    if not source.is_dir():
        raise ValueError("missing input directory")
    output.mkdir(mode=0o700, parents=True)
    inputs = sorted(source.glob("20??-??.parquet"))
    if (
        len(inputs) != 36
        or not (source / "times.parquet").is_file()
        or not (source / "pairs.parquet").is_file()
    ):
        raise ValueError("expected 36 monthly partitions, times and pairs")
    with duckdb.connect(
        config={"threads": 2, "memory_limit": "1500MB", "temp_directory": str(output / "spill")}
    ) as db:
        db.from_parquet([str(p) for p in inputs]).create_view("legs")
        db.from_parquet(str(source / "times.parquet")).create_view("times")
        attribution(db, output)
        alternatives(db, output)
        summary = {
            "attribution_rows": db.execute(
                "select count(*) from read_parquet(?)", [str(output / "attribution.parquet")]
            ).fetchone()[0],
            "scenario_rows": db.execute(
                "select count(*) from read_parquet(?)", [str(output / "predecessor_scenarios.parquet")]
            ).fetchone()[0],
            "limitations": [
                "Three previous recorded eligible departures only; not exhaustive.",
                "Every link has an unknown swap or unobserved gap alternative.",
                "Clock bounds, one-minute tolerance, returns and timing assumptions are conditional.",
                "Prorated fractions are per-flight arithmetic, not reconciliation with published Table 7A.",
                "Rule editions follow the project register; exception eligibility is unresolved.",
            ],
        }
        (output / "summary.json").write_text(json.dumps(summary, indent=2) + "\n")


if __name__ == "__main__":
    os.umask(0o077)
    run(Path(sys.argv[1]), Path(sys.argv[2]))
