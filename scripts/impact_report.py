"""Private exploratory reconciliation across frozen impact runs."""

import json
import subprocess
import sys
from html import escape
from pathlib import Path

import duckdb
import z3

from aviation.archive import ROOT, filehash
from scripts.impactc import MONTHS, SNAPSHOT


def require(ok, label):
    if not ok:
        raise ValueError(label)


def load(p):
    return json.loads(p.read_text())


def verify_inputs(data, work, a, b, c, j):
    source = data / "rotations-v1"
    hashes = load(source / "manifest.json")["artifacts"]
    wanted = {
        "times": "rotations-v1/times.parquet",
        "protocol": "impact-v1/protocol.txt",
        **{k: "rotation-bounds-checked/" + k + ".parquet" for k in ["bounds", "candidates"]},
        "bounds_summary": "rotation-bounds-checked/summary.json",
    }
    inputs = {}
    for pairs in [
        a["input_sha256"],
        j["inputs"],
        {v: b["input_sha256"][k] for k, v in wanted.items()},
        {
            "rotations-v1/times.parquet": c["inputs"]["times.parquet"],
            "impact-v1/protocol.txt": c["inputs"]["protocol.txt"],
        },
    ]:
        for name, digest in pairs.items():
            p = (data / name).resolve()
            require(
                p.is_relative_to(data) and inputs.setdefault(name, digest) == digest, "mixed input editions"
            )
    for name, digest in inputs.items():
        require(filehash(data / name) == digest, name)
    require(inputs["impact-v1/protocol.txt"] == (work / "protocol.sha256").read_text().split()[0], "protocol")
    require(filehash(work / "protocol.txt") == inputs["impact-v1/protocol.txt"], "replay protocol")
    require(c["months"] == MONTHS, "missing or reordered months")
    for m in MONTHS:
        for ext in ["checked", "parquet", "json"]:
            name = f"{m}.{ext}"
            require(filehash(source / name) == hashes[name], name)
            inputs["rotations-v1/" + name] = hashes[name]
        digest = (source / f"{m}.checked").read_text().strip()
        meta, observed = load(source / f"{m}.json")
        rules = data / f"audit36/rules/{m}.json"
        require(
            digest == observed == hashes[f"{m}.parquet"] and meta[0] == load(rules)["inputs"]["source"], m
        )
        inputs[str(rules.relative_to(data))] = filehash(rules)
    return inputs


def certify(out, groups, flips, common):
    m, lo, hi, x = z3.Ints("m lo hi x")

    def excess(c):
        return z3.If(m > c, m - c, 0)

    s = z3.Solver()
    s.add(
        m >= 0,
        lo >= 0,
        lo <= x,
        x <= hi,
        z3.Or(excess(hi) > excess(x), excess(x) > excess(lo), excess(x) + z3.If(x < m, x, m) != m),
    )
    require(s.check() == z3.unsat, "range arithmetic")
    (out / "range.smt2").write_text(s.to_smt2())
    model = ROOT / "proofs/Attribution.lean"
    lines = [model.read_text(), "open Attribution"]
    for row in flips:
        minutes, before, after, first, second = row
        lines.append(
            f"example : excess {minutes} {before} = {first} ∧ excess {minutes} {after} = {second} ∧ ({first} = 0 ↔ {second} ≠ 0) := by decide"
        )
    counts = [r[1] for r in groups]
    lines.append(f"example : ({counts} : List Nat).sum = 21136886 := by decide")
    if common[-1] == 0:
        lines.append(
            f"example : ({common[2]} : Nat) = {common[3]} ∧ ({common[3]} : Nat) = {common[4]} := by decide"
        )
    path = out / "Observed.lean"
    path.write_text("\n".join(lines) + "\n")
    result = subprocess.run(["lean", str(path)], cwd=model.parent, check=True, capture_output=True, text=True)
    (out / "lean.log").write_text(result.stdout + result.stderr + "Lean passed\n")


