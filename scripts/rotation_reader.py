"""Offline case browser for the frozen private study. Never authorizes release."""

import csv
import json
import os
import sys
from collections import Counter, defaultdict
from datetime import UTC, datetime
from decimal import Decimal
from pathlib import Path

import duckdb

from aviation.archive import ROOT, filehash
from scripts.rotation_alaska import read


def unique(rows, key):
    result = {r[key]: r for r in rows}
    if len(result) != len(rows):
        raise ValueError(f"duplicate {key}")
    return result


def require(path, expected):
    if filehash(path) != expected:
        raise ValueError(f"mismatched evidence {path}")


def utc(value):
    return datetime.fromtimestamp(float(value), UTC).isoformat(timespec="microseconds").replace("+00:00", "Z")


def cases(match, evidence):
    legs = unique(read(match / "legs.csv"), "leg_id")
    links = json.loads((evidence / "associations.json").read_bytes())
    obs = unique(read(evidence / "observations.csv"), "case_id")
    pairs = unique(read(match / "cases.csv"), "case_id")
    if set(obs) - set(pairs) or set(links) != set(legs):
        raise ValueError("orphaned evidence")
    groups = defaultdict(Counter)
    rows = []
    for key, c in pairs.items():
        a, b = [legs[c[f"leg_{side}"]] for side in "ab"]
        x, y = [links[r["leg_id"]] for r in [a, b]]
        if a["tail"] != b["tail"] or c["clocks_agree"] != "true":
            raise ValueError("invalid case")
        counts = groups[a["period"]]
        counts["cases"] += 1
        status = "Incomplete"
        if "icao" in x and "icao" in y:
            if x["icao"] == y["icao"]:
                raise ValueError("same address requires review")
            counts["distinct"] += 1
            status = "Distinct"
            if {x["status"], y["status"]} == {"same", "suffix"}:
                counts["suffix"] += 1
        details = []
        if key in obs:
            p = obs[key]
            if (p["icao_a"], p["icao_b"]) != (x["icao"], y["icao"]):
                raise ValueError("address mismatch")
            status = "Certified"
            counts["certified"] += 1
            if all(h["origin"] and h["destination"] for h in (x, y)):
                counts["strict"] += 1
            dt = abs(Decimal(p["time_a"]) - Decimal(p["time_b"]))
            gap = abs(Decimal(p["lat_a"]) - Decimal(p["lat_b"])) * 110
            if dt > 60 or gap <= 220:
                raise ValueError("separation")
            details = [f"{dt.normalize():f} s", f"≥{int(gap):,} km"]

        point = obs.get(key)

        def describe(r, h, side, p=point):
            text = f"{r['FlightDate']} · ASA{r['flight']} {r['Origin']}–{r['Dest']} · " + h.get(
                "registration", h["status"]
            )
            if p is not None:
                text += f" · {h['icao']} · {utc(p['time_' + side])} ({p['lat_' + side]}, {p['lon_' + side]})"
            return text

        rows.append(
            [status, a["tail"], describe(a, x, "a"), describe(b, y, "b"), *details, key]
            if details
            else [status, a["tail"], describe(a, x, "a"), describe(b, y, "b"), "—", "—", key]
        )
    return sorted(rows), groups


