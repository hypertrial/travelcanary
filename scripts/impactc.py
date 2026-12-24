"""Exploratory all-carrier identity screens; screens are not identity labels."""

import csv
import json
import os
import sqlite3
import sys
from collections import defaultdict
from pathlib import Path

import duckdb

from aviation.archive import ROOT, filehash
from scripts.alaska_registry import releases, snapshot_metadata, verified

SNAPSHOT = "2026-04-22"
MONTHS = [
    f"{y:04}-{m:02}"
    for y, m in [(2023, 11), (2023, 12)]
    + [(y, m) for y in (2024, 2025) for m in range(1, 13)]
    + [(2026, m) for m in range(1, 11)]
]


def registry(data, dest):
    sources = data / "alaska-v2/sources"
    path = sources / f"aircraft-{SNAPSHOT}.db"
    release = releases(sources).get(SNAPSHOT)
    if path.is_symlink() or not release or not verified(path, release):
        raise ValueError("missing or changed registry snapshot")
    groups = defaultdict(list)
    with sqlite3.connect(path.as_uri() + "?mode=ro&immutable=1", uri=True) as db:
        metadata = snapshot_metadata(db, SNAPSHOT)
        if db.execute("select count(*) from master").fetchone()[0] < 250000:
            raise ValueError("incomplete registry snapshot")
        for number, mfr, model in db.execute(
            "select m.n_number,a.mfr,a.model from master m left join acftref a on m.mfr_mdl_code=a.code"
        ):
            if number:
                tail = "N" + number.strip().upper()
                key = (len(tail) >= 4, tail[:-2] if len(tail) >= 4 else tail)
                groups[key].append((tail, (mfr or "").strip().upper(), (model or "").strip().upper()))
    with dest.open("w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["tail", "manufacturer", "model", "alternate_count"])
        for group in groups.values():
            for tail, mfr, model in group:
                n = sum(bool(mfr and model and m and d) and (m, d) != (mfr, model) for _, m, d in group)
                w.writerow([tail, mfr, model, n])
    return {"date": SNAPSHOT, "sha256": release["sha256"], "url": release["url"], "metadata": metadata}


def analyze_month(db, month):
    # Three adjacent periods retain ordinary month-boundary intervals and gaps.
    db.execute(
        """create or replace temp table screened as
        with frame as (select * from times where period in
            (strftime(cast(? || '-01' as date) - interval 1 month,'%Y-%m'), ?,
             strftime(cast(? || '-01' as date) + interval 1 month,'%Y-%m'))),
        valid as (select *, max(fin) over (partition by tail order by st,period,csv_row
                rows between unbounded preceding and 1 preceding) prior_fin,
            lead(st) over (partition by tail order by st,period,csv_row) next_start,
            lag(Dest) over (partition by tail order by st,period,csv_row) prior_dest,
            lag(fin) over (partition by tail order by st,period,csv_row) prior_end
            from frame where tail is not null and trim(tail)<>'' and Cancelled=0
              and Diverted=0 and DivAirportLandings=0 and st=latest and fin=lastfin
              and fin>st and fin-st<=2880),
        selected as (select f.period,f.csv_row,f.carrier,f.tail,f.FlightDate,f.Origin,f.Dest,
            f.st,f.fin, v.prior_dest,v.prior_end,
            v.csv_row is not null eligible,
            coalesce(v.prior_fin>v.st or v.next_start<v.fin,false) overlap,
            coalesce(v.prior_dest<>f.Origin and v.prior_end<=v.st,false) location_gap,
            r.manufacturer,r.model,coalesce(r.alternate_count,0) alternate_count,
            (regexp_full_match(f.tail,'N[A-Z0-9]{1,5}') and r.tail is null) registry_missing
          from frame f left join valid v using(period,csv_row)
          left join reg r on r.tail=f.tail where f.period=?)
        select *, case when overlap and location_gap then 'overlap_gap' when overlap then 'overlap'
            when location_gap then 'location_gap' when registry_missing then 'registry_missing'
            when not eligible then 'incomplete'
            when not coalesce(regexp_full_match(tail,'N[A-Z0-9]{1,5}'),false) then 'unassessed'
            else 'control' end screen,
            sha256('impact-v1|' || period || '|' || cast(csv_row as varchar)) sample_hash
        from selected""",
        [month, month, month, month],
    )
    if db.execute("select count(*)-count(distinct (period,csv_row)) from screened").fetchone()[0]:
        raise ValueError(f"duplicate source or registry keys in {month}")
    db.execute("""insert into strata select period,carrier,screen,count(*) population,
        count(*) filter(where overlap) overlap_count,count(*) filter(where location_gap) location_gaps,
        count(*) filter(where alternate_count>0) registry_alternates,
        count(*) filter(where registry_missing) registry_missing from screened group by 1,2,3""")
    db.execute("""insert into samples select * exclude (rank,n), least(30,n)::double/n inclusion_probability
        from (select *, row_number() over(partition by period,carrier,screen order by sample_hash,csv_row) rank,
          count(*) over(partition by period,carrier,screen) n from screened)
        where rank<=30""")
    db.execute(
        """insert into controls
        with pool as (select carrier,Origin,Dest,arg_min(csv_row,sample_hash) control_row
          from screened where screen='control' group by 1,2,3)
        select c.period,c.csv_row,c.carrier,c.tail,c.FlightDate,c.Origin,c.Dest,p.control_row
        from samples c left join pool p on c.carrier=p.carrier
          and c.Origin=p.Origin and c.Dest=p.Dest
        where c.period=? and c.screen in ('overlap_gap','overlap','location_gap','registry_missing')""",
        [month],
    )


def run(data, out):
    data, out = Path(data).resolve(), Path(out).resolve()
    if out.exists() or out.is_relative_to(ROOT) or out == data or data.is_relative_to(out):
        raise ValueError("fresh separate private output required")
    source = data / "rotations-v1/times.parquet"
    manifest = json.loads((source.parent / "manifest.json").read_text())
    digest = filehash(source)
    if digest != manifest["artifacts"]["times.parquet"]:
        raise ValueError("times digest mismatch")
    protocol = data / "impact-v1/protocol.txt"
    expected = (data / "impact-v1/protocol.sha256").read_text().split()[0]
    if filehash(protocol) != expected:
        raise ValueError("protocol digest mismatch")
    out.mkdir(parents=True, mode=0o700)
    reg = registry(data, out / "registry.csv")
    with duckdb.connect(
        config={
            "threads": 1,
            "memory_limit": "450MB",
            "temp_directory": str(out / "spill"),
            "max_temp_directory_size": "1GB",
        }
    ) as db:
        db.from_parquet(str(source)).create_view("times")
        db.execute(
            "create temp table reg as select * from read_csv(?,header=true)", [str(out / "registry.csv")]
        )
        actual = [x[0] for x in db.execute("select distinct period from times order by 1").fetchall()]
        if actual != MONTHS:
            raise ValueError("unexpected period coverage")
        db.execute(
            "create temp table strata(period varchar, carrier varchar, screen varchar, population bigint, overlap_count bigint, location_gaps bigint, registry_alternates bigint, registry_missing bigint)"
        )
        # Derive sample schema from the first month and create an empty compatible table.
        db.execute("""create temp table samples as select period,csv_row,carrier,tail,FlightDate,Origin,Dest,st,fin,
          cast(null as varchar) prior_dest,cast(null as bigint) prior_end,cast(null as boolean) eligible,
          cast(null as boolean) overlap,cast(null as boolean) location_gap,cast(null as varchar) manufacturer,
          cast(null as varchar) model,cast(null as bigint) alternate_count,cast(null as boolean) registry_missing,cast(null as varchar) screen,
          cast(null as varchar) sample_hash,cast(null as double) inclusion_probability from times limit 0""")
        db.execute("""create temp table controls(period varchar,csv_row bigint,carrier varchar,tail varchar,
          FlightDate date,Origin varchar,Dest varchar,control_row bigint)""")
        for month in MONTHS:
            analyze_month(db, month)
            print(month, flush=True)
        db.execute("copy strata to ? (header, format csv)", [str(out / "strata.csv")])
        db.execute("copy samples to ? (format parquet)", [str(out / "sample.parquet")])
        db.execute("copy controls to ? (format parquet)", [str(out / "controls.parquet")])
        totals = db.execute(
            "select sum(population),sum(overlap_count),sum(location_gaps),sum(registry_alternates),sum(registry_missing) from strata"
        ).fetchone()
        count = db.execute("select count(*) from samples").fetchone()[0]
    result = {
        "months": MONTHS,
        "population": totals[0],
        "overlap_rows": totals[1],
        "location_gap_rows": totals[2],
        "registry_alternate_rows": totals[3],
        "registry_missing_rows": totals[4],
        "sample_rows": count,
        "inputs": {
            "times.parquet": digest,
            "protocol.txt": expected,
            "impactc.py": filehash(Path(__file__)),
            "registry": reg,
        },
        "bounds": {
            "lower": 0,
            "upper": 1,
            "reason": "No independent identity labels; sample screens cannot establish prevalence.",
        },
        "limitations": [
            "Exploratory screens are not independent identity labels or error counts.",
            "Registry is a single dated derivative, not a historical flight identity source; missing registrations and same-prefix alternative models need independent investigation. Non-US registrations are unassessed for registry controls.",
            "Overlap and location continuity use valid exact recorded intervals in adjacent months only; absent or incomplete records and unobserved flights remain.",
            "Controls are selected by lowest frozen hash among all same-carrier/month/route control records, with replacement; unmatched candidates have null control_row.",
            "No missing outcomes were replaced; aircraft and flight date are retained as cluster keys.",
        ],
    }
    result["outputs"] = {
        name: filehash(out / name)
        for name in ("registry.csv", "strata.csv", "sample.parquet", "controls.parquet")
    }
    (out / "summary.json").write_text(json.dumps(result, indent=2) + "\n")
    return result


if __name__ == "__main__":
    os.umask(0o077)
    print(json.dumps(run(*sys.argv[1:]), indent=2))