def check_cohort(db, expected):
    scenarios = {"reported", "island", "joint", "tracked_mainland_only"}
    require(set(expected) == scenarios, "scenarios")
    require(
        not db.execute("""with wanted as (
      select period,csv_row,LateAircraftDelay as minutes,scenario from baseline cross join
      (values ('reported'),('island'),('joint'),('tracked_mainland_only')) s(scenario)),
      saved as (select period,csv_row,minutes,scenario from sensitivity)
      select * from ((from wanted except all from saved) union all (from saved except all from wanted)) limit 1""").fetchall(),
        "cohort mismatch",
    )
    require(
        not db.execute("""select 1 from sensitivity s join baseline b using(period,csv_row)
        where cap<0 or excess is distinct from case when cap is not null then greatest(0,minutes-cap) end
        or (scenario='reported' and (cap is distinct from before_cap or previous is distinct from before_previous_period||'_'||before_previous_row))
        or (scenario='island' and (cap is distinct from after_cap or previous is distinct from after_previous_period||'_'||after_previous_row))
        limit 1""").fetchall(),
        "invalid scenario values",
    )
    totals = db.execute("""select s.scenario,count(*),sum(s.minutes),count(s.cap),sum(coalesce(s.excess,0)>0),
        sum(coalesce(s.excess,0)),sum(if(s.cap is null,s.minutes,0)),sum(s.previous is distinct from b.previous)
        from sensitivity s join sensitivity b using(period,csv_row) where b.scenario='reported' group by 1""").fetchall()
    names = [
        "records",
        "recorded_minutes",
        "conditional",
        "exceeded",
        "excess_minutes",
        "unresolved_minutes",
        "changed_previous",
    ]
    require({s: dict(zip(names, v, strict=True)) for s, *v in totals} == expected, "scenario totals")


def reconcile(db, out):
    # Rebuild the endpoints from the raw candidate set, independently of bounds.
    db.execute("""create temp table limits as select period,csv_row,
        bool_and(location_screen is not distinct from 'same_airport' and previous_arrival_delay is not null) usable,
        min(greatest(0,previous_arrival_delay)) low, max(greatest(0,previous_arrival_delay)) high
        from candidates group by 1,2""")
    bad = db.execute("""select count(*) from claims c full join limits l using(period,csv_row)
        where c.csv_row is null or (coalesce(l.usable,false) and c.screen not like 'positive_exceeds_%')
        or (c.screen like 'positive_exceeds_%' and (l.usable is distinct from true
        or (l.low,l.high) is distinct from (c.cap_min,c.cap_max)
        or c.unsupported_min is distinct from greatest(0,c.LateAircraftDelay-l.high)
        or c.unsupported_max is distinct from greatest(0,c.LateAircraftDelay-l.low)))""").fetchone()[0]
    require(not bad, "independent cap reconstruction")
    groups = db.execute("""select screen,count(*),sum(LateAircraftDelay),sum(unsupported_min)
        from claims group by screen order by screen""").fetchall()
    db.execute("""create temp table wide as pivot sensitivity on scenario
        using first(previous) as prev, first(cap) as cap, first(excess) as excess
        group by period,csv_row,minutes""")
    require(
        db.execute("""select count(*) from (select period,csv_row from sensitivity group by all
       having count(distinct scenario)<>4 or count(*)<>4 or count(distinct minutes)<>1)""").fetchone()[0]
        == 0,
        "scenario grain",
    )
    require(
        not db.execute("""select count(*) from
        (select * from wide where reported_prev is distinct from island_prev) w
        full join queue q using(period,csv_row)
        where w.minutes is distinct from q.LateAircraftDelay or w.reported_cap is distinct from q.before_cap
        or w.island_cap is distinct from q.after_cap""").fetchone()[0],
        "queue mismatch",
    )
    db.execute("""create temp table flips as select * from wide where
        (reported_excess>0)<>(island_excess>0)""")
    flips = db.execute(
        "select minutes,reported_cap,island_cap,reported_excess,island_excess from flips order by period,csv_row"
    ).fetchall()
    db.execute(
        "copy (select * from flips order by period,csv_row) to ? (header,format csv)",
        [str(out / "flips.csv")],
    )
    summary = db.execute("""select count(*),count(*) filter(where reported_prev=joint_prev),
        count(joint_cap),sum(minutes) from flips""").fetchone()
    common = db.execute("""select count(*),sum(minutes),sum(reported_excess),sum(island_excess),sum(joint_excess),sum(reported_excess<>island_excess or reported_excess<>joint_excess)
      from wide where reported_cap is not null and island_cap is not null and joint_cap is not null""").fetchone()
    return groups, flips, summary, common