def render(rows, report):
    from html import escape

    payload = json.dumps(rows, ensure_ascii=False).replace("<", "\\u003c")
    return (
        """<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Flight evidence · TravelCanary</title>
<style>body{margin:4vw auto;max-width:1220px;padding:0 20px;font:16px/1.55 system-ui;color:#162e39;background:#faf9f4}
h1{font:500 clamp(32px,5vw,58px) Georgia;margin:.4em 0}strong,a{color:#006454}article{max-width:850px;white-space:pre-line}
section{overflow:auto}table{border-collapse:collapse;font-size:14px}td,th{padding:10px;text-align:left;border-bottom:1px solid #ccd5d4;vertical-align:top}
th{background:#193644;color:white}td:last-child{overflow-wrap:anywhere}input,button,select{padding:10px;border:1px solid #79918e;background:white;color:inherit;font:inherit;margin:4px}button{cursor:pointer}button:disabled{opacity:.5}</style>
<strong>TRAVELCANARY &nbsp; / &nbsp; PRIVATE EXPLORATORY STUDY</strong><h1>One tail, two flights</h1>
<article>"""
        + escape(report)
        + """</article>
<p><a href="monthly.csv">Monthly counts</a> · <a href="manifest.json">Evidence hashes</a> · <a href="../rotation-evidence-checked/observations.csv">Positions</a> · <a href="../rotation-error/Robust.lean">Error proof</a> · <a href="../rotation-schedule-rebuilt/schedule_observed.csv">Schedule rates</a></p>
<p><a href="../rotation-rules/causes.csv">Five delay causes</a> · <a href="../rotation-bootstrap/scenario_rates.csv">Schedule sensitivity</a> · <a href="../rotation-standardize/exact.csv">Exact comparisons</a> · <a href="../rotation-suffix-checked/daily_suffix.csv">Daily labels</a> · <a href="../rotation-other-checked/observations.csv">Other carriers</a></p>
<p><a href="../rotation-ranks/rank_bounds.csv">Rank intervals</a> · <a href="../rotation-orders-replay/conflicts.csv">Gate conflicts</a> · <a href="../rotation-gate-proof/Gate.lean">Gate proofs</a></p>
<h2>Alaska overlap records</h2>
<label>Search <input id="query" placeholder="Flight, tail, airport or date"></label>
<select id="status" aria-label="Evidence"><option>All</option><option>Certified</option><option>Distinct</option><option>Incomplete</option></select>
<button id="prev">Previous</button><button id="next">Next</button> <output id="total"></output>
<section><table><thead><tr><th>Evidence</th><th>BTS tail</th><th>Flight A · ADS-B</th><th>Flight B · ADS-B</th><th>Time gap</th><th>Latitude bound</th><th>Source rows</th></tr></thead><tbody></tbody></table></section>
<script>
const data="""
        + payload
        + """, $=id=>document.getElementById(id);
let start=0;
function show(offset=0){
 const q=$('query').value.trim().toLowerCase(),s=$('status').value;
 const found=data.filter(row=>(s==='All'||row[0]===s)&&row.join(' ').toLowerCase().includes(q));
 start=offset;
 const body=document.querySelector('tbody');body.replaceChildren();
 for(const row of found.slice(start,start+25)){const tr=body.insertRow();for(const cell of row)tr.insertCell().textContent=cell}
 $('total').textContent=found.length?(start+1)+'–'+Math.min(start+25,found.length)+' of '+found.length:'No matches';
 $('prev').disabled=start===0;$('next').disabled=start+25>=found.length;
}
$('query').oninput=$('status').onchange=()=>show();
$('next').onclick=()=>show(start+25);$('prev').onclick=()=>show(start-25);show();
</script></html>"""
    )


