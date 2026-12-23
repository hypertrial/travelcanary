"""Private study reader and cross-checks."""

import html
import json
import os
import sys
from pathlib import Path

from aviation.archive import ROOT, filehash
from aviation.audit_sources import WINDOW, save
from scripts.rotation_certify import certify
from scripts.rotation_tracking import run as tracking
from scripts.rotation_verify import BINARY, verify
from scripts.rotation_witness import witnesses
from scripts.rotations import connect, validate_stage


def render(summary):
    parts = [
        """<!doctype html><meta charset=utf-8><title>TravelCanary | Aircraft histories</title>
    <style>body{font:17px/1.6 system-ui;max-width:950px;margin:4em auto;color:#183748;padding:1em}
    summary{font-weight:bold;cursor:pointer}details{border-top:1px solid #bdd;padding:1em}
    pre{white-space:pre-wrap}a{color:#057569}</style>
    <h1>Aircraft histories · 36 months</h1><b>Private exploratory candidate · release blocked</b>
    <p>November 2023 – October 2026. A prior recorded leg may differ from the actual predecessor.
    A screen cannot establish a reporting violation, aircraft identity or deliberate padding.</p>
    <p><a href="schedule_pairwise.csv">Pairwise comparisons</a> ·
    <a href="schedule_observed.csv">Matched rates</a> · <a href="tracking_coverage.csv">Tracking coverage</a> · <a href="AirProof.lean">Interval proofs</a></p>"""
    ]
    for k, v in summary.items():
        parts.append(
            f"<details open><summary>{html.escape(k)}</summary><pre>{html.escape(json.dumps(v, indent=2))}</pre></details>"
        )
    return "".join(parts)


def report(work):
    if work.is_relative_to(ROOT) or work.stat().st_mode & 0o077:
        raise ValueError("private directory required")
    for month in WINDOW:
        if (work / f"{month}.checked").read_text() != filehash(work / f"{month}.parquet"):
            raise ValueError(month)
    for stage in ("schedule", "history"):
        validate_stage(work, stage)
    with connect(work) as db:
        for name in ("times", "pairs", "movement", "allocation", "schedule_benchmarks", "schedule_pairwise"):
            db.from_parquet(str(work / f"{name}.parquet")).create_view(name)
        db.execute("""create temp table matched as select l.DepDelay,l.ActualElapsedTime,l.ArrDelay,b.prior_median_minutes,b.prior_n,b.prior_actual_median_minutes,b.year
        from legs l join schedule_benchmarks b on l.Reporting_Airline=b.Reporting_Airline and l.Origin=b.Origin and l.Dest=b.Dest and year(l.FlightDate)=b.year and month(l.FlightDate)=b.month
        and if(dayofweek(l.FlightDate) in (0,6),'weekend','weekday')=b.weekday_class
        and l.CRSDepTime//300*3=b.departure_window
        where b.prior_n is not null and l.CRSDepTime between 0 and 2359 and l.CRSDepTime%100<60 and l.CRSElapsedTime>0 and l.Cancelled=0 and l.Diverted=0 and l.DepDelay is not null and l.ActualElapsedTime>0 and l.ArrDelay is not null""")

        def row(q):
            cursor = db.execute(q)
            return dict(zip([x[0] for x in cursor.description], cursor.fetchone(), strict=True))

        schedule = json.loads((work / "schedule.json").read_bytes())
        if db.execute("select count(*) from matched").fetchone()[0] != schedule["matched_flights"]:
            raise ValueError("matched population")
        summary = {
            "Coverage": row(
                "select count(*) as flights,count(st) timed,countif(st<>latest) ambiguous,countif(zone is null) unmapped from times"
            ),
            "Movement screens": row(
                "select count(*) flagged,countif(prior_max>latest+1) gate_overlap,countif(air_overlap>1) adjacent_air_overlap,countif(screen='gap') distance_screen from movement"
            ),
            "Recorded predecessor screens": dict(
                db.execute("select screen,count(*) from pairs group by 1").fetchall()
            ),
            "Cause screens": dict(
                db.execute("select allocation,count(*) from allocation group by 1").fetchall()
            ),
            "Schedule coverage": schedule,
            "Prior schedule median": row(
                """select count(*) n,countif(ArrDelay>=15) observed_late,countif(v>=15) adjusted_late,countif(v>=15 and ArrDelay<15) newly_late,countif(v<15 and ArrDelay>=15) newly_on_time,countif(prior_n>=20) prior_sample_at_least_20 from (select *,DepDelay+ActualElapsedTime-prior_median_minutes v from matched)"""
            ),
            "Pairwise ranking sensitivity": row(
                "select count(*) comparisons,countif((observed_a-observed_b)*(counterfactual_a-counterfactual_b)<0) reversals from schedule_pairwise"
            ),
            "Airborne overlaps allowing one minute per endpoint": witnesses(db, work),
            "Tracking": tracking(db, work),
            "Lean arithmetic tuples checked": verify(db),
            "Limitations": [
                "Attribution uses adjacent recorded legs only. Missing legs, swaps and unknown turns remain unresolved.",
                "Distance screen assumes 1500 km/h and 20 km allowance. NAS floor is a conditional screen.",
                "Lean checks arithmetic only. Eligibility, links, ranks, medians, matching and evidence are empirical.",
            ],
        }
        (lean,) = ROOT.glob(".tools/lean/lean-4.35.0-*/bin/lean")
        certify(work, lean)
        summary["Airborne evidence by first operating carrier"] = {
            c: dict(pairs=n, matching_clocks=k, registrations=t)
            for c, n, k, t in db.execute("""
            select l.Reporting_Airline,count(*),countif(a.clocks_agree),count(distinct l.Tail_Number)
            from air_evidence a join legs l on l.period=a.a_month and l.csv_row=a.a_row group by 1
            """).fetchall()
        }
        summary["Sensitivity with at least 20 baseline flights"] = row("""select count(*) as flights,
        countif(ArrDelay>=15) observed_late,countif(DepDelay+ActualElapsedTime-prior_median_minutes>=15) previous_schedule_late,
        countif(DepDelay+ActualElapsedTime-prior_actual_median_minutes>=15) previous_actual_late from matched where prior_n>=20""")
        summary["Conditional turnaround bounds"] = row("""select count(*) as within_prior_delay,
        countif(min_turn<=20) at_20,countif(min_turn<=30) at_30,countif(min_turn<=45) at_45,countif(min_turn<=60) at_60
        from pairs where screen='within_cap'""")
        save(work / "results.json", summary)
        (work / "index.html").write_text(render(summary))
        print(summary)
        files = [
            *ROOT.glob("scripts/rotation*.py"),
            BINARY,
            ROOT / "proofs/Rotations.lean",
            ROOT / "scripts/build-rotations",
        ]
        save(
            work / "manifest.json",
            {
                "code": {str(p.relative_to(ROOT)): filehash(p) for p in files},
                "artifacts": {
                    p.name: filehash(p)
                    for p in work.iterdir()
                    if p.is_file() and p.name != "manifest.json" and p.suffix not in (".log",)
                },
            },
        )


if __name__ == "__main__":
    os.umask(0o077)
    report(Path(sys.argv[1]).resolve())
