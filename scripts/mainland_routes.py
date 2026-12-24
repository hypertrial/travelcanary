"""Private exploratory Hawaii–contiguous-US route comparison from retained traces.

The selected trace receipts are not a complete archive. Associations are provisional.
"""

import csv
import json
import os
import sys
from collections import Counter, defaultdict
from pathlib import Path

from aviation.archive import ROOT, filehash
from aviation.audit_sources import save
from scripts.rotation_alaska import candidates, checked_hits, read, scan
from scripts.rotation_associate import classify
from scripts.rotation_evidence import validate_air
from scripts.rotations import connect

STATES = set(
    "Alabama|Arizona|Arkansas|California|Colorado|Connecticut|Delaware|District of Columbia|Florida|Georgia|Idaho|Illinois|Indiana|Iowa|Kansas|Kentucky|Louisiana|Maine|Maryland|Massachusetts|Michigan|Minnesota|Mississippi|Missouri|Montana|Nebraska|Nevada|New Hampshire|New Jersey|New Mexico|New York|North Carolina|North Dakota|Ohio|Oklahoma|Oregon|Pennsylvania|Rhode Island|South Carolina|South Dakota|Tennessee|Texas|Utah|Vermont|Virginia|Washington|West Virginia|Wisconsin|Wyoming".split(
        "|"
    )
)


def airport_regions(path):
    airports = {r["iata"]: r for r in read(path) if r["iata"]}
    # Match the checked history coordinate edition's PBI alias.
    airports["PBI"] = airports["DJT"]
    return {
        k: (
            "HI"
            if r["country"] == "US" and r["subd"] == "Hawaii"
            else "mainland"
            if r["country"] == "US" and r["subd"] in STATES
            else "other"
        )
        for k, r in airports.items()
    }


def summarize(rows):
    groups = defaultdict(list)
    for r in rows:
        period = "before" if r["FlightDate"] < "2026-04-22" else "after"
        groups[(r["Origin"], r["Dest"], period)].append(r)

    def counts(rs):
        n = len(rs)
        eligible = sum(r["exclusion"] == "eligible" for r in rs)
        baseline = sum(r["status"] == "suffix" for r in rs)
        both = sum(r["status"] == "suffix" and r["both_endpoints"] for r in rs)
        # Conditional on both-endpoint classifications being correct, records with
        # weaker or absent evidence can take either value. These are not confidence intervals.
        opposite = sum(r["status"] in {"same", "other"} and r["both_endpoints"] for r in rs)
        return {
            "records": n,
            "eligible": eligible,
            "exclusions": dict(Counter(r["exclusion"] for r in rs)),
            "statuses": dict(Counter(r["status"] for r in rs)),
            "suffix_one_endpoint": baseline,
            "suffix_both_endpoints": both,
            "both_endpoint_non_suffix": opposite,
            "conditional_suffix_fraction_bounds": [both / n, (n - opposite) / n] if n else None,
        }

    matched = []
    for origin, dest in sorted({(o, d) for o, d, _ in groups}):
        before, after = groups.get((origin, dest, "before"), []), groups.get((origin, dest, "after"), [])
        if before and after:
            b, a = counts(before), counts(after)
            blo, bhi = b["conditional_suffix_fraction_bounds"]
            alo, ahi = a["conditional_suffix_fraction_bounds"]
            matched.append(
                {
                    "origin": origin,
                    "destination": dest,
                    "before": b,
                    "after": a,
                    "conditional_after_minus_before_bounds": [alo - bhi, ahi - blo],
                }
            )
    return {
        "periods": {
            period: counts([r for r in rows if (r["FlightDate"] < "2026-04-22") == (period == "before")])
            for period in ("before", "after")
        },
        "matched_directed_routes": matched,
    }


