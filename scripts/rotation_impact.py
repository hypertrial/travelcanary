"""Conditional recorded-predecessor comparison under the checked suffix scenario.

This describes screens and arithmetic, not causal attribution or aircraft identity.
"""

import json
import os
import sys
from pathlib import Path

import duckdb

from aviation.archive import ROOT, filehash
from scripts.rotation_evidence import validate_air


def analyze(db):
    # Mapping is a checked eligible subset. Validate its join and the exact scenario
    # classification rather than silently dropping duplicate or stale rows.
    if db.execute("""select count(*) from (select period, row, count(*) n
        from mapping group by all having n<>1)""").fetchone()[0]:
        raise ValueError("duplicate mapping keys")
    db.execute("""create temp table population as
        select t.*, m.registration, m.changed, m.start, m.end
        from mapping m join times t on (m.period,m.row)=(t.period,t.csv_row)""")
    if (
        db.execute("select count(*) from population").fetchone()[0]
        != db.execute("select count(*) from mapping").fetchone()[0]
    ):
        raise ValueError("mapping references missing times")
    if db.execute("""select count(*) from population where
        st is null or latest is distinct from st or fin is null or TaxiOut is null or TaxiIn is null
        or start is distinct from st+TaxiOut or \"end\" is distinct from fin-TaxiIn
        or Cancelled is distinct from 0 or Diverted is distinct from 0
        or DivAirportLandings is distinct from 0 or TaxiOut<0 or TaxiIn<0 or AirTime is null
        or AirTime<=0 or ActualElapsedTime is distinct from TaxiOut+TaxiIn+AirTime
        or changed is distinct from (carrier='AS' and Origin in ('HNL','OGG','KOA','LIH','ITO','JHM','MKK','LNY')
            and Dest in ('HNL','OGG','KOA','LIH','ITO','JHM','MKK','LNY') and Origin<>Dest
            and FlightDate between '2026-01-01' and '2026-04-21' and right(tail,2)='AS')
        or registration is distinct from case when changed then left(tail,length(tail)-2)||'HA' else tail end
        """).fetchone()[0]:
        raise ValueError("mapping inconsistent with times")
    # Expand from the checked after-scenario groups to every original and
    # scenario tail involved, then left join by stable source identity. The
    # envelope mapping does not include unchanged AS-only groups.
    db.execute("""create temp table affected_tails as
        select distinct tail from population union select registration from population""")
    db.execute("""create temp table full_population as
        with source as (
          select t.*, m.registration mapped_registration, m.changed mapped_changed,
            coalesce(carrier='AS' and Origin in ('HNL','OGG','KOA','LIH','ITO','JHM','MKK','LNY')
            and Dest in ('HNL','OGG','KOA','LIH','ITO','JHM','MKK','LNY') and Origin<>Dest
            and FlightDate between '2026-01-01' and '2026-04-21'
            and regexp_full_match(tail,'N[1-9][A-Z0-9]{0,2}AS'),false) changed
          from times t left join mapping m on (t.period,t.csv_row)=(m.period,m.row)
          where t.tail in (select tail from affected_tails)
        ) select *, case when changed then left(tail,length(tail)-2)||'HA' else tail end registration
        from source""")
    if db.execute("""select count(*) from full_population where mapped_registration is not null
        and (mapped_registration is distinct from registration or mapped_changed is distinct from changed)""").fetchone()[
        0
    ]:
        raise ValueError("scenario mapping mismatch")
    for scenario, key in (("before", "tail"), ("after", "registration")):
        db.execute(f"""create temp table {scenario} as
            with flying as (
              select * from full_population where Cancelled is distinct from 1
            ), unknown_start as (
              select {key} k, count(*) n from flying where st is null group by 1
            ), ordered as (
              select *, lag(period) over w previous_period, lag(csv_row) over w previous_row,
                lag(Dest) over w previous_dest, lag(ArrDelay) over w previous_delay,
                lag(sched) over w previous_sched, lag(CRSElapsedTime) over w previous_elapsed,
                lag(st) over w previous_st, lag(latest) over w previous_latest,
                lag(Cancelled) over w previous_cancelled, lag(Diverted) over w previous_diverted,
                lag(DivAirportLandings) over w previous_landings,
                lead(st) over w next_st,
                max(lastfin) over wp max_previous_finish, max(latest) over wp max_previous_start,
                count(*) filter (where lastfin is null or latest is null) over wp incomplete_prior
              from flying where st is not null
              window w as (partition by {key} order by st,period,csv_row),
                wp as (partition by {key} order by st,period,csv_row
                  rows between unbounded preceding and 1 preceding)
            ), screened as (
              select *, case when Cancelled is distinct from 0 or Diverted is distinct from 0
                    or DivAirportLandings is distinct from 0 then 'target_incomplete'
                when latest is distinct from st then 'target_time_ambiguous'
                when coalesce((select n from unknown_start u where u.k=ordered.{key}),0)>0
                    then 'unknown_departure'
                when previous_row is null then 'boundary'
                when previous_st=st or next_st=st or max_previous_start>=st then 'departure_ambiguous'
                when incomplete_prior>0 then 'incomplete_prior_interval'
                when max_previous_finish>st then 'overlap'
                when previous_cancelled is distinct from 0 or previous_diverted is distinct from 0
                    or previous_landings is distinct from 0 then 'previous_incomplete'
                when nullif(trim(previous_dest),'') is null or nullif(trim(Origin),'') is null then 'location_unknown'
                when previous_dest<>Origin then 'location_gap'
                when previous_delay is null then 'delay_unknown'
                else 'conditional' end screen from ordered
            ) select period,csv_row,previous_period,previous_row,screen,
              case when screen='conditional' then greatest(0,previous_delay) end conditional_cap,
              case when screen='conditional' and sched is not null and previous_sched is not null
                    and previous_elapsed is not null
                then greatest(0,sched-previous_sched-previous_elapsed-previous_delay+LateAircraftDelay)
                end conditional_min_turn
            from screened where LateAircraftDelay>0""")
    db.execute("""create temp table comparison as select p.period,p.csv_row,p.tail,p.registration,
        p.changed,p.mapped_registration is not null mapped,p.LateAircraftDelay,
        b.previous_period before_previous_period,b.previous_row before_previous_row,
        a.previous_period after_previous_period,a.previous_row after_previous_row,
        coalesce(b.screen,'target_unknown_or_cancelled') before_screen,
        coalesce(a.screen,'target_unknown_or_cancelled') after_screen,
        b.conditional_cap before_cap,a.conditional_cap after_cap,
        b.conditional_min_turn before_min_turn,a.conditional_min_turn after_min_turn
        from full_population p left join before b using(period,csv_row) left join after a using(period,csv_row)
        where p.LateAircraftDelay>0""")


