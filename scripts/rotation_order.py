"""Enumerate feasible orders of recorded eligible legs, conditional on their tail labels.

Outputs are private research artifacts, not aircraft histories or causal evidence.
"""

import json
import os
import sys
from pathlib import Path

import duckdb


def run(source, output):
    source, output = source.resolve(), output.resolve()
    if output.exists():
        raise ValueError("output must be a fresh private directory")
    if not source.is_file():
        raise ValueError("missing times parquet")
    output.mkdir(mode=0o700, parents=True)
    with duckdb.connect(
        config={"threads": 2, "memory_limit": "1500MB", "temp_directory": str(output / "spill")}
    ) as db:
        db.from_parquet(str(source)).create_view("times")
        # Completed, non-diverted records are the same population as the history screen.
        # Missing duration/timing stays in scope as unresolved instead of disappearing.
        db.execute("""create temp table eligible as select *,
            regexp_full_match(tail,'N[1-9][A-Z0-9]{0,4}') is true valid_tail,
            (period is not null and csv_row is not null) valid_id,
            (st is not null and latest is not null and fin is not null and lastfin is not null
             and ActualElapsedTime>0 and latest>=st and fin=st+ActualElapsedTime
             and lastfin=latest+ActualElapsedTime) is true valid_time
            from times where Cancelled=0 and Diverted=0""")
        db.execute("""create temp table duplicates as select period,csv_row from eligible
            where period is not null and csv_row is not null group by 1,2 having count(*)>1""")
        db.execute("""create temp table tail_quality as select e.tail,count(*) legs,
            countif(not valid_time or not valid_id or d.csv_row is not null) unresolved,
            countif(valid_time and st<>latest) folds
            from eligible e left join duplicates d using (period,csv_row)
            where valid_tail group by e.tail""")
        # Exact enumeration of both possible UTC offsets per ambiguous departure.
        # A cap avoids silently exploding on unexpected inputs; those tails are unresolved.
        db.execute("""create temp table indexed as select e.*,
            case when st<>latest then row_number() over
                (partition by e.tail, (st<>latest) order by period,csv_row)-1 end fold_index
            from eligible e join tail_quality q on e.tail=q.tail
            where e.valid_tail and q.unresolved=0 and q.folds<=12""")
        db.execute("""create temp table scenarios as select q.tail, n scenario
            from tail_quality q, lateral range(0, (1::bigint << q.folds::int)) r(n)
            where q.unresolved=0 and q.folds<=12""")
        db.execute("""create temp table ordered as with instants as (
            select i.tail,s.scenario,i.period,i.csv_row,i.Origin,i.Dest,
              i.st + case when i.fold_index is not null and
                  ((s.scenario >> i.fold_index::int) & 1)=1 then i.latest-i.st else 0 end start_min,
              i.fin + case when i.fold_index is not null and
                  ((s.scenario >> i.fold_index::int) & 1)=1 then i.lastfin-i.fin else 0 end finish_min
            from indexed i join scenarios s using(tail)
        ) select *, lag(period) over w previous_period, lag(csv_row) over w previous_row,
            lag(Dest) over w previous_destination,
            max(finish_min) over (partition by tail,scenario order by start_min,period,csv_row
                rows between unbounded preceding and 1 preceding) prior_finish
            from instants window w as (partition by tail,scenario order by start_min,period,csv_row)""")
        db.execute("""create temp table scenario_status as select tail,scenario,
            count(*) filter(where prior_finish>start_min)=0 feasible from ordered group by 1,2""")
        db.execute(
            """copy (select q.tail,q.legs,q.unresolved,q.folds,
            count(s.scenario) scenarios_examined,count(*) filter(where s.feasible) feasible_scenarios,
            case when q.unresolved>0 or q.folds>12 then 'unresolved'
                 when count(*) filter(where s.feasible)=0 then 'inconsistent'
                 else 'feasible' end status
            from tail_quality q left join scenario_status s using(tail)
            group by q.tail,q.legs,q.unresolved,q.folds) to ? (format parquet)""",
            [str(output / "tails.parquet")],
        )
        db.execute(
            """copy (select o.tail,o.scenario,o.period,o.csv_row,o.start_min,o.finish_min,
            o.previous_period,o.previous_row,o.previous_destination,o.Origin,
            case when previous_row is null then 'recorded_boundary'
                 when previous_destination is null or Origin is null then 'location_unknown'
                 when previous_destination<>Origin then 'location_gap' else 'same_airport' end location_screen,
            'unknown' swap_or_unobserved_gap
            from ordered o join scenario_status s using(tail,scenario) where s.feasible)
            to ? (format parquet)""",
            [str(output / "links.parquet")],
        )
        counts = db.execute("""select count(*), countif(valid_tail),countif(not valid_tail),
            countif(not valid_id),countif(not valid_time) from eligible""").fetchone()
        statuses = dict(
            db.execute(
                "select status,count(*) from read_parquet(?) group by status", [str(output / "tails.parquet")]
            ).fetchall()
        )
        coverage = {
            status: {
                "tails": tails,
                "recorded_legs": legs,
                "fold_rows": folds,
                "scenarios_examined": examined,
                "feasible_scenarios": feasible or 0,
            }
            for status, tails, legs, folds, examined, feasible in db.execute(
                """select status,count(*),sum(legs),sum(folds),sum(scenarios_examined),
                        sum(feasible_scenarios) from read_parquet(?) group by status""",
                [str(output / "tails.parquet")],
            ).fetchall()
        }
        link_rows, link_pairs, gaps = db.execute(
            """select count(*),
            countif(previous_row is not null),countif(location_screen='location_gap')
            from read_parquet(?)""",
            [str(output / "links.parquet")],
        ).fetchone()
        duplicates = db.execute("select count(*) from duplicates").fetchone()[0]
        summary = {
            "population": "recorded Cancelled=0 and Diverted=0 legs",
            "eligible_rows": counts[0],
            "valid_us_tail_rows": counts[1],
            "missing_or_invalid_tail_rows": counts[2],
            "missing_row_identity_rows": counts[3],
            "missing_or_invalid_time_rows": counts[4],
            "duplicate_identity_keys": duplicates,
            "tail_status_counts": statuses,
            "coverage_by_tail_status": coverage,
            "scenario_leg_rows": link_rows,
            "scenario_predecessor_links": link_pairs,
            "scenario_location_gaps": gaps,
            "global_status": "unresolved"
            if counts[2] or counts[3] or duplicates or statuses.get("unresolved")
            else "inconsistent"
            if statuses.get("inconsistent")
            else "feasible",
            "files": {"tail_status": "tails.parquet", "feasible_scenario_links": "links.parquet"},
            "limitations": [
                "Orders concern recorded eligible legs within each reported tail only.",
                "Missing or invalid tail identity prevents global completeness.",
                "Scenarios use the upstream clock bounds as fold choices; their correctness is conditional on those bounds.",
                "Strict gate interval overlap is inconsistent; no rounding tolerance is applied.",
                "Unobserved flights, incomplete histories, tail substitutions and swaps remain possible.",
                "Location gaps are retained; no repositioning or causal explanation is inferred.",
                "Tails with more than 12 fold choices are unresolved.",
            ],
        }
        (output / "summary.json").write_text(json.dumps(summary, indent=2) + "\n")


if __name__ == "__main__":
    os.umask(0o077)
    run(Path(sys.argv[1]), Path(sys.argv[2]))
