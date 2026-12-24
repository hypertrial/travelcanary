"""Generate an offline private review page and a content inventory."""

import json
import os
import sys
from html import escape
from pathlib import Path

from aviation.archive import ROOT, filehash
from scripts.mainland_release import load, read, require, review_pins


def verify_summary(base):
    challenge = load(base / "challenge/summary.json")
    require(challenge["script_sha256"] == filehash(ROOT / "scripts/mainland_challenge.py"), "stale challenge")
    expected = {
        "evidence/witnesses.json",
        "evidence/observations.csv",
        "evidence/associations.json",
        "match/legs.csv",
        "match/cases.csv",
        "match/controls.csv",
    }
    require(set(challenge["input_sha256"]) == expected, "missing challenge input")
    for key in expected:
        require(
            challenge["input_sha256"][key] == filehash(base.parent / "rotation-extended" / key),
            "stale challenge input",
        )
    provider = load(base / "provider/summary.json")
    airports = filehash(base.parent / "rotations-v1/airports.csv")
    require(challenge["airport_sha256"] == airports == provider["airports"], "stale airports")
    for i in range(1, 11):
        name = f"{i:02}.csv"
        require(provider["samples"][name] == filehash(base / "ax" / name), "stale sample")
    sensitivity = load(base / "sensitivity/summary.json")["inputs"]
    require(
        provider["code"] == filehash(ROOT / "scripts/mainland_provider.py")
        and provider["flights"] == filehash(base / "routes/flights.csv") == sensitivity["flights_sha256"]
        and provider["output"] == filehash(base / "provider/300.csv") == sensitivity["provider_sha256"]
        and sensitivity["code_sha256"] == filehash(ROOT / "scripts/mainland_sensitivity.py"),
        "stale comparison",
    )