def render(out, summary, rows):
    flips, restored, usable, minutes = summary["island_flips"]
    common, claims, r, i, j, changed = summary["common_support"]
    total = sum(row[2] for row in rows)
    evaluable = sum(row[3] for row in rows)
    flagged = sum(row[4] for row in rows)
    amount = sum(row[5] for row in rows)
    note = f"""# Aircraft identity and delay attribution

Private exploratory edition. Release withheld. No independent operational labels.

Dated registry snapshots cover {summary["registry_coverage"]["target_available"]} of the 511 Alaska targets. They cannot establish which aircraft operated a flight.

Of 511 changed Alaska predecessors, {flips} cross the conditional threshold ({minutes} recorded minutes).
Joint changes restore the reported predecessor in {restored} of these. Only {usable} retain an evaluable joint bound.
On the same {common:,} evaluable records ({claims:,} minutes), the recorded, island and joint scenarios leave {r:,}, {i:,} and {j:,} minutes above the modeled cap. The excess changes on {changed:,} of these records.

Across all carriers, {flagged:,} of {total:,} positive reports exceed all modeled same-airport predecessor caps. The minimum conditional excess sums to {amount:,} minutes. The screen leaves {total - evaluable:,} positive reports unresolved.
The exploratory identity sample contains {summary["identity_sample"]:,} records. The single snapshot lacks a matching entry for {summary["identity_missing"]:,} records under the registry screen. Registrations can change over time. Unknowns remain unclassified. The model uses previous arrival delay and assumes a causal recorded predecessor. Swaps, absent legs and identity uncertainty can invalidate that assumption. No minutes are reassigned. The registry screen uses a single April snapshot. Neither the screen nor the controls establish prevalence.
"""
    (out / "report.md").write_text(note)
    (out / "requests.md").write_text("""# Draft only · carrier operations and BTS
For the flights listed in priority.csv, please provide the planned and final registrations, prior legs, substitution timestamps, scheduled turns, actual gate times, original and revised cause minutes, allocation procedures, and records of exceptions. Please include the listed comparison flight where available. Exclude personal information. Resolve the source row references using the service month, carrier and route before sending. These are research leads only.
""")
    body = "".join("<tr>" + "".join(f"<td>{escape(str(v))}</td>" for v in row) + "</tr>" for row in rows)
    (out / "index.html").write_text(
        """<!doctype html><meta charset=utf-8><title>Aircraft and delay audit</title>
<style>body{font:17px/1.55 system-ui;margin:4% auto;max-width:1050px;color:#16324a}article{max-width:76ch;white-space:pre-line}td,th{padding:.4em;text-align:right;border-bottom:1px solid #ddd}input{font:inherit}a{color:#075c66}</style>
<article>"""
        + escape(note)
        + """</article>
<a href="flips.csv">Threshold changes</a> · <a href="priority.csv">Priority cases and controls</a> ·
<a href="Observed.lean">Lean certificate</a> · <a href="summary.json">Summary</a>
<h2>Conditional screen by carrier and month</h2><label>Filter <input id="filter" placeholder="AS or 2026-01"></label>
<table><thead><tr><th>Carrier<th>Month<th>Positive<th>Evaluable<th>Above cap<th>Minimum excess minutes</thead><tbody>"""
        + body
        + """</tbody></table>
<script>document.querySelector('input').oninput=e=>{for(const r of document.querySelectorAll('tbody tr'))r.hidden=!r.textContent.toLowerCase().includes(e.target.value.toLowerCase())}</script>"""
    )


def verify_outputs(folder, summary, names):
    outputs = summary.get("outputs")
    require(isinstance(outputs, dict) and set(outputs) == names, f"{folder.name} output inventory")
    for name in names:
        path = folder / name
        require(
            not path.is_symlink() and path.is_file() and filehash(path) == outputs[name],
            f"{folder.name}/{name} digest",
        )


def check_registry_counts(db, context, identity):
    counts = dict(
        db.execute("""select role || '_' || snapshot,count(*) from requests group by 1""").fetchall()
    )
    require(counts == context["counts"], "dated coverage mismatch")
    missing = db.execute("select sum(registry_missing) from strata").fetchone()[0]
    require(missing == identity["registry_missing_rows"], "registry missing count mismatch")


