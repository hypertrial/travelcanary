"""Exploratory all-carrier screens conditional on recorded feasible predecessors."""

import json
import os
import sys
from pathlib import Path

import duckdb

from aviation.archive import ROOT, filehash


def classify(db):
    for (period,) in db.execute(
        "select distinct period from times where period between '2023-11' and '2026-10'"
    ).fetchall():
        if db.execute(
            "select count(*) from (select csv_row from times where period=? group by 1 having count(*)<>1)",
            [period],
        ).fetchone()[0]:
            raise ValueError("duplicate source identity")
    if db.execute(
        "select count(*) from (select period,csv_row from bounds group by 1,2 having count(*)<>1)"
    ).fetchone()[0]:
        raise ValueError("duplicate bounds identity")
    if db.execute("""select count(*) from bounds b left join times t using(period,csv_row)
        where t.csv_row is null or b.tail is distinct from t.tail
        or b.LateAircraftDelay is distinct from t.LateAircraftDelay
        or t.Cancelled is distinct from 0 or t.Diverted is distinct from 0""").fetchone()[0]:
        raise ValueError("bounds mismatch")
    db.execute("""create temp view classified as select t.period,t.csv_row,t.carrier,t.FlightDate,
        t.Origin,t.Dest,t.tail,t.LateAircraftDelay,t.Cancelled,t.Diverted,
        b.tail_status,b.candidates,b.boundaries,b.location_gaps,b.location_unknown,
        b.cap_min,b.cap_max,b.turn_min,b.turn_max,
        case when t.LateAircraftDelay is null then 'delay_missing'
          when t.LateAircraftDelay<=0 then 'nonpositive'
          when t.Cancelled is distinct from 0 or t.Diverted is distinct from 0 then 'positive_ineligible'
          when b.csv_row is null then 'positive_missing_bounds'
          when b.tail_status is distinct from 'feasible' or coalesce(b.candidates,0)<=0 then 'positive_unresolved'
          when b.boundaries is distinct from 0 or b.location_gaps is distinct from 0 or b.location_unknown is distinct from 0
            or b.missing_cap is distinct from 0 or b.cap_min is null or b.cap_max is null or b.cap_min<0 or b.cap_max<b.cap_min then 'positive_incomplete'
          when t.LateAircraftDelay>b.cap_max then 'positive_exceeds_all_caps'
          when t.LateAircraftDelay>b.cap_min then 'positive_exceeds_some_caps'
          else 'positive_exceeds_no_caps' end screen
        from times t left join bounds b using(period,csv_row)
        where t.period between '2023-11' and '2026-10'""")
    db.execute("""create temp view results as select *,
        case when screen like 'positive_exceeds_%' then greatest(0,LateAircraftDelay-cap_max) end unsupported_min,
        case when screen like 'positive_exceeds_%' then greatest(0,LateAircraftDelay-cap_min) end unsupported_max
        from classified""")


