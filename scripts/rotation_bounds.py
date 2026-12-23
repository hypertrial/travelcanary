"""Conditional predecessor arithmetic over all enumerated feasible recorded orders.

These are scenario ranges, not bounds on actual causation or aircraft history.
"""

import json
import os
import sys
from pathlib import Path

import duckdb


def calculate(db, output):
    # Identity must be unique: otherwise joining scenarios to records multiplies rows.
    duplicates = db.execute("""select count(*) from (select period,csv_row from times
        where period is not null and csv_row is not null group by 1,2 having count(*)>1)""").fetchone()[0]
    if duplicates:
        raise ValueError(f"duplicate record identities: {duplicates}")
    db.execute("""create temp table reports as select period,csv_row,tail,LateAircraftDelay,sched,st
        from times where Cancelled=0 and Diverted=0 and LateAircraftDelay>0""")
    db.execute("""create temp table candidates as
        select r.period,r.csv_row,r.tail,r.LateAircraftDelay,l.scenario,l.start_min,
        l.previous_period,l.previous_row,l.location_screen,pl.start_min previous_start_min,
        p.ArrDelay previous_arrival_delay,
        case when p.ArrDelay is not null then greatest(0,p.ArrDelay) end conditional_cap,
        case when r.sched is not null and r.st is not null and l.start_min is not null
          and p.sched is not null and p.st is not null and pl.start_min is not null
          and p.CRSElapsedTime is not null and p.ArrDelay is not null
          then greatest(0,r.sched+(l.start_min-r.st)-p.sched-(pl.start_min-p.st)
          -p.CRSElapsedTime-p.ArrDelay+r.LateAircraftDelay) end conditional_min_turn
        from reports r join links l on r.period=l.period and r.csv_row=l.csv_row and r.tail=l.tail
        left join links pl on pl.tail=l.tail and pl.scenario=l.scenario
          and pl.period=l.previous_period and pl.csv_row=l.previous_row
        left join times p on p.period=l.previous_period and p.csv_row=l.previous_row""")
    db.execute(
        """copy (select * from candidates) to ? (format parquet)""", [str(output / "candidates.parquet")]
    )
    db.execute(
        """copy (with aggregate_candidates as (select period,csv_row,count(*) candidates,
        countif(previous_row is null) boundaries,countif(location_screen='location_gap') location_gaps,
        countif(location_screen='location_unknown') location_unknown,
        countif(conditional_cap is null) missing_cap,countif(conditional_min_turn is null) missing_turn,
        min(conditional_cap) cap_min,max(conditional_cap) cap_max,
        min(conditional_min_turn) turn_min,max(conditional_min_turn) turn_max,
        countif(LateAircraftDelay>conditional_cap) cap_exceeded
        from candidates group by 1,2)
        select r.*, coalesce(t.status,'invalid_or_missing_tail') tail_status,
        coalesce(a.candidates,0) candidates, coalesce(a.boundaries,0) boundaries,
        coalesce(a.location_gaps,0) location_gaps, coalesce(a.location_unknown,0) location_unknown,
        a.missing_cap,a.missing_turn,
        case when a.missing_cap=0 then a.cap_min end cap_min,
        case when a.missing_cap=0 then a.cap_max end cap_max,
        case when a.missing_turn=0 then a.turn_min end turn_min,
        case when a.missing_turn=0 then a.turn_max end turn_max,
        case when a.missing_cap=0 then a.cap_exceeded end cap_exceeded_candidates
        from reports r left join aggregate_candidates a using(period,csv_row)
        left join tails t using(tail)) to ? (format parquet)""",
        [str(output / "bounds.parquet")],
    )


def run(source, order, alternatives, output):
    source, order, alternatives, output = (p.resolve() for p in (source, order, alternatives, output))
    if output.exists():
        raise ValueError("output must be a fresh private directory")
    for path in (
        source / "times.parquet",
        order / "links.parquet",
        order / "tails.parquet",
        alternatives / "predecessor_scenarios.parquet",
    ):
        if not path.is_file():
            raise ValueError(f"missing input: {path}")
    output.mkdir(mode=0o700, parents=True)
    with duckdb.connect(
        config={"threads": 2, "memory_limit": "1500MB", "temp_directory": str(output / "spill")}
    ) as db:
        for name, path in (
            ("times", source / "times.parquet"),
            ("links", order / "links.parquet"),
            ("tails", order / "tails.parquet"),
            ("alternatives", alternatives / "predecessor_scenarios.parquet"),
        ):
            db.from_parquet(str(path)).create_view(name)
        calculate(db, output)
        summary = {
            "report_status": dict(
                db.execute(
                    """select tail_status,count(*) from read_parquet(?)
            group by 1""",
                    [str(output / "bounds.parquet")],
                ).fetchall()
            )
        }
        cols = [
            "reports",
            "with_candidates",
            "with_boundaries",
            "with_location_gaps",
            "with_unknown_location",
            "complete_cap_range",
            "complete_turn_range",
            "missing_cap",
            "missing_turn",
        ]
        values = db.execute(
            """select count(*),countif(candidates>0),countif(boundaries>0),
            countif(location_gaps>0),countif(location_unknown>0),countif(cap_min is not null),
            countif(turn_min is not null),countif(candidates>0 and missing_cap>0),
            countif(candidates>0 and missing_turn>0) from read_parquet(?)""",
            [str(output / "bounds.parquet")],
        ).fetchone()
        summary["coverage"] = dict(zip(cols, values, strict=True))
        # Compare predecessor identity sets, not row counts: the earlier approach lists three lags.
        values = db.execute("""select count(*), countif(a.previous_row is not null),
            countif(a.previous_row is null) from (select distinct period,csv_row,previous_period,previous_row from candidates) c left join
            (select distinct period,csv_row,previous_period,previous_row from alternatives
             where previous_row is not null) a
            on c.period=a.period and c.csv_row=a.csv_row and c.previous_period=a.previous_period
            and c.previous_row=a.previous_row where c.previous_row is not null""").fetchone()
        summary["comparison_to_three_lags"] = dict(
            zip(["feasible_predecessor_candidates", "present", "absent"], values, strict=True)
        )
        summary["limitations"] = [
            "Ranges enumerate recorded feasible order scenarios only, conditional on upstream clock bounds and reported tails.",
            "Recorded boundaries, location gaps and unknown locations are retained; swaps and unobserved flights remain possible.",
            "Cap and minimum turn use rotation_alternatives arithmetic with scenario-specific clock offsets; they assume the candidate is the causal predecessor and do not establish attribution.",
            "Candidate counts count feasible scenario rows, including repeated predecessor identities.",
            "A range is suppressed if any feasible candidate lacks an input; tails without feasible enumerated orders have no range.",
            "Comparison uses predecessor identity among all three earlier lag rows, without treating their screens as proof of feasibility.",
        ]
        (output / "summary.json").write_text(json.dumps(summary, indent=2) + "\n")


if __name__ == "__main__":
    os.umask(0o077)
    run(*(Path(arg) for arg in sys.argv[1:]))