def run(data, work, out):
    require(not out.exists() and not out.is_relative_to(ROOT), "fresh private output required")
    dirs = [work / n for n in ["impacta", "impactb", "impactc-screen4", "joint-03"]]
    a, b, c, j = [load(p / "summary.json") for p in dirs]
    inputs = verify_inputs(data, work, a, b, c, j)
    dated = work / "dated"
    context = load(dated / "summary.json")
    verify_outputs(dirs[0], a, {"evidence_queue.csv", "impact_by_month_route.csv"})
    verify_outputs(
        dirs[1], b, {"classified.parquet", "strata.csv", "sample.parquet", "priority_controls.parquet"}
    )
    verify_outputs(dirs[2], c, {"sample.parquet", "registry.csv", "controls.parquet", "strata.csv"})
    verify_outputs(dirs[3], j, {"sensitivity.csv"})
    verify_outputs(dated, context, {"requests.csv", "request.md"})
    require(context["queue"] == a["outputs"]["evidence_queue.csv"], "dated context")
    require(c["inputs"]["impactc.py"] == filehash(ROOT / "scripts/impactc.py"), "identity code")
    snapshots = dict(context["snapshots"])
    registry = c["inputs"]["registry"]
    require(
        registry["date"] == SNAPSHOT
        and snapshots.setdefault(SNAPSHOT, registry["sha256"]) == registry["sha256"],
        "registry edition",
    )
    for day, digest in snapshots.items():
        name = f"alaska-v2/sources/aircraft-{day}.db"
        require(
            (data / name).resolve().is_relative_to(data) and filehash(data / name) == digest,
            "registry digest",
        )
        inputs[name] = digest
    out.mkdir(parents=True, mode=0o700)
    with duckdb.connect(
        config={"threads": 1, "memory_limit": "1400MB", "max_temp_directory_size": "0GB"}
    ) as db:
        for name, path in {
            "claims": dirs[1] / "classified.parquet",
            "candidates": data / "rotation-bounds-checked/candidates.parquet",
            "sampled": dirs[2] / "sample.parquet",
        }.items():
            db.from_parquet(str(path)).create_view(name)
        for name, path in {
            "requests": dated / "requests.csv",
            "queue": dirs[0] / "evidence_queue.csv",
            "sensitivity": dirs[3] / "sensitivity.csv",
            "strata": dirs[2] / "strata.csv",
        }.items():
            db.read_csv(str(path), header=True).create_view(name)
        db.from_parquet(str(data / "rotation-impact-complete/comparison.parquet")).create_view("baseline")
        check_registry_counts(db, context, c)
        check_cohort(db, j["scenarios"])
        groups, flips, summary, common = reconcile(db, out)
        require(
            {s: n for s, n, *_ in groups} == b["rows_by_screen"]
            and sum(r[1] for r in groups) == b["rows"] == c["population"] == 21136886,
            "population",
        )
        require(
            db.execute("""with totals as (select carrier,period,count(*) n from claims group by all),
        checks as (select carrier,period,sum(population) n from strata group by all)
        select count(*) from totals full join checks using(carrier,period) where totals.n is distinct from checks.n""").fetchone()[
                0
            ]
            == 0,
            "carrier month mismatch",
        )
        db.execute(
            """copy (select s.period,s.csv_row,s.carrier,s.screen identity_screen,x.screen delay_screen,
            s.inclusion_probability,x.LateAircraftDelay,x.unsupported_min,q.priority
            from sampled s join claims x using(period,csv_row) left join queue q using(period,csv_row)
            order by 1,2) to ? (header, format csv)""",
            [str(out / "linked_sample.csv")],
        )
        require(
            db.execute(
                "select count(distinct (period,csv_row)) from read_csv(?)", [str(out / "linked_sample.csv")]
            ).fetchone()[0]
            == c["sample_rows"],
            "linked sample",
        )
        rows = db.execute("""select carrier,period,count(*),count(unsupported_min),count(*) filter(where unsupported_min>0),coalesce(sum(unsupported_min),0)
        from claims where LateAircraftDelay>0 group by all order by 1,2""").fetchall()
        db.execute(
            """copy (with ranked as (select *,row_number() over(partition by carrier,period order by unsupported_min desc,csv_row) n
        from claims where unsupported_min>0), top_cases as (select * from ranked where n=1),
        controls as (select carrier,period,Origin,Dest,min(csv_row) control_row from claims
        where unsupported_max=0 group by all)
        select t.*,c.control_row from top_cases t left join controls c using(carrier,period,Origin,Dest)
        order by unsupported_min desc,period,csv_row) to ? (header, format csv)""",
            [str(out / "priority.csv")],
        )
        require(
            len(rows) > 0
            and sum(r[2] for r in rows) == b["conditional_recorded_positive_screen_bounds"]["denominator"],
            "positive population",
        )
    certify(out, groups, flips, common)
    result = {
        "status": "private exploratory, release withheld",
        "screens": groups,
        "island_flips": summary,
        "common_support": common,
        "scenarios": j["scenarios"],
        "registry_coverage": context["counts"],
        "identity_sample": c["sample_rows"],
        "identity_missing": c["registry_missing_rows"],
    }
    (out / "summary.json").write_text(json.dumps(result, indent=2))
    render(out, result, rows)
    paths = [
        out / name
        for name in (
            "summary.json",
            "flips.csv",
            "priority.csv",
            "requests.md",
            "linked_sample.csv",
            "index.html",
            "report.md",
            "Observed.lean",
            "lean.log",
            "range.smt2",
        )
    ]
    for folder, branch in zip([*dirs, dated], [a, b, c, j, context], strict=True):
        require(load(folder / "summary.json") == branch, "summary changed during replay")
        verify_outputs(folder, branch, set(branch["outputs"]))
        paths.extend(folder / name for name in ["summary.json", *branch["outputs"]])
    (out / "manifest.json").write_text(
        json.dumps(
            {
                "inputs": inputs,
                "files": {str(p.relative_to(work)): filehash(p) for p in paths},
                "code": {
                    str(p.relative_to(ROOT)): filehash(p)
                    for p in [*ROOT.glob("scripts/impact*.py"), ROOT / "proofs/Attribution.lean"]
                },
            },
            sort_keys=True,
            indent=2,
        )
    )


if __name__ == "__main__":
    run(*(Path(p).resolve() for p in sys.argv[1:]))
