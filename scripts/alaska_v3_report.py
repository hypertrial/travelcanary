"""Offline reader for the exploratory follow-up."""

from html import escape


def render(out, s):
    before, after = s["periods"]["before"], s["periods"]["after"]
    accepted = before["accepted"] + after["accepted"]
    agree = before["agrees"] + after["agrees"]
    dual = before["dual"] + after["dual"]
    observed = before["dual_accepted"] + after["dual_accepted"]
    low, high = s["certificate"]["possible_dual_errors"]
    resolved = sum(s["flight_status"].get(k, 0) for k in ("confirmed", "wrong"))
    notes = [
        (
            "What the screen found",
            f"Before April 22, {before['flags']:,} of {before['nonblank']:,} nonblank mainland records failed the manufacturer check and had an Airbus or Boeing entry after changing AS to HA. From April 22, {after['flags']:,} of {after['nonblank']:,} did. The fixed April 22 registry gives {before['sensitivity']:,} and {after['sensitivity']:,}. The totals include cancellations and diversions. Date-specific extracts passed the size screen for {s['registry_coverage'].get('available', 0):,} rows.",
        ),
        (
            "How often tracking agrees",
            f"Changing the suffix only on flagged records agrees with {agree:,} of {accepted:,} accepted tracking associations. {before['flags_accepted'] + after['flags_accepted']} of those records were flagged. This rule was developed from inspected evidence. Tracking is selective and these results do not establish accuracy on unseen flights.",
        ),
        (
            "Where the rule can fail",
            f"Both suffixes map to the screened manufacturers in {dual} records. {observed} have accepted tracking associations. Among the 98 April cases, 17 passed the separate April screen and 81 remain outside it. Do not add these overlapping samples. Among {sum(s['dual_eligible'].values())} eligible dual candidates, the independent evidence permits {low} to {high} assignment errors. These are logical bounds, not an estimated rate.",
        ),
        (
            "Where the field appears",
            f"The April BTS marketing file agrees on {s['marketing'].get('same', 0):,} nonblank registrations across Alaska routes. {s['marketing'].get('blank', 0)} comparisons have a blank. The reporting file downloaded again with the same hash. Both products can inherit the same upstream data. The comparison rules out a change confined to our parser for matched records. Original submissions and transformation logs are needed to distinguish earlier stages.",
        ),
        (
            "Interisland comparison",
            "Among records outside cancellations and diversions, "
            + ", ".join(
                f"{r[3] if r[0] else r[2]:,} of {r[1]:,} showed "
                + ("AS before April 22" if r[0] else "HA from April 22")
                for r in s["islands"]
            )
            + ". The early HA exception on April 3 was canceled. Matching place and date does not establish a cause.",
        ),
        (
            "Evidence still needed",
            f"{resolved} of {sum(s['flight_status'].values()):,} search records have qualifying decisions. The queue covers the original legs plus additional April candidates. Airline status checks returned other dates or failed. Airport records require follow-up and the FAA individual flight tool restricts access. The queue records scope, not completed searches for every flight. The requests are unsent. Independent evidence allows {len(s['independent_dates'])} candidate dates including a possible switch after April when day 31 is present.",
        ),
        (
            "Proof boundary",
            "Lean checks conditional arithmetic, pair rules, the inability to distinguish two processing stages from their identical outputs, and the ambiguity of a shared identifier. Z3 checks finite alternatives and adverse bounds. No proof authenticates a source or attributes responsibility. The prospective test has no results yet.",
        ),
    ]
    headings = ["Period", "Records", "Flagged", "Both plausible", "Tracked", "Agreement"]
    fields = ["total", "flags", "dual", "accepted", "agrees"]
    rows = [
        ["Before April 22" if p == "before" else "From April 22"] + [f"{r[k]:,}" for k in fields]
        for p, r in s["periods"].items()
    ]
    title = "Alaska aircraft registrations · January–October 2026"
    status = "Private interim study · Release withheld"
    (out / "results.md").write_text(
        f"# {title}\n\n{status}\n\n" + "\n\n".join(f"## {h}\n\n{t}" for h, t in notes) + "\n"
    )
    links = {
        "checks.csv": "Flight checks",
        "flight/rows.csv": "Evidence queue",
        "flight/records-request-draft.txt": "Unsent drafts",
        "receipts.json": "Source log",
        "marketing.csv": "BTS comparison",
        "mechanism/summary.json": "Route controls",
        "hidden/control-ledger-all-months.csv": "Matched controls",
        "Followup.lean": "Lean proofs",
        "assignment/proof.json": "Reliability gates",
        "manifest.json": "Manifest",
    }
    nav = " · ".join(f'<a href="{k}">{v}</a>' for k, v in links.items())
    table = (
        "<tr>"
        + "".join(f"<th>{h}</th>" for h in headings)
        + "</tr>"
        + "".join("<tr>" + "".join(f"<td>{v}</td>" for v in r) + "</tr>" for r in rows)
    )
    gates = "".join(
        f"<li>{escape(k)} · {v['unresolved']:,} unresolved of {v['population']:,} · adverse bound below 1%: {v['worst_case_strictly_below_one_percent']}</li>"
        for k, v in s["groups"].items()
    )
    body = "".join(
        f"<details {'open' if i < 3 else ''}><summary>{h}</summary><p>{escape(t)}</p></details>"
        for i, (h, t) in enumerate(notes)
    )
    (
        out / "index.html"
    ).write_text(f"""<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>{title}</title>
<style>body{{font:17px/1.55 system-ui;margin:3em auto;max-width:880px;padding:0 5%;color:#133747}}h1{{line-height:1.2}}summary,a,strong{{color:#05665f}}summary{{cursor:pointer;font-weight:bold}}details{{padding:1em 0;border-bottom:1px solid #ccd}}section{{overflow:auto}}table{{border-collapse:collapse;width:100%;text-align:right}}th,td{{padding:.6em;border-bottom:1px solid #bcc}}th:first-child,td:first-child{{text-align:left}}tr:nth-child(2){{background:#e4f7f3}}</style>
<strong>{status}</strong><h1>{title}</h1><section><table>{table}</table></section>{body}<h2>Independent evidence</h2><ul>{gates}</ul><h2>Inspect the evidence</h2><nav>{nav}</nav></html>""")