def run(data, output):
    data, output = Path(data).resolve(), Path(output).resolve()
    if (
        output.exists()
        or output.is_relative_to(ROOT)
        or output.is_relative_to(data / "rotations-v1")
        or output.is_relative_to(data / "rotation-bounds-checked")
    ):
        raise ValueError("fresh private output required")
    inputs = {
        "times": data / "rotations-v1/times.parquet",
        "bounds": data / "rotation-bounds-checked/bounds.parquet",
        "candidates": data / "rotation-bounds-checked/candidates.parquet",
        "bounds_summary": data / "rotation-bounds-checked/summary.json",
        "protocol": data / "impact-v1/protocol.txt",
    }
    hashes = {key: filehash(path) for key, path in inputs.items()}
    output.mkdir(mode=0o700, parents=True)
    with duckdb.connect(
        config={
            "threads": 1,
            "memory_limit": "800MB",
            "temp_directory": str(output / "spill"),
            "max_temp_directory_size": "0GB",
        }
    ) as db:
        for name in ("times", "bounds"):
            db.from_parquet(str(inputs[name])).create_view(name)
        classify(db)
        db.execute(
            "copy results to ? (format parquet, compression zstd)", [str(output / "classified.parquet")]
        )
        db.execute("drop view results")
        db.from_parquet(str(output / "classified.parquet")).create_view("results")
        db.execute(
            """copy (select carrier,period,screen,count(*) records,
            count(distinct tail) aircraft,count(distinct FlightDate) dates,
            sum(LateAircraftDelay) recorded_minutes,sum(unsupported_min) conditional_unsupported_min,
            sum(unsupported_max) conditional_unsupported_max from results group by all order by 1,2,3)
            to ? (format csv, header)""",
            [str(output / "strata.csv")],
        )
        # A month is the largest sampling partition; never spill a global sort.
        parts = output / "sample_parts"
        parts.mkdir(mode=0o700)
        periods = db.execute("select distinct period from results order by period").fetchall()
        for (period,) in periods:
            db.execute(
                """copy (select * exclude (n,rn), n stratum_size, least(30,n)::double/n inclusion_probability
                from (select *, count(*) over(partition by carrier,period,screen) n,
                  row_number() over(partition by carrier,period,screen
                  order by sha256('impact-v1|'||period||'|'||csv_row::varchar),csv_row) rn
                  from results where period=?) where rn<=30) to ? (format parquet, compression zstd)""",
                [str(parts / (period + ".parquet")), period],
            )
        db.execute(
            "copy (select * from read_parquet(?)) to ? (format parquet, compression zstd)",
            [str(output / "sample.parquet"), str(parts / "*.parquet")],
        )
        for part in parts.iterdir():
            part.unlink()
        parts.rmdir()
        db.execute(
            """copy (with cases as (select *,row_number() over
            (partition by carrier,period,Origin,Dest order by unsupported_min desc,csv_row) match_rank
            from read_parquet(?) where screen='positive_exceeds_all_caps'),
            controls as (select *,row_number() over
            (partition by carrier,period,Origin,Dest order by sha256('impact-v1|'||period||'|'||csv_row::varchar),csv_row) match_rank
            from read_parquet(?) where screen='nonpositive')
            select c.period,c.carrier,c.Origin,c.Dest,c.csv_row case_row,c.tail case_tail,
            c.FlightDate case_date,c.LateAircraftDelay,c.unsupported_min,c.unsupported_max,
            c.inclusion_probability case_inclusion_probability,
            k.csv_row control_row,k.tail control_tail,k.FlightDate control_date,
            k.inclusion_probability control_inclusion_probability
            from cases c left join controls k on c.carrier=k.carrier and c.period=k.period
            and c.Origin=k.Origin and c.Dest=k.Dest and c.match_rank=k.match_rank
            order by c.unsupported_min desc,c.period,c.csv_row)
            to ? (format parquet, compression zstd)""",
            [
                str(output / "priority_controls.parquet"),
                str(output / "sample.parquet"),
                str(output / "sample.parquet"),
            ],
        )
        counts = dict(db.execute("select screen,count(*) from results group by screen").fetchall())
        positives = sum(value for key, value in counts.items() if key.startswith("positive_"))
        identified = counts.get("positive_exceeds_all_caps", 0)
        unknown = sum(
            value
            for key, value in counts.items()
            if key
            in (
                "positive_exceeds_some_caps",
                "positive_incomplete",
                "positive_unresolved",
                "positive_ineligible",
                "positive_missing_bounds",
            )
        )
        summary = {
            "conditional_recorded_positive_screen_bounds": {
                "denominator": positives,
                "lower_count": identified,
                "upper_count": identified + unknown,
                "interpretation": "Arithmetic identification interval for the recorded-positive screen under feasible-candidate assumptions; unknown screens are allowed either classification. Not a prevalence or causal estimate.",
            },
            "input_sha256": hashes,
            "outputs": {
                name: filehash(output / name)
                for name in [
                    "classified.parquet",
                    "strata.csv",
                    "sample.parquet",
                    "priority_controls.parquet",
                ]
            },
            "rows_by_screen": counts,
            "rows": sum(counts.values()),
            "priority_cases_and_matched_controls": dict(
                zip(
                    ("cases", "matched"),
                    db.execute(
                        "select count(*),count(control_row) from read_parquet(?)",
                        [str(output / "priority_controls.parquet")],
                    ).fetchone(),
                    strict=True,
                )
            ),
            "limitations": [
                "Exploratory: no independent labels, prevalence estimate, causal attribution, or aircraft identity is established.",
                "Screens and unsupported minute ranges are conditional on each feasible recorded predecessor being causal and on upstream time bounds; swaps, missing flights, and data errors remain possible.",
                "All feasible candidates must have known locations and caps, no recorded boundary or gap; ineligible, missing and unresolved records remain in denominators.",
                "Controls match sampled records on carrier, month and route without replacement where available; unmatched cases are retained. Sampling probabilities are stratum probabilities, not matched-pair probabilities.",
                "Totals are descriptive; aircraft and date columns enable clustering, but no inferential intervals are claimed.",
            ],
        }
        (output / "summary.json").write_text(json.dumps(summary, indent=2) + "\n")
    return summary


if __name__ == "__main__":
    os.umask(0o077)
    print(json.dumps(run(*sys.argv[1:]), indent=2))
