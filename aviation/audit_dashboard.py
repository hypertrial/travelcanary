"""Private offline research reader. All source-derived strings are inert text."""

from fractions import Fraction

from .archive import canonical

TEMPLATE = """<!doctype html>
<html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; base-uri 'none'">
<title>TravelCanary | Flight audit</title>
<style>
*{box-sizing:border-box}body{max-width:1100px;margin:auto;padding:2rem 1rem;background:#07121b;color:#f4f8f9;
font:16px/1.5 system-ui;font-variant-numeric:tabular-nums}nav,section{display:flex;flex-wrap:wrap;gap:1rem}
a{color:#7ed9ed}strong,h1,.UNSAT{color:#ffda60}summary{cursor:pointer}p,label{color:#a4bac8}
select,button{font:inherit;background:#102332;color:white;border:1px solid #53687a;padding:.45rem;max-width:100%}
label{max-width:100%}select{display:block}button:disabled{opacity:.55}:focus-visible{outline:3px solid #ffda60}
table{width:100%;border-collapse:collapse;text-align:left}th,td{padding:.65rem;border-bottom:1px solid #233642;overflow-wrap:anywhere}
pre{white-space:pre-wrap;overflow-wrap:anywhere}#grid{overflow:auto}td{max-width:22rem}
</style>
<nav><strong>TravelCanary</strong><a href="index.html">All months</a>Private research candidate</nav>
<h1 id="heading"></h1><p id="caption"></p>
<p>Compatible means the figures fit the stated model. A difference may reflect source revisions.
Airport results are provisional. A return code alone cannot establish what happened or whether an exemption applied.</p>
<section id="filters"></section><p id="count" aria-live="polite"></p>
<div id="grid"><table><thead><tr><th>Table or rule<th>Carrier<th>Published or observed<th>Computed<th>Result
<tbody id="results"></tbody></table></div>
<section><button id="back">Previous</button><button id="next">Next</button></section>
<script type="application/json" id="data">DATA_HERE</script>
<script>
const el=id=>document.getElementById(id), data=JSON.parse(el("data").textContent);
el("heading").textContent=data.month+" · Flight audit";
el("caption").textContent=data.caption;
const titles={SAT:"Compatible",UNSAT:"Difference",UNKNOWN:"Unresolved",UNAVAILABLE:"Unavailable"};
const filters={};let offset=0;
function add(parent,tag,value){const node=document.createElement(tag);node.textContent=value??"—";parent.append(node);return node}
function draw(){
 const selected=data.rows.filter(row=>Object.entries(filters).every(([k,s])=>!s.value||s.value===row[k]));
 el("count").textContent=selected.length+" results · "+(selected.length?offset+1:0)+"–"+Math.min(offset+50,selected.length);
 el("results").replaceChildren();
 for(const r of selected.slice(offset,offset+50)){
  const tr=add(el("results"),"tr",""),td=add(tr,"td",""),details=add(td,"details","");
  add(details,"summary",[r.table,r.metric,r.detail.airport,r.detail.time].filter(Boolean).join(" · "));
  add(details,"pre",JSON.stringify(r.detail,null,2));
  add(tr,"td",r.carrier);add(tr,"td",r.published);add(tr,"td",r.computed);
  add(tr,"td",titles[r.status]||r.status).className=r.status;
 }
 el("back").disabled=!offset;el("next").disabled=offset+50>=selected.length;
}
for(const key of ["table","carrier","metric","status"]){
 const select=add(add(el("filters"),"label",key[0].toUpperCase()+key.slice(1)),"select","");
 filters[key]=select;select.add(new Option("All",""));
 for(const v of [...new Set(data.rows.map(r=>r[key]))].sort())select.add(new Option(titles[v]||v,v));
 select.onchange=()=>{offset=0;draw()};
}
el("back").onclick=()=>{offset-=50;draw()};el("next").onclick=()=>{offset+=50;draw()};draw();
</script></html>"""


def render(result):
    rows = []
    for cell in result["cells"]:
        value = cell.get("computed")
        if isinstance(value, str) and "/" in value:
            cell = dict(
                cell, computed=f"≈ {float(Fraction(value)):,.5f}", detail=dict(cell["detail"], exact=value)
            )
        rows.append(cell)
    for name, group in result["groups"].items():
        for key, checks in (("Flight", group["checks"]), ("Additional", result["extra"][name]["checks"])):
            for rule, counts in checks.items():
                rows.append(
                    dict(
                        table=key,
                        carrier=name,
                        metric=rule,
                        published=None,
                        computed=counts["pass"],
                        status="UNSAT"
                        if counts["fail"]
                        else "UNKNOWN"
                        if counts["unknown"]
                        else "SAT"
                        if counts["pass"]
                        else "UNAVAILABLE",
                        detail={"counts": counts, "unit": "passing records"},
                    )
                )
    for event in result["exceptions"]:
        for issue in event["issues"]:
            rows.append(
                dict(
                    table="Exception",
                    carrier=event["name"],
                    metric=issue,
                    published=f"CSV {event['csvRow']}",
                    computed=None,
                    status="UNKNOWN"
                    if "unknown" in issue or issue in ("conditional_return_conflict", "unclassified")
                    else "UNSAT",
                    detail=event,
                )
            )
    for name, group in result["extra"].items():
        for event in group["exceptions"]:
            rules = {k: v for k, v in event["rules"].items() if k != "code9_status"}
            if not rules:
                continue
            rows.append(
                dict(
                    table="Exception",
                    carrier=name,
                    metric=", ".join(rules),
                    published=f"CSV {event['csvRow']}",
                    computed=None,
                    status="UNKNOWN" if "fail" not in rules.values() else "UNSAT",
                    detail=event,
                )
            )
    count = sum(g["scheduled"] for g in result["groups"].values())
    payload = canonical(
        dict(
            month=result["month"],
            caption=f"{count:,} archived records. Select a metric to inspect the evidence.",
            rows=rows,
        )
    )
    return TEMPLATE.replace("DATA_HERE", payload.decode().replace("<", "\\u003c"))


def index(overview):
    differences = sum(m["outcomes"].get("UNSAT", 0) for m in overview.values())
    fits = sum(m["displayedCountFits"] for m in overview.values())
    records = sum(m["records"] for m in overview.values())
    links = "".join(
        f'<li><a href="{m}.html">{m}</a> · {r["records"]:,} records · {r["cells"]:,} DOT comparisons · <a href="{m}.json">Evidence</a></li>'
        for m, r in sorted(overview.items())
    )
    return (
        TEMPLATE.split("<nav>")[0]
        + f'<strong>TravelCanary · Private research candidate</strong><h1>Flight audit</h1><p>{records:,} flight records · {differences:,} differing cells under the primary models. Of those, {fits:,} percentages fit when using displayed whole counts. These are comparisons, not findings of fault.</p><p>Select a reporting month. All dates use the flight month.</p><ul>{links}</ul><a href="summary.json">Coverage and limitations</a> · <a href="coverage.csv">Aggregate CSV</a></html>'
    )