def run(root):
    root = root.resolve()
    if root.is_relative_to(ROOT):
        raise ValueError("private output required")
    out = root / "rotation-audit"
    inputs = {}

    def path(name):
        p = root / ("rotation-" + name)
        inputs[str(p.relative_to(root))] = filehash(p)
        return p

    def load(name):
        return json.loads(path(name).read_bytes())

    e = root / "rotation-evidence-checked"
    m = root / "rotation-match-checked"
    sources = load("evidence-checked/sources.json")
    for key, folder in [("inputs", m), ("outputs", e)]:
        for name, value in sources[key].items():
            require(folder / name, value)
    for name, value in sources["analysis"].items():
        require(ROOT / ("proofs" if name.endswith(".lean") else "scripts") / name, value)
    for day, (receipt, match) in sources["days"].items():
        require(root / "rotation-raw" / day / "receipt.json", receipt)
        require(m / f"{day}.json", match)
    original = load("original3/summary.json")
    require(m / "legs.csv", original["legs_sha256"])
    if (
        original["status"] != "passed"
        or original["exceptions"]
        or original["rows_checked"] != len(read(m / "legs.csv"))
    ):
        raise ValueError("unverified original flights")
    replay = load("replay-checked/summary.json")
    for name in ("observations.csv", "witnesses.json"):
        require(e / name, replay["input_sha256"][name])
    rows, groups = cases(m, e)
    totals = sum(groups.values(), Counter())
    summary = load("evidence-checked/summary.json")
    proof = load("error/receipt.json")
    require(e / "observations.csv", proof["observations"])
    require(ROOT / "proofs/PositionError.lean", proof["model"])
    require(root / "rotation-error/Robust.lean", proof["proof"])
    if (
        replay["status"] != "passed"
        or replay["pairs"] != proof["pairs"]
        or totals["cases"] != summary["pairs"]
        or totals["certified"] != proof["pairs"]
        or proof["pairs"] != summary["certified"]
        or totals["distinct"] != summary["counts"]["distinct"]
        or totals["suffix"] != summary["counts"]["suffix_pair"]
    ):
        raise ValueError("inconsistent evidence counts")
    scenario = load("suffix-checked/summary.json")
    require(root / "rotation-suffix-checked/Scenario.lean", load("suffix-checked/receipt.json")["proof"])
    island = load("island-final/results.json")["summary"]
    before = Counter(island["before"])
    after = Counter(island["after_AS"]) + Counter(island["after_other"])
    bounds = load("bounds-checked/summary.json")["coverage"]
    with duckdb.connect() as db:
        n, exceed, contiguous, contiguous_exceed = db.execute(
            "select count(cap_max),countif(LateAircraftDelay>cap_max),countif(location_gaps=0 and cap_max is not null),countif(location_gaps=0 and LateAircraftDelay>cap_max) from read_parquet(?)",
            [str(path("bounds-checked/bounds.parquet"))],
        ).fetchone()
    if n != bounds["complete_cap_range"]:
        raise ValueError("bounds coverage")
    schedule = load("schedule-proof/schedule-proof.json")
    rates = path("schedule-rebuilt/schedule_observed.csv")
    require(rates, load("schedule-rebuilt/schedule.stamp")[rates.name])
    results = read(rates)
    flights = sum(int(r["flights"]) for r in results)
    if flights != schedule["matched_flights"] or not schedule["frozen_compared"]:
        raise ValueError("schedule coverage")
    observed, prior = [
        sum(round(float(r[k]) * int(r["flights"])) for r in results)
        for k in ("observed_late_rate", "prior_median_late_rate")
    ]
    checks = load("incremental/summary.json")
    orders = load("orders-replay/summary.json")
    gate = load("gate-proof/receipt.json")
    frozen = load("order-final/summary.json")
    require(path("gate-proof/Gate.lean"), gate["proof"])
    require(ROOT / "proofs/Orders.lean", gate["model"])
    require(path("orders-replay/conflicts.csv"), gate["conflicts"])
    require(ROOT / "proofs/Suffix.lean", load("suffix-checked/receipt.json")["model"])
    if (
        gate["rejected"] != orders["rejected"]
        or orders["accepted"] + orders["rejected"] != orders["examined"]
        or orders["links"] != frozen["scenario_leg_rows"]
        or orders["files"]["times.parquet"] != checks["input_sha256"]["times.parquet"]
    ):
        raise ValueError("recorded order disagreement")
    for name in ("tails.parquet", "links.parquet"):
        require(path("order-final/" + name), orders["files"][name])
    rank = load("ranks/summary.json")
    require(path("ranks/rank_bounds.csv"), rank["rank_bounds_sha256"])
    require(path("schedule-rebuilt/schedule.stamp"), rank["schedule_stamp_sha256"])
    bounds_rows = read(path("ranks/rank_bounds.csv"))
    if len(bounds_rows) != 2 * rank["carrier_years"]:
        raise ValueError("rank coverage")
    exact_ranks = sum(r["rank_lower"] == r["rank_upper"] for r in bounds_rows)

    cap = load("cap-checked/summary.json")
    if (
        checks["status"] != "passed"
        or checks["edge_difference_rows"]
        or checks["schedule_difference_rows"]
        or checks["schedule_cells"] != schedule["cells"]
    ):
        raise ValueError("incremental mismatch")
    if cap["reports_expected"] != bounds["reports"] or any(
        cap[k]
        for k in (
            "bounds_missing",
            "bounds_extra_or_incorrect",
            "candidates_missing",
            "candidates_extra_or_incorrect",
        )
    ):
        raise ValueError("conditional bound disagreement")
    envelope = load("envelopes-checked/summary.json")
    require(path("envelopes-checked/mapping.csv"), envelope["mapping"])
    require(ROOT / "proofs/Envelopes.lean", envelope["theorem"])
    require(path("suffix-checked/Scenario.lean"), envelope["proof"])
    if envelope["changed"] != scenario["eligible_relabelled"]:
        raise ValueError("scenario coverage")
    standard = load("standardize/summary.json")
    require(path("standardize/exact.csv"), standard["exact"])
    require(path("schedule-rebuilt/schedule.stamp"), standard["stamp"])
    bootstrap = load("bootstrap/summary.json")
    cross = Counter()
    for r in read(path("bootstrap/scenario_rates.csv")):
        if r["prior_min_n"] == "1" and r["scenario"] == "prior_median":
            cross.update(
                {
                    k: int(r[k])
                    for k in ("flights", "observed_late", "scenario_late", "newly_late", "newly_on_time")
                }
            )
    if (
        cross["flights"] != flights
        or cross["observed_late"] != observed
        or cross["scenario_late"] != prior
        or prior - observed != standard["net_late"]
        or prior - observed != cross["newly_late"] - cross["newly_on_time"]
    ):
        raise ValueError("crossing mismatch")
    other = load("other-checked/summary.json")["pairs"]
    extra = load("other-replay/summary.json")
    confidence = load("other-error/receipt.json")
    require(path("other-checked/observations.csv"), extra["observations"])
    require(path("other-checked/observations.csv"), confidence["observations"])
    require(path("other-error/Robust.lean"), confidence["proof"])
    if (
        sum(other.values()) != load("patterns/summary.json")["pairs"]
        or extra["pairs"] != other["separated"]
        or extra["pairs"] != confidence["pairs"]
    ):
        raise ValueError("other carrier reconciliation")
    require(ROOT / "scripts/rotation_rules.py", load("rules/manifest.json")["script_sha256"])
    for filename in [
        "rules/causes.csv",
        "rules/populations.csv",
        "bootstrap/duration_changes.csv",
        "bootstrap/disruptions.csv",
        "suffix-checked/daily_suffix.csv",
        "other-checked/details.json",
    ]:
        path(filename)
    report = f"""Of {len(rows):,} overlapping Alaska pairs, {totals["distinct"]:,} matched distinct aircraft addresses. In {totals["suffix"]:,}, one registration agreed and the other retained the digits with HA replacing AS. The July exception had two HA registrations with different numbers. Pairs can share flights.

Original BTS ZIP replay checked {original["rows_checked"]:,} flight records. A separate replay found the reported observations in {replay["archive_members"]:,} original ADS-B trace members from {replay["archive_days"]} UTC dates.

Certified means Lean checked position arithmetic for {proof["pairs"]:,} pairs under the speed and error model. Only {totals["strict"]:,} of these matched near both airports on both flights. Distinct means two addresses without a position certificate. Incomplete means at least one match is missing. Flight dates are local service dates and observation times are UTC.

The contradiction survives ±60 seconds and ±0.1° latitude per point at 500 m/s, assuming at least 110 km per degree of latitude. Trace selection, clock reconstruction, callsign association and aircraft identity remain empirical.

On available dates the separate two-airport test found {before["suffix"]:,} suffix matches in {before.total():,} eligible pre-April 22 flights and {after["same"]:,} agreements in {after.total():,} later flights. Among matched interisland controls, {summary["unique_legs"]["control_island"]["suffix"]:,} also showed the suffix pattern. Coverage is selective and controls can be reused. Changing {scenario["eligible_relabelled"]:,} eligible island labels through April 21 would remove {scenario["resolved_pairs"]:,} conflicts and add {scenario["new_pairs"]:,} in the scenario. The envelope check covered {envelope["rows"]:,} normalized intervals. Originals remain intact.

Other carriers · Among {sum(other.values()):,} additional pairs, {other["outside_selection"]:,} were outside the local selection, {other["incomplete"]:,} had incomplete matches, {other["distinct"]:,} matched distinct addresses without a certificate and {other["separated"]:,} passed the position check.

Recorded gate histories · {orders["examined"]:,} clock scenarios examined. {orders["accepted"]:,} were feasible and {orders["rejected"]:,} had a Lean-checked conflicting pair. {orders["unresolved_tails"]:,} registration histories could not be evaluated. {frozen["missing_or_invalid_tail_rows"]:,} records lacked an eligible US tail. These are strict recorded intervals without a rounding allowance.

Delay attribution · {exceed:,} of {n:,} reports with complete ranges exceed every candidate's prior delay cap. Excluding location gaps leaves {contiguous_exceed:,} of {contiguous:,}. There were {bounds["reports"]:,} positive reports. Swaps, missing legs and discontinuities limit interpretation.

Schedules · {observed:,} of {flights:,} matched arrivals were late. Holding operations fixed and using prior-year median schedules gives {prior:,} late arrivals. There were {cross["newly_late"]:,} crossings into late status and {cross["newly_on_time"]:,} in the opposite direction. Exact shared-route weighting reversed {standard["reversals"]} of {standard["comparisons"]} airline-year comparisons. Allowing missing routes to have any late rate from zero to one gives {exact_ranks} exact ranks in {len(bounds_rows)} carrier-year and metric combinations. The {bootstrap["draws"]:,} date resamples per group hold benchmarks fixed. This descriptive comparison cannot establish intent or a causal effect.

Rebuild · Month-by-month and full calculations agreed on {checks["edge_rows"]:,} earliest-start rows and {checks["schedule_cells"]:,} schedule cells. This check excludes downstream rates and alternative histories.

Release withheld pending complete coverage review, historical exceptions, independent reproduction and approval."""
    out.mkdir(mode=0o700)
    with (out / "monthly.csv").open("w") as f:
        writer = csv.writer(f)
        keys = ["cases", "distinct", "suffix", "certified", "strict"]
        writer.writerow(["first_leg_month", *keys])
        for month, c in sorted(groups.items()):
            writer.writerow([month, *[c[k] for k in keys]])
    (out / "review.md").write_text(report + "\n")
    (out / "index.html").write_text(render(rows, report))
    manifest = dict(
        status="withheld",
        inputs=inputs,
        reader=filehash(Path(__file__)),
        code={
            str(p.relative_to(ROOT)): filehash(p)
            for pattern in ("scripts/rotation*.py", "proofs/*.lean", "scripts/build-*", "docs/rotation*.md")
            for p in ROOT.glob(pattern)
            if p.is_file()
        },
        outputs={p.name: filehash(p) for p in out.iterdir()},
    )
    (out / "manifest.json").write_text(json.dumps(manifest, indent=2, sort_keys=True))


if __name__ == "__main__":
    os.umask(0o077)
    run(Path(sys.argv[1]))