def run(source, envelopes, output):
    source, envelopes, output = (Path(p).resolve() for p in (source, envelopes, output))
    if (
        output.exists()
        or output.is_relative_to(ROOT)
        or output.is_relative_to(source)
        or source.is_relative_to(output)
        or output.is_relative_to(envelopes)
        or envelopes.is_relative_to(output)
    ):
        raise ValueError("fresh separate private output required")
    validate_air(source)
    summary = json.loads((envelopes / "summary.json").read_text())
    if filehash(envelopes / "mapping.csv") != summary["mapping"]:
        raise ValueError("mapping digest mismatch")
    output.mkdir(mode=0o700, parents=True)
    with duckdb.connect(
        config={"threads": 2, "memory_limit": "1500MB", "temp_directory": str(output / "spill")}
    ) as db:
        db.from_parquet(str(source / "times.parquet")).create_view("times")
        db.execute(
            "create temp table mapping as select * from read_csv(?, header=true, types={'period':'VARCHAR','row':'BIGINT','start':'BIGINT','end':'BIGINT','changed':'BOOLEAN'})",
            [str(envelopes / "mapping.csv")],
        )
        if (
            db.execute("select count(*) from mapping").fetchone()[0] != summary["rows"]
            or db.execute("select count(*) from mapping where changed").fetchone()[0] != summary["changed"]
        ):
            raise ValueError("mapping coverage mismatch")
        analyze(db)
        db.execute("copy comparison to ? (format parquet)", [str(output / "comparison.parquet")])
        db.execute(
            """copy (select changed,before_screen,after_screen,count(*) records,
            sum(LateAircraftDelay) recorded_late_minutes from comparison group by all order by 1,2,3)
            to ? (header, format csv)""",
            [str(output / "transitions.csv")],
        )
        db.execute(
            """copy (select changed,LateAircraftDelay>before_cap before_exceeded,
            LateAircraftDelay>after_cap after_exceeded,count(*) records,
            sum(LateAircraftDelay) recorded_late_minutes from comparison
            where before_screen='conditional' and after_screen='conditional'
            group by all order by 1,2,3) to ? (header, format csv)""",
            [str(output / "cap_transitions.csv")],
        )
        result = dict(
            mapped_rows=summary["rows"],
            mapped_changed=summary["changed"],
            population_rows=db.execute("select count(*) from full_population").fetchone()[0],
            delayed_all=db.execute("select count(*) from comparison").fetchone()[0],
            delayed_mapped=db.execute("select count(*) from comparison where mapped").fetchone()[0],
            delayed_changed=db.execute("select count(*) from comparison where changed").fetchone()[0],
            delayed_both_conditional=db.execute(
                "select count(*) from comparison where before_screen='conditional' and after_screen='conditional'"
            ).fetchone()[0],
            changed_both_conditional=db.execute(
                "select count(*) from comparison where changed and before_screen='conditional' and after_screen='conditional'"
            ).fetchone()[0],
            predecessor_changed=db.execute(
                "select count(*) from comparison where (before_previous_period,before_previous_row) is distinct from (after_previous_period,after_previous_row)"
            ).fetchone()[0],
            mapping_digest=summary["mapping"],
            source_times_digest=filehash(source / "times.parquet"),
            limitations=[
                "Hypothetical suffix relabeling; aircraft identity and causality are not established.",
                "Complete affected recorded-tail populations include unchanged AS-only groups; unobserved flights remain possible.",
                "Unknown departures block a tail; incomplete earlier arrival bounds block later links.",
                "Conditional cap and minimum turn assume the immediately preceding recorded leg is the causal predecessor.",
                "Location and non-overlap screens do not prove a continuous aircraft rotation.",
                "Recorded late-aircraft minutes are unchanged; bounds are conditional arithmetic, not revised official attribution.",
            ],
        )
        (output / "summary.json").write_text(json.dumps(result, indent=2) + "\n")
    return result


if __name__ == "__main__":
    os.umask(0o077)
    print(json.dumps(run(*sys.argv[1:]), indent=2))
