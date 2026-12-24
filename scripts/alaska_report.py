"""Static local reader for a private Alaska edition."""

from html import escape


def render(out, s):
    days = s["days"]
    a, b = days[20:22]
    tracked = sum(d[k] for d in days for k in ("old", "new", "control", "exception"))
    total = sum(d["records"] for d in days)
    complete = len(s["utc_complete"])

    def period(rs):
        return [sum(d[k] for d in rs) for k in ("old", "new", "control", "exception")]

    pre, post = period(days[:21]), period(days[21:])

    def dates(values):
        return ", ".join(map(str, values)) or "none"

    models = s["registry_days"]

    def model_text(rs):
        total = sum(x["records"] for x in rs)
        other = sum(x["other"] for x in rs)
        missing = sum(x["missing"] for x in rs)
        restored = sum(x["restored"] for x in rs)
        blank = sum(x["blank"] for x in rs)
        text = f"{total:,} records over {len(rs)} dates, {other:,} other manufacturers, {missing:,} registrations absent or missing manufacturer data and {blank} blank tails."
        if other + missing:
            text += f" Changing only AS to HA yields an Airbus or Boeing entry for {restored:,} of those {other + missing:,} nonblank flags."
        return text

    controls = sum(x["controls"] for x in models)
    both = sum(x["both_listed"] for x in models)
    notes = [
        "A separate comparison uses all available April flight records and TrueHour’s dated FAA extracts, regardless of tracking coverage. The screen checks manufacturer names only. It is exploratory and does not validate any assignment.",
        "April 1–21. " + model_text([x for x in models if x["date"] < "2026-04-22"]),
        "April 22–30. " + model_text([x for x in models if x["date"] >= "2026-04-22"]),
        f"Among {controls} AS entries already listed as Airbus or Boeing, {both} also have a listed HA alternative. A matching number alone is insufficient. These files omit serial numbers and transponder addresses.",
        f"Of {total:,} Alaska-coded Hawaii–mainland records, {tracked} met the complete archive and two-endpoint screen. {complete} of 30 April UTC archives have complete scans. April 30 local flights may require May 1. Missing coverage remains unknown.",
        f"The reported registration ended in HA on {a['reported_ha']} of {a['records']} April 21 records and {b['reported_ha']} of {b['records']} April 22 records. Counts include cancellations and diversions.",
        f"Among tracked HA registrations before April 22, {pre[0]} had an AS suffix in place of HA and {pre[1]} matched HA. From April 22, {post[0]} had that mismatch and {post[1]} matched HA. Across both periods {pre[2] + post[2]} other registrations agreed and {pre[3] + post[3]} cases fell outside these rules.",
        f"{len(s['adjacent'])} tracked registration and address combinations appeared with an AS suffix in place of HA on April 21 and matching HA on April 22. {len(s['common_routes'])} directed routes exhibited both patterns across those dates. This weakens a simple fleet replacement explanation if the matches are correct. It cannot establish who changed the field.",
        f"Under a single switch for the screened HA subset, the candidate set for the first new day is {dates(s['conditional_days'])}. Using independently confirmed assignments alone, possible days are {dates(s['independent_days'])}. Day 31 represents a switch after April. A single switch is a modeling assumption. No change or staggered changes remain possible without independent evidence.",
        "The passenger system transition supplies context only. A reporting transformation and later source revisions could both produce this pattern. Distinguishing them requires original submissions and revision histories.",
        "This exploratory analysis selected April 22 and the manufacturer screen after inspecting the records. Shared broadcasts cannot serve as independent operational labels. Lean and Z3 check arithmetic given the supplied counts and dates. Neither establishes flight identity, completeness of receiver coverage or causation. No 95% reliability claim is released.",
    ]
    notes.append(
        f"The registry comparison checked {s['registry_checked']} of {s['registry_dates']} inventory dates. Extracts with fewer than 250,000 master entries are flagged as incomplete. This exploratory screen excludes them from daily manufacturer counts. Other omissions remain possible."
    )
    for stamp, check in s["fixed"].items():
        rows = check["days"]
        notes.append(
            f"With the {stamp} extract, {check['distinct_flagged']} distinct reported registrations are flagged. Of {check['screened_flags']} flagged records in the strict tracking screen, {check['matched_alternatives']} match the proposed HA alternative. Both suffixes map to the screened manufacturers for {check['both_listed']} of {check['controls']} AS comparison records."
        )
        notes.append(
            f"Keeping the {stamp} registry fixed across April. Before April 22, "
            + model_text(rows[:21])
            + " From April 22, "
            + model_text(rows[21:])
            + " Candidate dates for a single switch from at least one flagged entry per day to none are "
            + dates(check["possible"])
            + ". This sensitivity check cannot date an individual assignment."
        )
    fixed = s["fixed"]["2026-04-21"]
    flagged = [sum(x["other"] + x["missing"] for x in rs) for rs in (fixed["days"][:21], fixed["days"][21:])]
    notes.insert(
        0,
        f"Using the April 21 registry throughout the month, {flagged[0]:,} nonblank records failed the manufacturer screen before April 22 and {flagged[1]:,} from April 22 onward. Tracking agreed with the HA alternative in {fixed['matched_alternatives']} of {fixed['screened_flags']} screened flagged flights. Independent confirmation remains a separate requirement.",
    )
    md = (
        "# Alaska registration study · April 2026\n\nPrivate exploratory edition. Release withheld.\n\n"
        + "\n\n".join(notes)
    )
    md += "\n\n## Reproduction and evidence\n\nSee manifest.json, screened.csv, pairs.csv, identity/identities.csv, april/utc-days.csv and the assignment and conditional proof folders.\n"
    (out / "results.md").write_text(md)
    body = (
        f"<p>{escape(notes[0])}</p><details><summary>Evidence, sensitivity checks and limitations</summary>"
        + "".join(f"<p>{escape(t)}</p>" for t in notes[1:])
        + "</details>"
    )
    model_rows = "".join(
        "<tr>"
        + "".join(
            f"<td>{escape(str(r[k]))}</td>"
            for k in ("date", "records", "other", "missing", "blank", "restored")
        )
        + "</tr>"
        for r in models
    )
    rows = "".join(
        "<tr>"
        + "".join(
            f"<td>{r[k]}</td>"
            for k in ["day", "records", "reported_ha", "old", "new", "control", "exception"]
        )
        + "</tr>"
        for r in days
    )
    groups = "".join(
        f"<li>{key} · {v['confirmed']} confirmed, {v['wrong']} wrong, {v['unresolved']} unresolved of {v['population']}</li>"
        for key, v in s["groups"].items()
    )
    (
        out / "index.html"
    ).write_text(f"""<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>Alaska registration study</title><style>body{{margin:3em auto;padding:0 5%;max-width:870px;color:#14354a;font:17px/1.55 system-ui}}small,summary{{color:#006655;font-weight:700}}section{{overflow:auto}}table{{width:100%;text-align:right;border-collapse:collapse}}td,th{{padding:.55em;border-bottom:1px solid #cde}}tr:nth-child(21),tr:nth-child(22){{background:#d7f6eb}}button{{padding:10px;margin:5px}}a{{color:#065785}}</style>
<small>PRIVATE RESEARCH · APRIL 2026 · RELEASE WITHHELD</small><h1>Alaska registration study</h1>
{body}<details open><summary>Flight and pair decisions</summary><ul>{groups}</ul></details>
<h2>Local service dates</h2><button data-period="all">All days</button><button data-period="edge">April 21–22</button><button data-period="gap">No screened matches</button>
<section id="flights"><table><thead><tr><th>Day</th><th>Records</th><th>Reported HA</th><th>AS for HA</th><th>HA match</th><th>Other match</th><th>Exception</th></tr></thead><tbody>{rows}</tbody></table></section>
<details><summary>Daily registry checks · {len(models)} usable dates</summary><section><table><thead><tr><th>Date</th><th>Records</th><th>Other maker</th><th>Missing</th><th>Blank</th><th>HA alternative</th></tr></thead><tbody>{model_rows}</tbody></table></section></details>
<p><a href="models.csv">Registry comparison</a> · <a href="screened.csv">Screened flights</a> · <a href="april/utc-days.csv">UTC coverage</a> · <a href="pairs.csv">Pair decisions</a> · <a href="assignment/proof.json">Proof results</a></p>
<script>for(const b of document.querySelectorAll('button')) b.onclick=()=>{{for(const r of document.querySelectorAll('#flights tbody tr')){{let v=[...r.cells].map(c=>Number(c.textContent));r.hidden=b.dataset.period==='edge'?![21,22].includes(v[0]):b.dataset.period==='gap'&&v.slice(3).some(Boolean)}}}}</script></html>""")
