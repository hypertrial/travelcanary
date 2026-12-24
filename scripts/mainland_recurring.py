"""Look up accepted perturbations in all period flights, including unselected services."""

import csv
import json
import os
import sys
from pathlib import Path

import duckdb

from aviation.archive import ROOT, filehash
from scripts.mainland_release import load, require


def run(base):
    require(not base.is_relative_to(ROOT), "private output required")
    inputs = base / "challenge/perturbation_hits.json"
    hits = load(inputs)
    work = base.parent / "rotations-v1"
    out = base / "recurring"
    db = duckdb.connect(config={"threads": 2})
    db.read_parquet([str(work / f"2026-{i:02}.parquet") for i in range(1, 11)]).create_view("legs")
    db.read_parquet(str(work / "times.parquet")).create_view("times")
    db.execute(
        "create table trials(id varchar,kind varchar,orig varchar,dest varchar,flight int,dep bigint,arr bigint,dual_endpoint boolean,primary key(id,kind))"
    )
    db.executemany(
        "insert into trials values (?,?,?,?,?,?,?,?)",
        [
            (
                h["leg_id"],
                h["kind"],
                leg["Origin"],
                leg["Dest"],
                int(leg["flight"]),
                int(leg["takeoff"]),
                int(leg["landing"]),
                h["association"]["origin"] and h["association"]["destination"],
            )
            for h in hits
            for leg in [h["mutated_leg"]]
        ],
    )
    # Include adjacent local dates by searching by UTC proximity instead of service date.
    rows = db.execute("""with real as (
    select l.period,l.csv_row,l.Origin,l.Dest,try_cast(l.Flight_Number_Reporting_Airline as int) flight,
    (t.st+t.TaxiOut)*60 takeoff,(t.fin-t.TaxiIn)*60 landing
    from legs l join times t using(period,csv_row)
    where l.Reporting_Airline='AS' and t.st=t.latest and t.fin=t.lastfin and l.Cancelled=0 and l.Diverted=0)
    select id,kind,dual_endpoint,count(real.period) services,
      min(greatest(abs(dep-takeoff),abs(arr-landing))) best_max_seconds
    from trials left join real on orig=Origin and trials.dest=real.Dest and trials.flight=real.flight
    and abs(dep-takeoff)<=3600 and abs(arr-landing)<=3600
    and real.period||'_'||real.csv_row<>id
    group by id,kind,dual_endpoint order by id,kind""").fetchall()
    require(len(rows) == len(hits), "trial coverage")
    out.mkdir(mode=0o700)
    with (out / "services.csv").open("x", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(["leg_id", "kind", "both", "services_within_hour", "nearest_max_seconds"])
        writer.writerows(rows)
    summary = {}
    for kind in sorted({r[1] for r in rows}):
        g = [r for r in rows if r[1] == kind]
        summary[kind] = dict(
            matches=len(g),
            both=sum(r[2] for r in g),
            near=sum(r[4] is not None and r[4] <= 180 for r in g),
            both_near=sum(r[2] and r[4] is not None and r[4] <= 180 for r in g),
        )
    (out / "summary.json").write_text(
        json.dumps(
            dict(
                input=filehash(inputs),
                code=filehash(Path(__file__)),
                services=filehash(out / "services.csv"),
                results=summary,
            ),
            indent=2,
        )
    )
    print(summary)


if __name__ == "__main__":
    os.umask(0o077)
    run(Path(sys.argv[1]).resolve())
