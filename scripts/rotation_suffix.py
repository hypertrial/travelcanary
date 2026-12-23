"""Private, conditional AS-to-HA interisland tail-suffix experiment.

This does not correct source records or establish physical aircraft identity.
"""

import json
import os
import sys
from pathlib import Path

import duckdb

from aviation.archive import ROOT
from scripts.rotation_evidence import validate_air

ISLANDS = "'HNL','OGG','KOA','LIH','ITO','JHM','MKK','LNY'"


def analyze(db, output):
    island = f"Origin in ({ISLANDS}) and Dest in ({ISLANDS}) and Origin<>Dest"
    joined_island = island.replace("Origin", "l.Origin").replace("Dest", "l.Dest")
    db.execute(f"""create temp table candidate_tails as
        select distinct Tail_Number tail from legs where Reporting_Airline='AS' and {island}
        and FlightDate between '2026-01-01' and '2026-04-21'
        and regexp_full_match(Tail_Number,'N[1-9][A-Z0-9]{{0,2}}AS')
        union select distinct left(Tail_Number,length(Tail_Number)-2)||'HA' from legs
        where Reporting_Airline='AS' and {island} and FlightDate between '2026-01-01' and '2026-04-21'
        and regexp_full_match(Tail_Number,'N[1-9][A-Z0-9]{{0,2}}AS')""")
    db.execute(f"""create temp table population as
        select l.*, t.st,t.latest,t.fin,t.TaxiOut t_out,t.TaxiIn t_in,t.AirTime t_air,
        case when l.Reporting_Airline='AS' and {joined_island}
            and l.FlightDate between '2026-01-01' and '2026-04-21'
            and regexp_full_match(l.Tail_Number,'N[1-9][A-Z0-9]{{0,2}}AS')
            then left(l.Tail_Number,length(l.Tail_Number)-2)||'HA' else l.Tail_Number end scenario_tail,
        ({joined_island}) interisland
        from legs l semi join candidate_tails k on l.Tail_Number=k.tail
        join times t using(period,csv_row)""")
    db.execute("""create temp table eligible as select *, st+t_out start_air,fin-t_in end_air
        from population where Cancelled=0 and Diverted=0 and DivAirportLandings=0
        and st=latest and t_out>=0 and t_in>=0 and t_air>0
        and ActualElapsedTime=t_out+t_in+t_air and Tail_Number is not null""")
    # Pair all changed eligible legs with all eligible legs, including changed/changed
    # collisions. Stable identifiers canonically order and deduplicate each pair.
    db.execute("""create temp table changed_pairs as
        with candidates as (
          select a.period am,a.csv_row ar,b.period bm,b.csv_row br
          from eligible a join eligible b on a.Tail_Number=b.Tail_Number
          where a.scenario_tail<>a.Tail_Number
            and a.end_air>b.start_air+2 and b.end_air>a.start_air+2
          union
          select a.period am,a.csv_row ar,b.period bm,b.csv_row br
          from eligible a join eligible b on a.scenario_tail=b.scenario_tail
          where a.scenario_tail<>a.Tail_Number
            and a.end_air>b.start_air+2 and b.end_air>a.start_air+2
        ), canonical as (
          select distinct least((am,ar),(bm,br)) x, greatest((am,ar),(bm,br)) y
          from candidates where (am,ar)<>(bm,br)
        )
        select a.period a_month,a.csv_row a_row,b.period b_month,b.csv_row b_row,
          a.Tail_Number a_tail,b.Tail_Number b_tail,a.scenario_tail a_scenario,b.scenario_tail b_scenario,
          a.FlightDate a_date,b.FlightDate b_date,a.Origin a_origin,a.Dest a_dest,
          b.Origin b_origin,b.Dest b_dest,
          least(a.end_air,b.end_air)-greatest(a.start_air,b.start_air) shared_minutes,
          a.Tail_Number=b.Tail_Number before_equal,a.scenario_tail=b.scenario_tail after_equal
        from canonical c join eligible a on (a.period,a.csv_row)=c.x
        join eligible b on (b.period,b.csv_row)=c.y
        where a.end_air>b.start_air+2 and b.end_air>a.start_air+2""")
    db.execute("copy changed_pairs to ? (format parquet)", [str(output / "changed_pairs.parquet")])
    for name, query in {
        "daily_suffix.csv": f"""select FlightDate,Reporting_Airline,
            case when {island} then 'interisland' else 'other' end route_group,
            right(Tail_Number,2) suffix,count(*) records from legs
            where Reporting_Airline in ('AS','HA') group by all order by 1,2,3,4""",
        "route_suffix.csv": f"""select period,Reporting_Airline,Origin,Dest,right(Tail_Number,2) suffix,
            count(*) records,count(distinct Tail_Number) tails from legs
            where Reporting_Airline in ('AS','HA') and {island} group by all order by 1,2,3,4,5""",
        "stem_month.csv": f"""select period,Reporting_Airline,regexp_replace(Tail_Number,'(AS|HA)$','') stem,
            right(Tail_Number,2) suffix,count(*) records from legs where {island}
            and Reporting_Airline in ('AS','HA') and regexp_full_match(Tail_Number,'N[1-9][A-Z0-9]{{0,2}}(AS|HA)')
            group by all order by 1,2,3,4""",
    }.items():
        db.execute(f"copy ({query}) to ? (header,format csv)", [str(output / name)])
    summary = dict(
        zip(
            ("eligible_relabelled", "resolved_pairs", "new_pairs", "unchanged_pairs"),
            (
                db.execute("select count(*) from eligible where scenario_tail<>Tail_Number").fetchone()[0],
                *db.execute("""select countif(before_equal and not after_equal),
                    countif(not before_equal and after_equal),countif(before_equal and after_equal)
                    from changed_pairs""").fetchone(),
            ),
            strict=True,
        )
    )
    summary["existing_evidence_resolved"] = db.execute("""select count(*) from changed_pairs p
        join air_evidence e on ((e.a_month,e.a_row,e.b_month,e.b_row)=(p.a_month,p.a_row,p.b_month,p.b_row)
        or (e.a_month,e.a_row,e.b_month,e.b_row)=(p.b_month,p.b_row,p.a_month,p.a_row))
        where p.before_equal and not p.after_equal""").fetchone()[0]
    summary["existing_evidence_resolved_clocks_agree"] = db.execute("""select count(*) from changed_pairs p
        join air_evidence e on ((e.a_month,e.a_row,e.b_month,e.b_row)=(p.a_month,p.a_row,p.b_month,p.b_row)
        or (e.a_month,e.a_row,e.b_month,e.b_row)=(p.b_month,p.b_row,p.a_month,p.a_row))
        where p.before_equal and not p.after_equal and e.clocks_agree""").fetchone()[0]
    summary["limitations"] = [
        "Hypothetical suffix relabeling, not a source correction or proof of aircraft identity.",
        "Scenario applies to AS interisland records from 2026-01-01 through 2026-04-21 only; all routes in the specified island set.",
        "Pairs require unambiguous UTC departure, no recorded diversion or intermediate landing, valid elapsed arithmetic, and more than two shared airborne minutes.",
        "New pairs have not been independently checked against wheel clocks or tracking; changed/changed collisions are included.",
        "Daily and route suffix distributions and stem matching describe recorded data; they do not prove a fleet-wide mapping.",
    ]
    (output / "summary.json").write_text(json.dumps(summary, indent=2) + "\n")


def run(source, output):
    source, output = source.resolve(), output.resolve()
    if (
        output.exists()
        or output.is_relative_to(ROOT)
        or output.is_relative_to(source)
        or source.is_relative_to(output)
    ):
        raise ValueError("fresh separate output required")
    validate_air(source)
    inputs = sorted(source.glob("20??-??.parquet"))
    if len(inputs) != 36 or not all((source / f"{n}.parquet").is_file() for n in ("times", "air_evidence")):
        raise ValueError("expected 36 monthly partitions, times and air evidence")
    output.mkdir(mode=0o700, parents=True)
    with duckdb.connect(
        config={"threads": 2, "memory_limit": "1500MB", "temp_directory": str(output / "spill")}
    ) as db:
        db.from_parquet([str(p) for p in inputs]).create_view("legs")
        for name in ("times", "air_evidence"):
            db.from_parquet(str(source / f"{name}.parquet")).create_view(name)
        analyze(db, output)


if __name__ == "__main__":
    os.umask(0o077)
    run(Path(sys.argv[1]), Path(sys.argv[2]))