def render(base):
    out = base / "review"
    require(not base.is_relative_to(ROOT) and not out.is_symlink(), "private output required")
    require(load(out / "review-pins.json") == review_pins(base, out), "stale review evidence")
    verify_summary(base)
    result = load(out / "summary.json")
    provider = load(base / "provider/summary.json")["results"]["300"]
    tests = load(base / "challenge/summary.json")["perturbation_counts"]
    gate = result["gate"]
    require(not gate["eligible"], "new release review required")

    def line(era):
        r = result["periods"][era]
        ax = provider[era]["classification"]
        return f"{r['suffix']:,} of {r['accepted']:,} screened flights showed the suffix change among {r['records']:,} records. ADS-B Exchange separately showed it on {ax.get('suffix', 0):,} of {sum(ax.get(k, 0) for k in ('suffix', 'same', 'other')):,} unique matches."

    recurring = load(base / "recurring/summary.json")
    require(
        recurring["input"] == filehash(base / "challenge/perturbation_hits.json")
        and recurring["code"] == filehash(ROOT / "scripts/mainland_recurring.py")
        and recurring["services"] == filehash(base / "recurring/services.csv"),
        "stale service comparison",
    )
    contrasts = recurring["results"]
    wrong = contrasts["wrong_callsign"]
    dual = sum(r["both"] for r in contrasts.values())
    nearby = sum(r["both_near"] for r in contrasts.values())
    accepted = {r["leg_id"] for r in read(out / "review.csv") if r["screen"] == "accepted"}
    require(len(accepted) == gate["population"], "review count")
    pairs = read(base / "provider/300.csv")
    overlap = [r for r in pairs if r["leg_id"] in accepted and r["comparison"] in ("agree", "disagree")]
    matches = sum(r["comparison"] == "agree" for r in overlap)
    common = [r for r in read(out / "routes.csv") if int(r["accepted"]) > 0]
    shared = {r["origin"] + "-" + r["destination"] for r in common if r["era"] == "before"} & {
        r["origin"] + "-" + r["destination"] for r in common if r["era"] == "after"
    }

    def paired(era):
        group = [r for r in common if r["era"] == era and r["origin"] + "-" + r["destination"] in shared]
        return f"{sum(int(r['suffix']) for r in group)} of {sum(int(r['accepted']) for r in group)}"

    records = sum(r["records"] for r in result["periods"].values())
    disputed = result["screens"].get("source_clock_discrepancy", 0)
    intro = f"""# Alaska registration study
Private exploratory results · January through October 2026

**Before April 22.** {line("before")}

**From April 22.** {line("after")}

**Interpretation.** On the affected flights, BTS reported a registration ending in AS. The tracking match had the same digits and ended in HA. Both feeds can share onboard signals. Coverage varies sharply by date. This study cannot establish the cause, fleet-wide prevalence or a precise day of transition on mainland routes.

**Comparable routes.** Across {len(shared)} directed routes with screened flights in both periods, {paired("before")} showed the suffix pattern before the change and {paired("after")} afterward. Both providers supplied comparable matches for {len(overlap)} screened flights and agreed on registration and address for {matches}. Of the comparable flights, {sum(r["era"] == "before" for r in overlap)} were before April 22. Among the agreements, {sum(r["comparison"] == "agree" and r["classification"] == "suffix" for r in overlap)} showed the suffix pattern.

**Coverage.** The original flight records and the route census agree on {records:,} flight identities. Flights excluded for clock discrepancies total {disputed}. All 24 original discoveries reproduced in the initial comparison, 14 with both endpoints. After requiring complete archive checks, {result["discovery"]["accepted"]} meet the stricter screen. The second provider covers first-of-month samples only.

**Reliability withheld.** Independent operational labels remain unavailable for the {gate["population"]:,} accepted flights. Treating every unresolved assignment as potentially wrong leaves no useful upper limit below 1%. This worst case is not an observed error rate. The 952 position certificates remain conditional on their original associations.

**Challenge.** Of {sum(tests["wrong_callsign"].values()):,} callsign substitutions, {wrong["matches"]} passed the baseline and {wrong["both"]} passed both endpoints. Across all six perturbations, {dual} matched at both endpoints. For {nearby} of those, a different reported flight on the same route with the test callsign was within three minutes at both ends. Recurring service can therefore explain some test matches. Trials overlap and do not supply independent labels.

**Scope of proof.** Lean checks the aggregate accounting, conditional bounds and decision threshold. Empirical matches, source authenticity, sampling assumptions and aircraft assignments remain outside those proofs.
"""
    (out / "results.md").write_text(intro)
    rows = read(out / "routes.csv")

    def cell(v):
        return "<td>" + escape(str(v)) + "</td>"

    table = "".join(
        "<tr>"
        + "".join(
            cell(r[k])
            for k in (
                "origin",
                "destination",
                "era",
                "records",
                "accepted",
                "suffix",
                "same",
                "other",
                "unresolved",
            )
        )
        + "</tr>"
        for r in rows
    )
    controls = "".join(
        "<tr>"
        + cell(name)
        + cell(sum(c.values()))
        + cell(sum(c.get(k, 0) for k in ("same", "suffix", "other")))
        + cell(c.get("ambiguous", 0))
        + "</tr>"
        for name, c in sorted(tests.items())
    )
    paragraphs = "".join(
        "<p><b>" + escape(t.split("**")[1]) + "</b>" + escape(t.split("**")[2]) + "</p>"
        for t in intro.split("\n\n")[1:]
    )
    page = (
        """<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Alaska • Flight evidence</title><style>
body{background:#f5f5ee;color:#153837;font:16px/1.55 system-ui;margin:4vw auto;padding:0 4vw;max-width:1060px}
h1,h2{font:normal clamp(27px,4vw,48px) Georgia;letter-spacing:-.03em;margin:15px 0}
h2{font-size:28px}small,b,a{color:#006961}p{max-width:80ch}section{overflow:auto;max-height:430px;margin:14px 0 34px}
table{width:100%;border-collapse:collapse;font-variant-numeric:tabular-nums;background:white;text-align:right}
td,th{padding:9px 13px;border-bottom:1px solid #d6dfdb}th{position:sticky;top:0;background:#164a49;color:white}td:first-child,th:first-child{text-align:left}
input,select{font:inherit;padding:5px;border:1px solid #709998;border-radius:4px}a{margin-right:14px}
</style><main><small>TRAVELCANARY &nbsp; / &nbsp; PRIVATE RESEARCH &nbsp; / &nbsp; JAN–OCT 2026</small>
<h1>Alaska registration study</h1>"""
        + paragraphs
        + """
<h2>Hawaii–mainland routes</h2><p>Screened flights require complete searched dates, a unique consistent address and both endpoints. Unresolved includes all other records. A zero with no screened flights means no usable evidence.</p>
<label>Airport <input id="q" placeholder="HNL" maxlength="3"></label> <label>Period <select id="era"><option value="">All</option><option>before</option><option>after</option></select></label> <output id="count"></output>
<section><table><thead><tr><th>From<th>To<th>Period<th>Records<th>Screened<th>Suffix<th>Same<th>Other<th>Unresolved</thead><tbody id="routes">"""
        + table
        + """</tbody></table></section>
<h2>Matcher challenges</h2><p>These are sensitivity tests. A match can be a real recurring flight. Missing days and unlabeled trials cannot establish an error rate.</p>
<section><table><thead><tr><th>Test<th>Trials<th>Associated<th>Ambiguous</thead><tbody>"""
        + controls
        + """</tbody></table></section>
<a href="reassessment.csv">952 reassessments</a><a href="../challenge/summary.json">Challenge details</a><a href="../original/discrepancies.json">Clock checks</a><a href="../sensitivity/summary.json">Sensitivity</a><a href="Accounting.lean">Lean proof</a>
</main><script>
const get=id=>document.getElementById(id);
function filter(){let n=0;for(const row of get('routes').rows){const c=row.cells;
row.hidden=!(c[0].textContent+' '+c[1].textContent).includes(get('q').value.trim().toUpperCase())||!c[2].textContent.includes(get('era').value);if(!row.hidden)n++}
get('count').textContent=n+' route periods'}
get('q').oninput=get('era').onchange=filter;filter()
</script></html>"""
    )
    (out / "index.html").write_text(page)
    paths = [base / "protocol.json", *(base / "ax").glob("*.csv")]
    for name in [
        "routes",
        "original",
        "challenge",
        "provider",
        "rescans",
        "sensitivity",
        "recurring",
        "review",
    ]:
        require((base / name).is_dir(), name)
        paths.extend(p for p in (base / name).rglob("*") if p.is_file() and p != out / "manifest.json")
    pins = {str(p.relative_to(base)): filehash(p) for p in sorted(paths)}
    code = {
        str(p.relative_to(ROOT)): filehash(p)
        for p in [*(ROOT / "scripts").glob("mainland_*.py"), *(ROOT / "proofs/mainland").glob("*.lean")]
    }
    (out / "manifest.json").write_text(json.dumps(dict(files=pins, code=code), indent=2, sort_keys=True))


if __name__ == "__main__":
    os.umask(0o077)
    render(Path(sys.argv[1]).resolve())