def run(work, raw, out, reference):
    work, raw, out, reference = (Path(p).resolve() for p in (work, raw, out, reference))
    if out.exists() or any(
        out.is_relative_to(p) or p.is_relative_to(out) for p in (ROOT, work, raw, reference)
    ):
        raise ValueError("fresh separate private output required")
    validate_air(work)
    regions = airport_regions(work / "airports.csv")
    out.mkdir(mode=0o700, parents=True)
    with connect(work) as db:
        db.from_parquet(str(work / "times.parquet")).create_view("times")
        db.execute("create temp table regions(code varchar primary key, region varchar)")
        db.executemany("insert into regions values (?,?)", sorted(regions.items()))
        db.execute("""create temp table population as
          select l.period,l.csv_row,l.FlightDate,l.Flight_Number_Reporting_Airline flight,
          l.Origin,l.Dest,upper(trim(l.Tail_Number)) tail,
          (t.st+t.TaxiOut)*60 takeoff,(t.fin-t.TaxiIn)*60 landing,
          l.period||'_'||l.csv_row leg_id,
          case when l.Cancelled is distinct from 0 then 'cancelled_or_unknown'
          when l.Diverted is distinct from 0 or l.DivAirportLandings is distinct from 0 then 'diverted_or_unknown'
          when t.st is null or t.latest is distinct from t.st or t.fin is null then 'clock_missing_or_ambiguous'
          when l.AirTime is null or l.AirTime<=0 or l.TaxiOut is null or l.TaxiOut<0
            or l.TaxiIn is null or l.TaxiIn<0 or l.ActualElapsedTime is distinct from l.TaxiOut+l.TaxiIn+l.AirTime
            then 'air_time_invalid'
          when not regexp_full_match(coalesce(cast(l.Flight_Number_Reporting_Airline as varchar),''),'[0-9]+') then 'flight_number_invalid'
          when not regexp_full_match(coalesce(upper(trim(l.Tail_Number)),''),'N[1-9][A-Z0-9]{0,4}') then 'tail_invalid'
          else 'eligible' end exclusion
          from legs l left join times t using(period,csv_row)
          join regions o on o.code=l.Origin join regions d on d.code=l.Dest
          where l.Reporting_Airline='AS' and l.FlightDate between '2026-01-01' and '2026-10-31'
          and ((o.region='HI' and d.region='mainland') or (o.region='mainland' and d.region='HI'))""")
        if db.execute("select count(*)-count(distinct leg_id) from population").fetchone()[0]:
            raise ValueError("duplicate flight identity")
        db.execute(
            "copy (select * exclude(exclusion) from population where exclusion='eligible' order by leg_id) to ? (header,format csv)",
            [str(out / "legs.csv")],
        )
        db.execute(
            "copy (select * from population order by leg_id) to ? (header,format csv)",
            [str(out / "population.csv")],
        )
    scan(work, raw, out)
    legs = read(out / "legs.csv")
    hits = defaultdict(list)
    available = defaultdict(set)
    day_logs = {}
    for k, daylegs in candidates(legs).items():
        path = out / (k + ".json")
        if not path.exists():
            continue
        for leg in daylegs:
            available[leg["leg_id"]].add(k)
        for hit in checked_hits(raw / k, daylegs, path):
            hits[hit["leg"]].append(hit)
        day_logs[k] = {"receipt": filehash(raw / k / "receipt.json"), "candidates": filehash(path)}
    population = read(out / "population.csv")
    for r in population:
        result = classify(r, hits[r["leg_id"]]) if available[r["leg_id"]] else {"status": "no_archive"}
        if r["exclusion"] != "eligible":
            result = {"status": "excluded"}
        r["status"] = result["status"]
        r["both_endpoints"] = bool(result.get("origin") and result.get("destination"))
        r["origin_endpoint"] = result.get("origin", False)
        r["destination_endpoint"] = result.get("destination", False)
        r["associated_registration"] = result.get("registration", "")
        r["associated_icao"] = result.get("icao", "")
        r["available_days"] = ",".join(sorted(available[r["leg_id"]]))
    with (out / "flights.csv").open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(population[0]) if population else ["leg_id"])
        w.writeheader()
        w.writerows(population)
    original = json.loads((reference / "evidence/associations.json").read_text())
    controls = {r["control_leg"] for r in read(reference / "match/controls.csv")}
    oldlegs = {r["leg_id"]: r for r in read(reference / "match/legs.csv")}
    expected = {
        k
        for k in controls
        if original[k]["status"] == "suffix"
        and {regions.get(oldlegs[k]["Origin"]), regions.get(oldlegs[k]["Dest"])} == {"HI", "mainland"}
    }
    rows = {r["leg_id"]: r for r in population}
    recovered = {k for k in expected if k in rows and rows[k]["status"] == "suffix"}
    both = {k for k in recovered if rows[k]["both_endpoints"]}
    result = summarize(population)
    result["control_reproduction"] = {
        "reference_suffix_ids": sorted(expected),
        "reproduced_suffix_ids": sorted(recovered),
        "reproduced_both_endpoint_ids": sorted(both),
        "expected_reference_both": sum(
            original[k].get("origin", False) and original[k].get("destination", False) for k in expected
        ),
    }
    result["limitations"] = [
        "Retained selected traces are not a complete archive; available days do not establish coverage.",
        "Suffix associations, including both-endpoint results, are provisional and do not establish aircraft identity or strict acceptance.",
        "Bounds condition on both-endpoint suffix and non-suffix associations being correct; all other records are unconstrained. They are not uncertainty intervals or causal estimates.",
        "Before and after route counts reflect different period lengths; matched routes are directed.",
    ]
    save(out / "summary.json", result)
    save(
        out / "sources.json",
        {
            "work_manifest": filehash(work / "manifest.json"),
            "airports": filehash(work / "airports.csv"),
            "reference_associations": filehash(reference / "evidence/associations.json"),
            "reference_controls": filehash(reference / "match/controls.csv"),
            "code": filehash(Path(__file__)),
            "days": day_logs,
        },
    )
    print(
        json.dumps(
            {
                "periods": result["periods"],
                "control_counts": [len(expected), len(recovered), len(both)],
                "routes": len(result["matched_directed_routes"]),
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    os.umask(0o077)
    run(*sys.argv[1:])
