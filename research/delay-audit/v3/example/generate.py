"""Writes example.json and the case CSVs from the author's own reading of documents/manual.md.

Each case carries a verdict typed by the author; HAND holds equation values worked by hand. Both are asserted.
"""

import csv
import hashlib
import io
import json
import re
from fractions import Fraction as Q
from pathlib import Path

OUT = Path(__file__).resolve().parent

# ---------------------------------------------------------------- tables
PP = "percentage points of scheduled flights"
CAUSES = ["carrier_delay", "weather", "nas", "security", "late_aircraft"]
PCTS = [c + "_pct" for c in CAUSES]
FIVE_K = ["carrierdelay", "weatherdelay", "nasdelay", "securitydelay", "lateaircraftdelay"]
BASE4 = ["scheduled", "on_time", "cancelled", "diverted"]
DOT = BASE4 + CAUSES + PCTS
CODES = "9E AA AS B6 DL F9 G4 HA MQ NK OH OO UA WN YX".split()
MONTHS = [f"{y}-{m:02d}" for y in range(2023, 2027) for m in range(1, 13)
          if "2023-11" <= f"{y}-{m:02d}" <= "2026-10"]
WINDOW = [m for m in MONTHS if "2026-03" <= m <= "2026-10"]
COUNTS = ["rows", "ambiguous_outcome", "cancelled", "diverted"]
LATE = ["late_arrivals", "late_code_9"]
LCAUSE = ["late_missing_any_cause", "late_cause_conserving"]
ZERO = ["late_five_zero", "late_five_zero_code_9", "five_zero_arrival_delay_minutes"]
LSUB = ["wn_window_late", "other_window_late", "f9_missing", "oo_code9"]
ZSUB = ["wn_window_zero", "other_window_zero", "sep_oct_2025_zero", "wn_zero", "oo_zero_code9"]
CASEF = ("late cause_sum gap zeros gap_less_z ambiguous scheduled on_time cancelled diverted bts_rows bts_late "
         "rows_diff late_diff late_pct pct_sum pct_upper pct_centre shortfall carrier_delay weather nas security "
         "late_aircraft carrier_delay_pct weather_pct nas_pct security_pct late_aircraft_pct range_low range_high "
         "substitute new_gap").split()


def num(i, unit, whole=True, lo=None):
    f = {"id": i, "kind": "number", "unit": unit, "whole": whole, "missing": [""]}
    if lo is not None:
        f["min"] = lo
    return f


def txt(i):
    return {"id": i, "kind": "text", "missing": [""]}


def dot_fields():
    return ([num(f, "flights", True, "0") for f in BASE4] + [num(f, "flights", False, "0") for f in CAUSES]
            + [num(f, PP, False, "0") for f in PCTS])


def flights(names, extra=()):
    return [txt("unit")] + [num(f, "minutes", False) if f == "five_zero_arrival_delay_minutes" else num(f, "flights")
                            for f in names]


TABLES = {}


def table(i, fields, role="reported", key=(), row_unit=None, tested_by=None):
    t = {"id": i, "role": role, "key": list(key), "undated_because": "no row carries a date; the month is part of "
         "the unit reference", "fields": fields}
    if row_unit:
        t["row_unit"] = row_unit
    if tested_by:
        t["tested_by"] = tested_by
    TABLES[i] = t


table("dot", dot_fields())
table("dotrows", [txt("unit"), txt("carrier"), txt("month")] + dot_fields(), "record", ["unit"], "carrier_months")
table("flight", [txt("row"), num("cancelled", "indicator", False), num("diverted", "indicator", False),
                 num("arr_delay", "minutes", False), num("arr_del15", "indicator", False)]
      + [num(f, "minutes", False) for f in FIVE_K]
      + [num("div_airport_landings", "landings"), num("unattributed_minutes", "minutes", False),
         num("ambiguous", "indicator")], "record", ["row"], "flights")
for fam, names, claim in [("counts", COUNTS, "counts"), ("late", LATE, "late"),
                          ("late_causes", LCAUSE, "late-causes"), ("zero", ZERO, "zero")]:
    table("day_" + fam, flights(names))
    table("days_" + fam, flights(names), "record", ["unit"], "carrier_days", "day-" + claim)
for fam, names, claim in [("counts", COUNTS, "counts"), ("late", LATE + LCAUSE + LSUB, "late"),
                          ("zero", ZERO + ZSUB, "zero")]:
    table("cm_" + fam, flights(names))
    table("cms_" + fam, flights(names), "record", ["unit"], "carrier_months", "cm-" + claim)
table("implied", [num(f, "flights") for f in ["late", "cause_sum", "gap"]])
NOTWHOLE = {"pct_centre", "shortfall", "range_low", "range_high", "late_pct", "pct_sum", "pct_upper", *PCTS}
table("case", [num(f, PP if f in {"late_pct", "pct_sum", "pct_upper", *PCTS} else "flights", f not in NOTWHOLE)
               for f in CASEF])
table("study_counts", [num(f, "flights") for f in COUNTS[:2]])
table("study_late", [num(f, "flights") for f in LATE + LCAUSE])
table("study_zero", [num("late_five_zero", "flights"), num("late_five_zero_code_9", "flights"),
                     num("five_zero_arrival_delay_minutes", "minutes", False)])
table("dot_total", [num("rows", "carrier_months")] + [num(f, "flights") for f in BASE4 + ["late", "cause_sum", "gap"]])
table("period", [num("carrier_months", "carrier_months")] + [num(f, "flights") for f in ["rows", "dot_late",
                                                                                           "late_arrivals"]])
table("share", [num("excluded_rows", "carrier_months"), num("excluded_pct", "percentage points", False)])
table("wn_gaps", [num("gap_sum", "flights")])
table("subsets", [num(f, "flights") for f in LSUB + ZSUB])
table("study_implied", [txt("unit"), num("gap", "flights")], "record", ["unit"], "carrier_months")


# ---------------------------------------------------------------- rule language
def F(ref, times=None):
    return {"field": ref, **({"times": times} if times else {})}


def S(ref, where=None, times=None):
    return {"sum": ref, **({"where": where} if where else {}), **({"times": times} if times else {})}


def N(tab, where=None):
    return {"count": tab, **({"where": where} if where else {})}


def K(v, unit, times=None):
    return {"constant": v, "unit": unit, **({"times": times} if times else {})}


PCT100 = K("1/100", "1/" + PP)


def E(left, right, op="="):
    return {"left": left if isinstance(left, list) else [left], "is": op,
            "right": right if isinstance(right, list) else [right]}


def present(ref):
    return {"field": ref, "present": True}


def between(ref, lo=None, hi=None):
    r = {"field": ref}
    if lo is not None:
        r["at_least"] = lo
    if hi is not None:
        r["at_most"] = hi
    return [present(ref), r] if not ref.startswith("study_implied") else [r]


def codes(ref, keep, universe):
    return {"field": ref, "keep": list(keep), "drop": [c for c in universe if c not in keep]}


def eq(ref, v):
    return between(ref, v, v)


C0, C1 = eq("flight.cancelled", "0"), eq("flight.cancelled", "1")
D0, D1 = eq("flight.diverted", "0"), eq("flight.diverted", "1")
LATEW = C0 + D0 + between("flight.arr_delay", "15") + eq("flight.arr_del15", "1")
NINE = eq("flight.div_airport_landings", "9")
PRESENT5 = [present("flight." + k) for k in FIVE_K]
COMPLETE = [w for k in FIVE_K for w in between("flight." + k, "0")]
FIVEZERO = [w for k in FIVE_K for w in eq("flight." + k, "0")]

CLAIMS = {}


def claim(cid, section, readings, expect=None, radii=None, printed=None):
    """readings: {reading id: [equations]}; radii: {table.field: constant}; every other number used is exact."""
    out = []
    for rid, equations in readings.items():
        used = []

        def walk(x):
            if isinstance(x, dict):
                if "sum" in x:
                    used.append(x["sum"])
                if "field" in x and ("present" not in x and "keep" not in x):
                    used.append(x["field"])
                for v in x.values():
                    walk(v)
            elif isinstance(x, list):
                for v in x:
                    walk(v)

        walk(equations)
        uses = {}
        for ref in used:
            if printed and ref in printed:
                uses[ref] = {"radius": {"printed": printed[ref]}}
            elif radii and ref in radii:
                uses[ref] = {"radius": {"constant": radii[ref]}}
            else:
                uses[ref] = {"radius": {"constant": "0"}, "exact_because": "the manual states this number as exact"}
        out.append({"id": rid, "uses": uses, "unknowns": {}, "equations": equations})
    CLAIMS[cid] = {"id": cid, "check": "linear", "undated_because": "no row carries a date",
                   "expect": expect or {}, "readings": out, "_section": section}


def d(f):
    return F("dot." + f)


BASE3 = [d("on_time"), d("cancelled"), d("diverted")]
COUNT5 = [d(c) for c in CAUSES]


def rad(r):
    return {"dot." + c: r for c in CAUSES}


def pct_terms(tab="dot"):
    return [F(f"{tab}.{p}", [F("dot.scheduled"), PCT100]) for p in PCTS]


def rad_pct(r):
    return {"dot." + p: r for p in PCTS}


claim("counts", "sections 2 and 3", {"allocation": [E(d("scheduled"), BASE3 + COUNT5)]}, radii=rad("1/2"))
claim("wide", "sections 2 and 4", {"allocation": [E(d("scheduled"), BASE3 + COUNT5)]}, radii=rad("1"))
claim("percentages", "sections 2, 5 and 19", {"allocation": [E(d("scheduled"), BASE3 + pct_terms())]},
      radii=rad_pct("0.005"))

e_sched = E(d("scheduled"), BASE3 + [F("implied.late")])
e_cause = E(F("implied.cause_sum"), COUNT5)
e_late = E(F("implied.late"), [F("implied.cause_sum"), F("implied.gap")])


def gap_is(v, op="="):
    return E(F("implied.gap"), K(v, "flights"), op)


claim("gap-zero", "section 16",
      {"as-claimed": [e_sched, e_cause, E(F("implied.late"), F("implied.cause_sum")), gap_is("0")]})
claim("gap-1", "section 16", {"plus": [e_sched, e_cause, e_late, gap_is("1")],
                              "minus": [e_sched, e_cause, e_late, gap_is("-1")]})
claim("gap-2", "section 16", {"plus": [e_sched, e_cause, e_late, gap_is("2")],
                              "minus": [e_sched, e_cause, e_late, gap_is("-2")]})
claim("gap-10-37", "section 16",
      {"as-claimed": [e_sched, e_cause, e_late, gap_is("10", ">="), gap_is("37", "<=")]})

UNSTATED_FLIGHT = {"flight": {"unstated": "the claimed row count is itself tested (section 13)"}}
claim("day-counts", "sections 11 to 13", {"as-claimed": [
    E(F("day_counts.rows"), N("flight")),
    E(F("day_counts.ambiguous_outcome"), N("flight", eq("flight.ambiguous", "1"))),
    E(F("day_counts.cancelled"), N("flight", C1 + D0)),
    E(F("day_counts.diverted"), N("flight", C0 + D1))]}, UNSTATED_FLIGHT)
claim("day-late", "sections 11 to 13", {"as-claimed": [
    E(F("day_late.late_arrivals"), N("flight", LATEW)),
    E(F("day_late.late_code_9"), N("flight", LATEW + NINE))]}, UNSTATED_FLIGHT)
claim("day-late-causes", "sections 11 to 13", {"as-claimed": [
    E([F("day_late_causes.late_missing_any_cause"), N("flight", LATEW + PRESENT5)], N("flight", LATEW)),
    E(F("day_late_causes.late_cause_conserving"),
      N("flight", LATEW + COMPLETE + eq("flight.unattributed_minutes", "0")))]}, UNSTATED_FLIGHT)
claim("day-zero", "sections 11 to 13", {"as-claimed": [
    E(F("day_zero.late_five_zero"), N("flight", LATEW + FIVEZERO)),
    E(F("day_zero.late_five_zero_code_9"), N("flight", LATEW + FIVEZERO + NINE)),
    E(F("day_zero.five_zero_arrival_delay_minutes"), S("flight.unattributed_minutes"))]}, UNSTATED_FLIGHT)


def unstated(*tabs):
    return {t: {"unstated": "a day with no flight has no row (section 14)"} for t in tabs}


claim("cm-counts", "section 14", {"as-claimed": [E(F("cm_counts." + f), S("days_counts." + f)) for f in COUNTS]},
      unstated("days_counts"))


def subset(carriers, months):
    where = [codes("dotrows.carrier", carriers, CODES), codes("dotrows.month", months, MONTHS)]
    return [N("dotrows", where), K("1", "1/carrier_months")]


NOT_WN = [c for c in CODES if c != "WN"]
claim("cm-late", "sections 14 and 27", {"as-claimed":
      [E(F("cm_late." + f), S("days_late." + f)) for f in LATE]
      + [E(F("cm_late." + f), S("days_late_causes." + f)) for f in LCAUSE]
      + [E(F("cm_late.wn_window_late"), S("days_late.late_arrivals", times=subset(["WN"], WINDOW))),
         E(F("cm_late.other_window_late"), S("days_late.late_arrivals", times=subset(NOT_WN, WINDOW))),
         E(F("cm_late.f9_missing"), S("days_late_causes.late_missing_any_cause", times=subset(["F9"], MONTHS))),
         E(F("cm_late.oo_code9"), S("days_late.late_code_9", times=subset(["OO"], MONTHS)))]},
      {**unstated("days_late", "days_late_causes"), "dotrows": {"count": 1}})
claim("cm-zero", "sections 14 and 27", {"as-claimed":
      [E(F("cm_zero." + f), S("days_zero." + f)) for f in ZERO]
      + [E(F("cm_zero." + f), S("days_zero." + src, times=subset(cs, ms))) for f, src, cs, ms in [
          ("wn_window_zero", "late_five_zero", ["WN"], WINDOW),
          ("other_window_zero", "late_five_zero", NOT_WN, WINDOW),
          ("sep_oct_2025_zero", "late_five_zero", CODES, ["2025-09", "2025-10"]),
          ("wn_zero", "late_five_zero", ["WN"], MONTHS),
          ("oo_zero_code9", "late_five_zero_code_9", ["OO"], MONTHS)]]},
      {**unstated("days_zero"), "dotrows": {"count": 1}})


def c503(*tabs):
    return {t: {"count": 503} for t in tabs}


for name, fields in [("counts", COUNTS[:2]), ("late", LATE + LCAUSE), ("zero", ZERO)]:
    claim("study-" + name, "section 22",
          {"as-claimed": [E(F(f"study_{name}.{f}"), S(f"cms_{name}.{f}")) for f in fields]}, c503("cms_" + name))


def sm(f, where=None):
    return S("dotrows." + f, where)


def t(f):
    return F("dot_total." + f)


claim("dot-study", "section 22", {"as-claimed":
      [E(t("rows"), N("dotrows"))] + [E(t(f), sm(f)) for f in BASE4]
      + [E(sm("scheduled"), [sm("on_time"), sm("cancelled"), sm("diverted"), t("late")]),
         E(t("cause_sum"), [sm(c) for c in CAUSES]),
         E(t("late"), [t("cause_sum"), t("gap")])]},
      {"dotrows": {"unstated": "the number of dotrows rows is not stated (section 22)"}})
claim("period", "section 21", {"as-claimed": [
    E(F("period.carrier_months"), N("dotrows")),
    E(sm("scheduled"), [sm("on_time"), sm("cancelled"), sm("diverted"), F("period.dot_late")]),
    E(F("period.rows"), S("cms_counts.rows")),
    E(F("period.late_arrivals"), S("cms_late.late_arrivals"))]},
    {"cms_counts": {"count_field": "period.carrier_months"}, "cms_late": {"count_field": "period.carrier_months"},
     "dotrows": {"unstated": "the number of dotrows rows is not stated (section 21)"}})
claim("excluded-share", "sections 23 and 26", {"as-claimed": [
    E(F("share.excluded_pct", [N("dotrows"), K("1/100", "1/percentage points")]), F("share.excluded_rows")),
    E(F("share.excluded_rows"), [N("study_implied", between("study_implied.gap", "10")),
                                 N("study_implied", between("study_implied.gap", None, "-10"))])]},
    c503("dotrows", "study_implied"), printed={"share.excluded_pct": 2})
WNW = [codes("dotrows.carrier", ["WN"], CODES), codes("dotrows.month", WINDOW, MONTHS)]
claim("southwest-gap-sum", "sections 23 and 27", {"as-claimed": [
    E(sm("scheduled", WNW), [sm(f, WNW) for f in ["on_time", "cancelled", "diverted"] + CAUSES]
      + [F("wn_gaps.gap_sum")])]}, c503("dotrows"))
claim("subsets", "section 23", {"as-claimed": [E(F("subsets." + f), S("cms_late." + f)) for f in LSUB]
      + [E(F("subsets." + f), S("cms_zero." + f)) for f in ZSUB]}, c503("cms_late", "cms_zero"))
for cid, col, f in [("rows-match", "rows", "scheduled"), ("cancelled-match", "cancelled", "cancelled"),
                    ("diverted-match", "diverted", "diverted")]:
    claim(cid, "section 15", {"as-claimed": [E(F("cm_counts." + col), d(f))]})
claim("counts-net-zeros", "section 17",
      {"as-claimed": [E(d("scheduled"), BASE3 + COUNT5 + [F("cm_zero.late_five_zero")])]}, radii=rad("1/2"))


def cs(f):
    return F("case." + f)


claim("table3", "section 18", {"as-claimed": [
    E(cs("late"), F("implied.late")), E(cs("cause_sum"), F("implied.cause_sum")), E(cs("gap"), F("implied.gap")),
    E(cs("zeros"), F("cm_zero.late_five_zero")), E(cs("gap"), [cs("zeros"), cs("gap_less_z")])]})
claim("case-yx", "section 24", {"as-claimed": [E(cs("ambiguous"), F("cm_counts.ambiguous_outcome"))]})
SAME4 = [E(cs(f), d(f)) for f in BASE4]
claim("case-jetblue", "section 18", {"as-claimed": SAME4 + [
    E(d("scheduled"), BASE3 + [cs("late")]), E(cs("late"), F("cm_late.late_arrivals"))]})
claim("case-delta", "section 24", {"as-claimed": [
    E(cs("scheduled"), d("scheduled")), E(d("scheduled"), BASE3 + [cs("late")]),
    E(cs("bts_rows"), F("cm_counts.rows")), E(cs("bts_late"), F("cm_late.late_arrivals")),
    E(cs("scheduled"), [cs("bts_rows"), cs("rows_diff")]), E(cs("late"), [cs("bts_late"), cs("late_diff")])]})
claim("case-southwest", "sections 5 and 24", {"as-claimed": SAME4 + [
    E(d("scheduled"), BASE3 + [cs("late")]),
    E(F("case.late_pct", [d("scheduled"), PCT100]), cs("late")),
    E(cs("pct_sum"), [d(p) for p in PCTS]),
    E(cs("pct_upper"), [cs("pct_sum"), K("0.025", PP)]),
    E(cs("pct_centre"), pct_terms()),
    E(cs("late"), [F("case.pct_upper", [d("scheduled"), PCT100]), cs("shortfall")])]},
    printed={"case.late_pct": 6})
claim("case-table4", "section 18", {"as-claimed": [E(cs(f), d(f)) for f in CAUSES + PCTS]
      + [E(cs("cause_sum"), COUNT5), E(cs("pct_sum"), [d(p) for p in PCTS])]})
HALF = F("dot.scheduled", [K("0.005", PP), PCT100])
CPCT = F("dot.carrier_delay_pct", [d("scheduled"), PCT100])
claim("case-range", "sections 5 and 18", {"as-claimed": [
    E([cs("range_low"), HALF], CPCT), E(cs("range_high"), [CPCT, HALF]),
    E(cs("range_low"), [d("carrier_delay"), K("1/2", "flights")], ">=")]})
claim("case-substitute", "section 18", {"as-claimed": [
    E(d("scheduled"), BASE3 + [d(c) for c in CAUSES[1:]] + [cs("substitute"), cs("new_gap")])]})
claim("tolerance-percentage", "sections 5 and 24", {"as-claimed": [E(d("scheduled"), BASE3 + pct_terms())]},
      radii=rad_pct("0.01"))
claim("tolerance-two-flights", "section 18", {"as-claimed": [E(d("scheduled"), BASE3 + COUNT5)]}, radii=rad("2"))
claim("boundary-two-flights", "section 18",
      {"as-claimed": [E(d("scheduled"), BASE3 + COUNT5 + [K("10", "flights")])]})
claim("dotrows-dot", "section 25", {"as-claimed": [E(d(f), sm(f)) for f in DOT]}, {"dotrows": {"count": 1}})


# ---------------------------------------------------------------- evaluator (my own, for the values in each case)
class Unknown(Exception):
    pass


FIELDS = {t: {f["id"]: f for f in v["fields"]} for t, v in TABLES.items()}


def refs(x, out):
    if isinstance(x, dict):
        for k in ("field", "sum"):
            if k in x:
                out.add(x[k].split(".")[0])
        if "count" in x:
            out.add(x["count"])
        for v in x.values():
            refs(v, out)
    elif isinstance(x, list):
        for v in x:
            refs(v, out)
    return out


def number(ref, text, uses):
    """(value, low, high) of one cell."""
    tab, f = ref.split(".")
    spec = FIELDS[tab][f]
    if text == "":
        raise Unknown("missing_value")
    v = Q(text)
    radius = uses[ref]["radius"]
    if "printed" in radius:
        n = radius["printed"]
        if len(text.partition(".")[2]) != n:
            raise Unknown("decimals_unclear")
        r = Q(1, 2 * 10 ** n)
    else:
        r = Q(radius["constant"])
    if spec["whole"] and v.denominator != 1:
        raise Unknown("not_whole")
    lo, hi = v - r, v + r
    if "min" in spec:
        if hi < Q(spec["min"]):
            raise Unknown("outside_range")
        lo = max(lo, Q(spec["min"]))
    return v, lo, hi


def selected(tab, rows, where, uses):
    """A row that one filter leaves out is not read by the others (section 27); else a blank or unlisted code is unknown."""
    for row in rows:
        answers = []
        for w in where or []:
            text = row[w["field"].split(".")[1]]
            if "present" in w:
                answers.append(text != "")
            elif "keep" in w:
                answers.append(Unknown("missing_value") if text == "" else text in w["keep"]
                               if text in w["keep"] or text in w["drop"] else Unknown("unlisted_code"))
            else:
                try:
                    v = number(w["field"], text, uses)[0]
                    answers.append(("at_least" not in w or v >= Q(w["at_least"])) and (
                        "at_most" not in w or v <= Q(w["at_most"])))
                except Unknown as why:
                    answers.append(why)
        if any(a is False for a in answers):
            continue
        for a in answers:
            if a is not True:
                raise a
        yield row


def term(x, rows, uses):
    if "constant" in x:
        res = (Q(x["constant"]),) * 3
    elif "count" in x:
        res = (Q(len(list(selected(x["count"], rows[x["count"]], x.get("where"), uses)))),) * 3
    elif "sum" in x:
        tab, f = x["sum"].split(".")
        cells = [number(x["sum"], r[f], uses) for r in selected(tab, rows[tab], x.get("where"), uses)]
        res = tuple(sum((c[i] for c in cells), Q(0)) for i in range(3))
    else:
        tab, f = x["field"].split(".")
        res = number(x["field"], rows[tab][0][f], uses)
    for factor in x.get("times", []):
        other = term(factor, rows, uses)
        corners = [a * b for a in res[1:] for b in other[1:]]
        res = (res[0] * other[0], min(corners), max(corners))
    return res


def show(q):
    d_ = q.denominator
    twos = fives = 0
    while d_ % 2 == 0:
        d_, twos = d_ // 2, twos + 1
    while d_ % 5 == 0:
        d_, fives = d_ // 5, fives + 1
    if d_ != 1:
        return f"{q.numerator}/{q.denominator}"
    n = max(twos, fives)
    if n == 0:
        return str(q.numerator)
    scaled = abs(q.numerator) * 10 ** n // q.denominator
    s = str(scaled).rjust(n + 1, "0")
    return ("-" if q < 0 else "") + s[:-n] + "." + s[-n:]


def unavailable(c, rows):
    for reading in c["readings"]:
        tabs = refs(reading["equations"], set())
        for tab in tabs:
            if not rows[tab]:
                return True
        summed = set()

        def walk(x):
            if isinstance(x, dict):
                if "sum" in x:
                    summed.add(x["sum"])
                for v in x.values():
                    walk(v)
            elif isinstance(x, list):
                for v in x:
                    walk(v)

        walk(reading["equations"])
        for ref in reading["uses"]:
            tab, f = ref.split(".")
            if TABLES[tab]["role"] == "reported":
                if any(r[f] == "" for r in rows[tab]):
                    return True
            elif ref in summed and all(r[f] == "" for r in rows[tab]):
                return True
    return False


def bad_rows(c, rows):
    for reading in c["readings"]:
        for tab in refs(reading["equations"], set()):
            if TABLES[tab]["role"] == "reported":
                if len(rows[tab]) != 1:
                    return True
                continue
            key = TABLES[tab]["key"][0]
            keys = [r[key] for r in rows[tab]]
            if "" in keys or len(set(keys)) != len(keys):
                return True
            want = c["expect"][tab]
            if "count" in want and len(keys) != want["count"]:
                return True
            if "count_field" in want:
                t_, f = want["count_field"].split(".")
                if rows[t_] and len(keys) != Q(rows[t_][0][f] or "-1"):
                    return True
    return False


# zero scheduled flights, section 5 and owner decision h: UNKNOWN when every equation can hold, UNSAT when not.
# The rule format has no word for it, so it is not in `rule`; both sides of every equation are still stated.
ZERO_SCHEDULED_UNKNOWN = {"percentages", "tolerance-percentage", "case-southwest"}


def zero_scheduled(c, rows):
    text = rows["dot"][0]["scheduled"] if c["id"] in ZERO_SCHEDULED_UNKNOWN and len(rows["dot"]) == 1 else ""
    return text != "" and Q(text) == 0


def decide(c, rows):
    results = {}
    gone = unavailable(c, rows)
    for reading in c["readings"]:
        try:
            if gone or bad_rows(c, rows):
                raise Unknown("rows")
            eqs, ok = [], True
            for equation in reading["equations"]:
                sides = []
                for side in (equation["left"], equation["right"]):
                    parts = [term(x, rows, reading["uses"]) for x in side]
                    sides.append(tuple(sum((p[i] for p in parts), Q(0)) for i in range(3)))
                (_, ll, lh), (_, rl, rh) = sides
                fits = {"=": ll <= rh and rl <= lh, "<=": ll <= rh, ">=": lh >= rl}[equation["is"]]
                ok = ok and fits
                eqs.append({k: dict(zip(("value", "low", "high"), map(show, s)))
                            for k, s in zip(("left", "right"), sides)})
            results[reading["id"]] = {"outcome": ("unknown" if zero_scheduled(c, rows) else "fits") if ok
                                      else "contradicts", "equations": eqs}
        except Unknown:
            results[reading["id"]] = {"outcome": "unknown", "equations": []}
    outcomes = {r["outcome"] for r in results.values()}
    verdict = ("UNAVAILABLE" if gone else "SAT" if "fits" in outcomes else
               "UNSAT" if outcomes == {"contradicts"} else "UNKNOWN")
    return results, verdict


# ---------------------------------------------------------------- cases
CASES, FILES, SEEN = [], {}, set()
SHORT = {"SAT": "SAT", "UNSAT": "UNSAT", "U": "UNKNOWN", "NA": "UNAVAILABLE"}


def claim_tables(cid):
    return sorted(refs([r["equations"] for r in CLAIMS[cid]["readings"]], set()))


def case(cid, name, unit, rows, verdict):
    rows = {t_: [dict(r) for r in rows[t_]] for t_ in claim_tables(cid)}
    for t_, rs in rows.items():
        for r in rs:
            assert list(r) == list(FIELDS[t_]), (cid, name, t_, list(r))
    i = f"{cid}-{name}".replace(".", "_").lower()
    assert re.fullmatch(r"[a-z][a-z0-9_-]{0,63}", i), i
    assert i not in SEEN, i
    SEEN.add(i)
    results, got = decide(CLAIMS[cid], rows)
    assert got == SHORT[verdict], (i, "author said", SHORT[verdict], "evaluator", got, results)
    buf = io.StringIO()
    w = csv.writer(buf, lineterminator="\n")
    w.writerow(["unit_ref", "table", "row", "field", "value"])
    for t_, rs in rows.items():
        for n, r in enumerate(rs, 1):
            for f, v in r.items():
                w.writerow([unit, t_, n, f, v])
    data = buf.getvalue().encode()
    FILES[i + ".csv"] = data
    CASES.append({"id": i, "claim": cid, "unit_ref": unit,
                  "files": [{"name": i + ".csv", "sha256": hashlib.sha256(data).hexdigest(), "origin": "invented"}],
                  "rows": rows, "readings": results, "verdict": got})


def row(tab, default="0", **kw):
    r = {f: ("x" if spec["kind"] == "text" else default) for f, spec in FIELDS[tab].items()}
    assert set(kw) <= set(r), (tab, kw)
    r.update({k: str(v) for k, v in kw.items()})
    return r


def edit(rows, tab, index=0, /, **kw):
    """A copy of rows with one row of one table changed; index None changes every row."""
    out = {t_: [dict(r) for r in rs] for t_, rs in rows.items()}
    for n, r in enumerate(out[tab]):
        if index is None or n == index:
            assert set(kw) <= set(r), (tab, kw)
            r.update({k: str(v) for k, v in kw.items()})
    return out


def with_(rows, **tabs):
    return {**rows, **tabs}


def dotrow(unit=None, sched=100, on=80, canc=3, div=1, counts=(6, 1, 5, 0, 4), pct=None):
    pct = pct or tuple(f"{c}.00" for c in counts)
    return row("dot", scheduled=sched, on_time=on, cancelled=canc, diverted=div,
               **dict(zip(CAUSES, map(str, counts))), **dict(zip(PCTS, pct)))


def dr(unit, base):
    _, _, month, code = unit.split("/")
    return {"unit": unit, "carrier": code, "month": month, **base}


UNIT = "audit/2024/2024-07/AA"
ZDOT = dotrow(sched=0, on=0, canc=0, div=0, counts=(0, 0, 0, 0, 0))


def standard(cid, base, unit, blank_verdict="NA"):
    """Blank, no row and repeated row of each reported table; blank of each number used."""
    uses = CLAIMS[cid]["readings"][0]["uses"]
    for ref in uses:
        tab, f = ref.split(".")
        if TABLES[tab]["role"] == "reported":
            case(cid, f"blank-{tab}-{f}", unit, edit(base, tab, **{f: ""}), "NA")
    for tab in claim_tables(cid):
        if TABLES[tab]["role"] == "reported":
            case(cid, f"no-row-{tab}", unit, with_(base, **{tab: []}), "NA")
            case(cid, f"repeated-row-{tab}", unit, with_(base, **{tab: base[tab] * 2}), "U")


def breaks(cid, base, unit, changes):
    for tab, f, v in changes:
        case(cid, f"fails-{tab}-{f}-{v}".replace("/", "_"), unit, edit(base, tab, **{f: v}), "UNSAT")


# allocation models, section 3 to 5 and 24
B = {"dot": [dotrow()]}
for cid, off, near_rows, neg in [
        ("counts", None, {"scheduled": 103}, {"weather": "-1"}),
        ("wide", None, {"scheduled": 106}, {"weather": "-2"}),
        ("percentages", None, {"carrier_delay_pct": "6.03"}, {"weather_pct": "-0.01"}),
        ("tolerance-percentage", None, {"carrier_delay_pct": "6.06"}, {"weather_pct": "-0.02"}),
        ("tolerance-two-flights", None, {"scheduled": 111}, {"weather": "-3"})]:
    u = {"tolerance-percentage": "audit/2026/2026-10/WN", "tolerance-two-flights": "audit/2025/2025-11/WN"}.get(cid, UNIT)
    case(cid, "fits", u, B, "SAT")
    case(cid, "near-miss", u, edit(B, "dot", **near_rows), "UNSAT")
    case(cid, "far-fails", u, edit(B, "dot", scheduled=200), "UNSAT")
    # zero scheduled flights in the percentage models: UNKNOWN when the rest fits, UNSAT when not (section 5)
    case(cid, "all-zero", u, {"dot": [ZDOT]}, "U" if "percentage" in cid else "SAT")
    if "percentage" in cid:
        case(cid, "zero-scheduled-rest-fails", u, edit({"dot": [ZDOT]}, "dot", on_time=5), "UNSAT")
        # each allowanced percentage within its allowance of the minimum, with flights scheduled; then the exact three
        case(cid, "pcts-at-minimum", u, {"dot": [dotrow(on=96, pct=("0.00",) * 5)]}, "SAT")
        case(cid, "base-at-minimum", u, {"dot": [dotrow(on=0, canc=0, div=0, pct=("20.00",) * 5)]}, "SAT")
    case(cid, "below-min", u, edit(B, "dot", **neg), "U")
    case(cid, "not-whole-scheduled", u, edit(B, "dot", scheduled="100.5"), "U")
    standard(cid, B, u)
case("wide", "minus-one-cut-at-zero", UNIT, edit(B, "dot", weather="-1"), "SAT")
case("counts", "fraction-in-count", UNIT, edit(B, "dot", carrier_delay="6.25"), "SAT")
case("percentages", "counts-ignored", UNIT, edit(B, "dot", carrier_delay=90), "SAT")
case("counts", "percentages-ignored", UNIT, edit(B, "dot", carrier_delay_pct="90.00"), "SAT")

u = "audit/2025/2025-11/WN"
BB = {"dot": [dotrow(sched=110)]}
case("boundary-two-flights", "fits", u, BB, "SAT")
breaks("boundary-two-flights", BB, u, [("dot", "scheduled", "109"), ("dot", "scheduled", "111")])
case("boundary-two-flights", "all-zero", u, {"dot": [ZDOT]}, "UNSAT")
standard("boundary-two-flights", BB, u)

# gaps
def gaprows(carrier, gap, on=80):
    causes = (carrier, 1, 5, 0, 4)
    late = 100 - on - 4
    return {"dot": [dotrow(on=on, counts=causes)],
            "implied": [row("implied", late=late, cause_sum=sum(causes), gap=gap)]}


ZG = {"dot": [ZDOT], "implied": [row("implied")]}
for cid, fits in [("gap-zero", [("fits", gaprows(6, 0))]),
                  ("gap-1", [("fits-plus", gaprows(5, 1)), ("fits-minus", gaprows(7, -1))]),
                  ("gap-2", [("fits-plus", gaprows(4, 2)), ("fits-minus", gaprows(8, -2))]),
                  ("gap-10-37", [("fits", gaprows(6, 36, on=44)), ("at-10", gaprows(6, 10, on=70)),
                                 ("at-37", gaprows(6, 37, on=43))])]:
    for name, rows_ in fits:
        case(cid, name, UNIT, rows_, "SAT")
        late = int(rows_["implied"][0]["late"])
        cause = int(rows_["implied"][0]["cause_sum"])
        # each equation broken on its own where the fields allow it
        case(cid, f"{name}-scheduled-off", UNIT, edit(rows_, "dot", scheduled=101), "UNSAT")
        case(cid, f"{name}-cause-sum-off", UNIT, edit(rows_, "dot", weather=2), "UNSAT")
        case(cid, f"{name}-late-identity-off", UNIT, edit(rows_, "implied", gap=int(rows_["implied"][0]["gap"]) + (
            1 if name != "at-37" else -1) * (100 if cid != "gap-10-37" else 1)), "UNSAT")
    case(cid, "all-zero", UNIT, ZG, "SAT" if cid == "gap-zero" else "UNSAT")
    standard(cid, fits[0][1], UNIT)
for g, on, causes in [(9, 71, 16), (38, 42, 16)]:
    case("gap-10-37", f"outside-{g}", UNIT, gaprows(6, g, on=on), "UNSAT")
case("gap-zero", "gap-one-fails", UNIT, gaprows(5, 1), "UNSAT")
case("gap-1", "gap-zero-fails", UNIT, gaprows(6, 0), "UNSAT")
case("gap-2", "gap-one-fails", UNIT, gaprows(5, 1), "UNSAT")


# carrier-day claims
def fl(n, c="0.00", d_="0.00", a="", f="", k=("", "", "", "", ""), div="0", un="0.00", amb="0"):
    return row("flight", row=n, cancelled=c, diverted=d_, arr_delay=a, arr_del15=f, **dict(zip(FIVE_K, k)),
               div_airport_landings=div, unattributed_minutes=un, ambiguous=amb)


Z5, K30, K10 = ("0.00",) * 5, ("30.00",) + ("0.00",) * 4, ("10.00",) + ("0.00",) * 4
FLIGHTS = [
    fl(1, a="20.00", f="1.00", k=Z5, div="9", un="20.00"),                                  # late, five zeros, code 9
    fl(2, a="30.00", f="1.00", k=K30),                                                      # late, conserving
    fl(3, a="15.00", f="1.00", k=("15.00", "0.00", "0.00", "", "0.00")),                    # late, a cause missing
    fl(4, a="14.00", f="0.00", div="9"),                                                    # not late
    fl(5, c="1.00"),                                                                        # cancelled
    fl(6, d_="1.00"),                                                                       # diverted
    fl(7, c="", d_="1.00", amb="1"),                                                        # blank Cancelled
    fl(8, a="25.00", f="1.00", k=("-1.00", "0.00", "0.00", "0.00", "0.00")),                # late, negative cause
    fl(9, a="20.00", f="", k=Z5, amb="1"),                                                  # no ArrDel15
    fl(10, c="2.00", a="20.00", f="1.00", k=Z5, amb="1"),                                   # Cancelled not 0 or 1
    fl(11, a="18.00", f="1.00", k=K10, un="8.00"),                                          # late, 8 minutes left over
    fl(12, c="1.00", d_="1.00", amb="1"),                                                   # both 1
]
DU = "audit/2024/2024-07/WN/2024-07-22"
DAY = {"day_counts": [row("day_counts", unit=DU, rows=12, ambiguous_outcome=4, cancelled=1, diverted=1)],
       "day_late": [row("day_late", unit=DU, late_arrivals=5, late_code_9=1)],
       "day_late_causes": [row("day_late_causes", unit=DU, late_missing_any_cause=1, late_cause_conserving=1)],
       "day_zero": [row("day_zero", unit=DU, late_five_zero=1, late_five_zero_code_9=1,
                        five_zero_arrival_delay_minutes="28.00")],
       "flight": FLIGHTS}


def flightcase(cid, name, changes, verdict, drop=(), add=()):
    rows_ = DAY
    for index, kw in changes:
        rows_ = edit(rows_, "flight", index, **kw)
    fs = [r for n, r in enumerate(rows_["flight"]) if n not in drop] + list(add)
    case(cid, name, DU, with_(rows_, flight=fs), verdict)


for cid, tab in [("day-counts", "day_counts"), ("day-late", "day_late"), ("day-late-causes", "day_late_causes"),
                 ("day-zero", "day_zero")]:
    flightcase(cid, "fits", [], "SAT")
    breaks(cid, DAY, DU, [(tab, f, str(int(Q(DAY[tab][0][f])) + 1)) for f in list(FIELDS[tab])[1:]])
    standard(cid, DAY, DU)
    case(cid, "no-flight-rows", DU, with_(DAY, flight=[]), "NA")
    flightcase(cid, "blank-key", [(1, {"row": ""})], "U")
# presence conditions: a blank leaves the record out (sections 19 and 27)
flightcase("day-counts", "blank-cancelled", [(4, {"cancelled": ""})], "UNSAT")
flightcase("day-counts", "blank-diverted", [(5, {"diverted": ""})], "UNSAT")
flightcase("day-counts", "blank-ambiguous", [(6, {"ambiguous": ""})], "UNSAT")
flightcase("day-counts", "blank-cancelled-every-row", [(None, {"cancelled": ""})], "UNSAT")
case("day-counts", "half-is-only-a-row", DU, edit(with_(DAY, flight=FLIGHTS + [fl(13, c="0.50", d_="1.00", amb="1")]),
                                                  "day_counts", rows=13, ambiguous_outcome=5), "SAT")
flightcase("day-counts", "same-content-counts-twice", [], "UNSAT", add=[{**FLIGHTS[4], "row": "13"}])
flightcase("day-counts", "row-missing", [], "UNSAT", drop=(1,))
for cid in ["day-late", "day-late-causes"]:
    flightcase(cid, "blank-cancelled", [(1, {"cancelled": ""})], "UNSAT")
    flightcase(cid, "blank-diverted", [(1, {"diverted": ""})], "UNSAT")
    flightcase(cid, "blank-arr-delay", [(1, {"arr_delay": ""})], "UNSAT")
    flightcase(cid, "blank-arr-del15", [(1, {"arr_del15": ""})], "UNSAT")
    flightcase(cid, "delay-below-15", [(1, {"arr_delay": "14.00"})], "UNSAT")
    flightcase(cid, "del15-two", [(1, {"arr_del15": "2.00"})], "UNSAT")
    flightcase(cid, "not-late-row-removed", [], "SAT", drop=(3,))
flightcase("day-late", "blank-landings", [(0, {"div_airport_landings": ""})], "UNSAT")
flightcase("day-late", "landings-3", [(0, {"div_airport_landings": "3"})], "UNSAT")
flightcase("day-late", "late-row-missing", [], "UNSAT", drop=(1,))
for k in FIVE_K:
    # row 2 is the only conserving record; a blank cause makes it both missing and not complete
    flightcase("day-late-causes", f"blank-{k}", [(1, {k: ""})], "UNSAT")
for k in FIVE_K:
    flightcase("day-late-causes", f"negative-{k}", [(1, {k: "-1.00"})], "UNSAT")
flightcase("day-late-causes", "blank-unattributed", [(1, {"unattributed_minutes": ""})], "UNSAT")
flightcase("day-late-causes", "minutes-left-over", [(1, {"unattributed_minutes": "-5.00"})], "UNSAT")
flightcase("day-late-causes", "late-row-missing", [], "UNSAT", drop=(1,))
for k in FIVE_K:
    flightcase("day-zero", f"blank-{k}", [(0, {k: ""})], "UNSAT")
    flightcase("day-zero", f"negative-{k}", [(0, {k: "-1.00"})], "UNSAT")
for f_ in ["cancelled", "diverted", "arr_delay", "arr_del15", "div_airport_landings"]:
    flightcase("day-zero", f"blank-{f_}", [(0, {f_: ""})], "UNSAT")
flightcase("day-zero", "blank-minutes-one-row", [(3, {"unattributed_minutes": ""})], "U")
flightcase("day-zero", "blank-minutes-every-row", [(None, {"unattributed_minutes": ""})], "NA")
flightcase("day-zero", "study-wording-would-give-20", [(10, {"unattributed_minutes": "0.00"})], "UNSAT")
flightcase("day-zero", "row-with-minutes-missing", [], "UNSAT", drop=(10,))
flightcase("day-zero", "unrelated-row-missing", [], "SAT", drop=(3,))

# carrier-month claims
CU = "audit/2026/2026-03/WN"


def days(unit, tab, *values):
    names = [f for f in FIELDS[tab] if f != "unit"]
    return [row(tab, unit=f"{unit}/{unit.split('/')[2]}-{n:02d}", **dict(zip(names, v))) for n, v in enumerate(values, 1)]


def cmrows(unit):
    _, _, month, code = unit.split("/")
    win, wn = month in WINDOW, code == "WN"
    late = dict(late_arrivals=16, late_code_9=1, late_missing_any_cause=3, late_cause_conserving=8,
                wn_window_late=16 if wn and win else 0, other_window_late=16 if not wn and win else 0,
                f9_missing=3 if code == "F9" else 0, oo_code9=1 if code == "OO" else 0)
    zero = dict(late_five_zero=5, late_five_zero_code_9=1, five_zero_arrival_delay_minutes="35.00",
                wn_window_zero=5 if wn and win else 0, other_window_zero=5 if not wn and win else 0,
                sep_oct_2025_zero=5 if month in ("2025-09", "2025-10") else 0, wn_zero=5 if wn else 0,
                oo_zero_code9=1 if code == "OO" else 0)
    dots = [dr(unit, dotrow())]
    L = {"cm_late": [row("cm_late", unit=unit, **late)], "days_late": days(unit, "days_late", (10, 1), (6, 0)),
         "days_late_causes": days(unit, "days_late_causes", (2, 5), (1, 3)), "dotrows": dots}
    Zr = {"cm_zero": [row("cm_zero", unit=unit, **zero)],
          "days_zero": days(unit, "days_zero", (3, 1, "40.00"), (2, 0, "-5.00")), "dotrows": dots}
    return L, Zr


CC = {"cm_counts": [row("cm_counts", unit=CU, rows=100, ambiguous_outcome=1, cancelled=3, diverted=1)],
      "days_counts": days(CU, "days_counts", (50, 1, 2, 0), (50, 0, 1, 1))}
CL, CZ = cmrows(CU)
case("cm-counts", "fits", CU, CC, "SAT")
breaks("cm-counts", CC, CU, [("cm_counts", "rows", "101"), ("cm_counts", "ambiguous_outcome", "2"),
                             ("cm_counts", "cancelled", "4"), ("cm_counts", "diverted", "2")])
for cid, base, tabs in [("cm-counts", CC, ["days_counts"]), ("cm-late", CL, ["days_late", "days_late_causes"]),
                        ("cm-zero", CZ, ["days_zero"])]:
    standard(cid, base, CU)
    for tab in tabs:
        case(cid, f"no-rows-{tab}", CU, with_(base, **{tab: []}), "NA")
        case(cid, f"day-missing-{tab}", CU, with_(base, **{tab: base[tab][:1]}), "UNSAT")
        extra = row(tab, unit=f"{CU}/2026-03-03", **({"five_zero_arrival_delay_minutes": "0.00"}
                                                      if tab == "days_zero" else {}))
        case(cid, f"extra-zero-day-{tab}", CU, with_(base, **{tab: base[tab] + [extra]}), "SAT")
        case(cid, f"blank-key-{tab}", CU, edit(base, tab, 0, unit=""), "U")
        for f in list(FIELDS[tab])[1:]:
            case(cid, f"blank-one-day-{tab}-{f}", CU, edit(base, tab, 0, **{f: ""}), "U")
            case(cid, f"blank-all-days-{tab}-{f}", CU, edit(base, tab, None, **{f: ""}), "NA")
for cid, idx, tab in [("cm-late", 0, "cm_late"), ("cm-zero", 1, "cm_zero")]:
    base = cmrows(CU)[idx]
    case(cid, "fits", CU, base, "SAT")
    for f in list(FIELDS[tab])[1:]:
        case(cid, f"fails-{f}", CU, edit(base, tab, **{f: str(int(Q(base[tab][0][f])) + 1)}), "UNSAT")
    # every month once, carriers in turn: all 36 months and all 15 codes are read
    for n, month in enumerate(MONTHS):
        unit = f"audit/{month[:4]}/{month}/{CODES[n % 15]}"
        case(cid, f"code-{month}-{CODES[n % 15]}", unit, cmrows(unit)[idx], "SAT")
    for unit in ["audit/2026/2026-02/WN", "audit/2025/2025-09/WN", "audit/2025/2025-10/OO", "audit/2026/2026-10/F9",
                 "audit/2024/2024-05/F9", "audit/2026/2026-05/OO", "audit/2026/2026-06/AA"]:
        case(cid, f"subset-{unit.split('/')[2]}-{unit.split('/')[3]}", unit, cmrows(unit)[idx], "SAT")
    case(cid, "no-dotrows", CU, with_(base, dotrows=[]), "NA")
    other = dr("audit/2026/2026-03/AA", dotrow(sched=0, on=0, canc=0, div=0, counts=(0, 0, 0, 0, 0)))
    case(cid, "two-dotrows", CU, with_(base, dotrows=base["dotrows"] + [other]), "U")
    case(cid, "blank-carrier", CU, edit(base, "dotrows", carrier=""), "U")
    case(cid, "unlisted-carrier", CU, edit(base, "dotrows", carrier="ZZ"), "U")
    case(cid, "unlisted-month", CU, edit(base, "dotrows", month="2026-11"), "U")
    case(cid, "blank-month", CU, edit(base, "dotrows", month=""), "U")
    case(cid, "blank-key-dotrows", CU, edit(base, "dotrows", unit=""), "U")

# study claims
PAIRS = [(m, c) for m in MONTHS for c in CODES]
drop = [p for p in PAIRS if p[1] != "WN" and p[0] < "2025-01"][:37]
PAIRS = [p for p in PAIRS if p not in set(drop)]
assert len(PAIRS) == 503 and {m for m, _ in PAIRS} == set(MONTHS) and {c for _, c in PAIRS} == set(CODES)
UNITS = [f"audit/{m[:4]}/{m}/{c}" for m, c in PAIRS]


def cms(tab, rest, *special):
    """503 rows: special values first, then rest."""
    names = [f for f in FIELDS[tab] if f != "unit"]
    values = list(special) + [rest] * (503 - len(special))
    return [row(tab, unit=u_, **dict(zip(names, v))) for u_, v in zip(UNITS, values)]


def study(cid, rep, reptab, recs, fails, sums):
    base = {reptab: [row(reptab, **rep)], **recs}
    case(cid, "fits", "audit", base, "SAT")
    for f, v in fails:
        case(cid, f"fails-{f}", "audit", edit(base, reptab, **{f: v}), "UNSAT")
    case(cid, "blank-reported", "audit", edit(base, reptab, **{f: "" for f in rep}), "NA")
    case(cid, "no-reported-row", "audit", with_(base, **{reptab: []}), "NA")
    case(cid, "repeated-reported-row", "audit", with_(base, **{reptab: base[reptab] * 2}), "U")
    some, every, keyless = base, base, base
    for tab, fields in sums.items():
        case(cid, f"no-rows-{tab}", "audit", with_(base, **{tab: []}), "NA")
        case(cid, f"502-rows-{tab}", "audit", with_(base, **{tab: base[tab][:-1]}), "U")
        some = edit(some, tab, 7, **{f: "" for f in fields})
        every = edit(every, tab, None, **{f: "" for f in fields})
        keyless = edit(keyless, tab, 7, unit="")
    if sums:
        case(cid, "blank-in-one-row", "audit", some, "U")
        case(cid, "blank-in-every-row", "audit", every, "NA")
        case(cid, "blank-key", "audit", keyless, "U")
    return base


study("study-counts", dict(rows=1007, ambiguous_outcome=1), "study_counts",
      {"cms_counts": cms("cms_counts", (2, 0, 0, 0), (3, 1, 0, 0))},
      [("rows", 1008), ("ambiguous_outcome", 2)], {"cms_counts": COUNTS[:2]})
study("study-late", dict(late_arrivals=507, late_code_9=1, late_missing_any_cause=2, late_cause_conserving=505),
      "study_late", {"cms_late": cms("cms_late", (1, 0, 0, 1, 0, 0, 0, 0), (5, 1, 2, 3, 0, 0, 0, 0))},
      [("late_arrivals", 508), ("late_code_9", 2), ("late_missing_any_cause", 3), ("late_cause_conserving", 506)],
      {"cms_late": LATE + LCAUSE})
study("study-zero", dict(late_five_zero=4, late_five_zero_code_9=1, five_zero_arrival_delay_minutes="7.50"),
      "study_zero", {"cms_zero": cms("cms_zero", (0, 0, "0.00", 0, 0, 0, 0, 0), (4, 1, "-5.00", 0, 0, 0, 0, 0),
                                     (0, 0, "12.50", 0, 0, 0, 0, 0))},
      [("late_five_zero", 5), ("late_five_zero_code_9", 2), ("five_zero_arrival_delay_minutes", "7.51")],
      {"cms_zero": ZERO})
SUBS = study("subsets", dict(wn_window_late=509, other_window_late=8, f9_missing=9, oo_code9=10,
                             wn_window_zero=111, other_window_zero=12, sep_oct_2025_zero=13, wn_zero=14,
                             oo_zero_code9=15), "subsets",
             {"cms_late": cms("cms_late", (0, 0, 0, 0, 1, 0, 0, 0), (0, 0, 0, 0, 7, 8, 9, 10)),
              "cms_zero": cms("cms_zero", (0, 0, "0.00", 0, 0, 0, 0, 0), (0, 0, "0.00", 11, 12, 13, 14, 15),
                              (0, 0, "0.00", 100, 0, 0, 0, 0))},
             [(f, v) for f, v in zip(LSUB + ZSUB, [510, 9, 10, 11, 112, 13, 14, 15, 16])],
             {"cms_late": LSUB, "cms_zero": ZSUB})


def dots(units, base, *special):
    values = list(special) + [base] * (len(units) - len(special))
    return [dr(u_, v) for u_, v in zip(units, values)]


def simple(sched, on=7, canc=1, div=0, counts=(1, 0, 1, 0, 0)):
    return dotrow(sched=sched, on=on, canc=canc, div=div, counts=counts)


NUMS = BASE4 + CAUSES
rep = dict(rows=503, scheduled=5023, on_time=3514, cancelled=502, diverted=0, late=1007, cause_sum=1004, gap=3)
DS = study("dot-study", rep, "dot_total", {"dotrows": dots(UNITS, simple(10), simple(13), ZDOT)},
           [("rows", 504), ("scheduled", 5024), ("on_time", 3515), ("cancelled", 503), ("diverted", 1),
            ("late", 1008), ("cause_sum", 1005), ("gap", 4)], {})
case("dot-study", "no-rows-dotrows", "audit", with_(DS, dotrows=[]), "NA")
case("dot-study", "one-row-missing", "audit", with_(DS, dotrows=DS["dotrows"][:-1]), "UNSAT")
case("dot-study", "502-rows-with-502-totals", "audit",
     with_(edit(DS, "dot_total", rows=502, scheduled=5013, on_time=3507, cancelled=501, late=1005, cause_sum=1002),
           dotrows=DS["dotrows"][:-1]), "SAT")
case("dot-study", "blank-in-one-row", "audit", edit(DS, "dotrows", 7, **{f: "" for f in NUMS}), "U")
case("dot-study", "blank-in-every-row", "audit", edit(DS, "dotrows", None, **{f: "" for f in NUMS}), "NA")
case("dot-study", "blank-key", "audit", edit(DS, "dotrows", 7, unit=""), "U")

YU = ["audit/2024/2024-01/AA", "audit/2024/2024-02/DL", "audit/2024/2024-03/WN"]
PY = {"period": [row("period", carrier_months=3, rows=159, dot_late=27, late_arrivals=26)],
      "dotrows": [dr(YU[0], dotrow()), dr(YU[1], dotrow(sched=50, on=40, canc=1, div=0)),
                  dr(YU[2], dotrow(sched=10, on=7, canc=0, div=1))],
      "cms_counts": [row("cms_counts", unit=u_, rows=v) for u_, v in zip(YU, [100, 49, 10])],
      "cms_late": [row("cms_late", unit=u_, late_arrivals=v) for u_, v in zip(YU, [15, 9, 2])]}
P = "audit/2024"
case("period", "fits", P, PY, "SAT")
breaks("period", PY, P, [("period", "dot_late", "28"), ("period", "rows", "160"), ("period", "late_arrivals", "27")])
case("period", "wrong-month-count", P, edit(PY, "period", carrier_months=4), "U")
case("period", "dotrows-row-missing", P, with_(PY, dotrows=PY["dotrows"][:2]), "UNSAT")
case("period", "dotrows-extra-zero-row", P,
     with_(PY, dotrows=PY["dotrows"] + [dr("audit/2024/2024-04/AA", ZDOT)]), "UNSAT")
case("period", "zero-figures", P, with_(edit(PY, "period", dot_late=18),
                                        dotrows=[PY["dotrows"][0], dr(YU[1], ZDOT), PY["dotrows"][2]]), "SAT")
standard("period", PY, P)
for tab in ["dotrows", "cms_counts", "cms_late"]:
    case("period", f"no-rows-{tab}", P, with_(PY, **{tab: []}), "NA")
    case("period", f"blank-key-{tab}", P, edit(PY, tab, 0, unit=""), "U")
for tab in ["cms_counts", "cms_late"]:
    case("period", f"one-row-missing-{tab}", P, with_(PY, **{tab: PY[tab][:2]}), "U")
for tab, f in [("cms_counts", "rows"), ("cms_late", "late_arrivals")] + [("dotrows", f) for f in BASE4]:
    case("period", f"blank-one-{tab}-{f}", P, edit(PY, tab, 0, **{f: ""}), "U")
    case("period", f"blank-every-{tab}-{f}", P, edit(PY, tab, None, **{f: ""}), "NA")

GAPS = ["10"] * 25 + ["-10"] * 25 + ["9"] * 5 + ["-9"] * 5 + ["0"] * 443
SH = {"share": [row("share", excluded_rows=50, excluded_pct="9.94")], "dotrows": dots(UNITS, simple(10)),
      "study_implied": [row("study_implied", unit=u_, gap=g) for u_, g in zip(UNITS, GAPS)]}
X = "excluded-share"
case(X, "fits", "audit", SH, "SAT")
case(X, "near-miss", "audit", edit(SH, "share", excluded_pct="9.95"), "UNSAT")
breaks(X, SH, "audit", [("share", "excluded_rows", "51")])
case(X, "pct-one-decimal", "audit", edit(SH, "share", excluded_pct="9.9"), "U")
case(X, "gap-9-not-excluded", "audit", edit(SH, "study_implied", 0, gap=9), "UNSAT")
case(X, "gap-minus-9-not-excluded", "audit", edit(SH, "study_implied", 25, gap=-9), "UNSAT")
standard(X, SH, "audit")
for tab in ["dotrows", "study_implied"]:
    case(X, f"no-rows-{tab}", "audit", with_(SH, **{tab: []}), "NA")
    case(X, f"502-rows-{tab}", "audit", with_(SH, **{tab: SH[tab][:-1]}), "U")
    case(X, f"blank-key-{tab}", "audit", edit(SH, tab, 7, unit=""), "U")
case(X, "blank-gap-one-row", "audit", edit(SH, "study_implied", 60, gap=""), "U")
case(X, "blank-gap-every-row", "audit", edit(SH, "study_implied", None, gap=""), "U")


def wnrows(month, code):
    if code == "WN":
        return simple(13) if month in WINDOW else simple(12)
    return simple(11) if month in WINDOW else simple(10)


W = "southwest-gap-sum"
SW = {"wn_gaps": [row("wn_gaps", gap_sum=24)],
      "dotrows": [dr(u_, wnrows(m, c)) for u_, (m, c) in zip(UNITS, PAIRS)]}
first = PAIRS.index(("2026-03", "WN"))
case(W, "fits", "audit", SW, "SAT")
breaks(W, SW, "audit", [("wn_gaps", "gap_sum", "25"), ("wn_gaps", "gap_sum", "23")])
case(W, "all-zero", "audit", {"wn_gaps": [row("wn_gaps")], "dotrows": [dr(u_, ZDOT) for u_ in UNITS]}, "SAT")
standard(W, SW, "audit")
case(W, "no-rows-dotrows", "audit", with_(SW, dotrows=[]), "NA")
case(W, "502-rows-dotrows", "audit", with_(SW, dotrows=SW["dotrows"][1:]), "U")
case(W, "blank-key", "audit", edit(SW, "dotrows", first, unit=""), "U")
# selectors (section 27): needed and blank or unlisted is UNKNOWN; a row the other selector leaves out is not read
wn_old, aa_win, aa_old = (PAIRS.index(p) for p in [("2024-07", "WN"), ("2026-03", "AA"), ("2024-07", "AA")])
for f, bad, needed, left_out in [("carrier", "ZZ", first, wn_old), ("month", "2026-11", first, aa_win)]:
    for word, text in [("blank", ""), ("unlisted", bad)]:
        case(W, f"{word}-{f}-needed", "audit", edit(SW, "dotrows", needed, **{f: text}), "U")
        case(W, f"{word}-{f}-row-left-out", "audit", edit(SW, "dotrows", left_out, **{f: text}), "SAT")
    case(W, f"blank-{f}-every-row", "audit", edit(SW, "dotrows", None, **{f: ""}), "U")
case(W, "blank-carrier-and-month", "audit", edit(SW, "dotrows", aa_old, carrier="", month=""), "U")
case(W, "blank-numbers-one-row", "audit", edit(SW, "dotrows", first, **{f: "" for f in NUMS}), "U")
case(W, "blank-numbers-every-row", "audit", edit(SW, "dotrows", None, **{f: "" for f in NUMS}), "NA")

# cross-source, section 15 and 17
CM = {"cm_counts": [row("cm_counts", unit=UNIT, rows=100, cancelled=3, diverted=1)], "dot": [dotrow()]}
for cid, col, f in [("rows-match", "rows", "scheduled"), ("cancelled-match", "cancelled", "cancelled"),
                    ("diverted-match", "diverted", "diverted")]:
    case(cid, "fits", UNIT, CM, "SAT")
    breaks(cid, CM, UNIT, [("cm_counts", col, str(int(CM["cm_counts"][0][col]) + 1))])
    case(cid, "all-zero", UNIT, edit(edit(CM, "cm_counts", **{col: 0}), "dot", **{f: 0}), "SAT")
    standard(cid, CM, UNIT)
NZ = {"cm_zero": [row("cm_zero", unit=UNIT, late_five_zero=2)], "dot": [dotrow(sched=102)]}
c = "counts-net-zeros"
case(c, "fits", UNIT, NZ, "SAT")
case(c, "near-miss", UNIT, edit(NZ, "dot", scheduled=105), "UNSAT")
case(c, "zeros-not-netted", UNIT, edit(NZ, "cm_zero", late_five_zero=10), "UNSAT")
case(c, "all-zero", UNIT, {"cm_zero": [row("cm_zero", unit=UNIT)], "dot": [ZDOT]}, "SAT")
case(c, "below-min", UNIT, edit(NZ, "dot", weather="-1"), "U")
standard(c, NZ, UNIT)

# single carrier-month claims
ZC = {f: "" for f in CASEF}


def crow(**kw):
    return {**ZC, **{k: str(v) for k, v in kw.items()}}


def single(cid, unit, base, fails, zero=None, zero_verdict="SAT"):
    case(cid, "fits", unit, base, "SAT")
    breaks(cid, base, unit, fails)
    if zero:
        case(cid, "all-zero", unit, zero, zero_verdict)
    standard(cid, base, unit)


B6 = "audit/2025/2025-11/B6"
T3 = {"case": [crow(late=16, cause_sum=15, gap=1, zeros=1, gap_less_z=0)],
      "cm_zero": [row("cm_zero", late_five_zero=1, unit=B6)], "implied": [row("implied", late=16, cause_sum=15, gap=1)]}
single("table3", B6, T3, [("case", "late", 17), ("case", "cause_sum", 14), ("implied", "gap", 2),
                          ("case", "zeros", 2), ("case", "gap_less_z", 1)])
single("case-yx", "audit/2025/2025-09/YX",
       {"case": [crow(ambiguous=7)], "cm_counts": [row("cm_counts", unit="audit/2025/2025-09/YX", ambiguous_outcome=7)]},
       [("case", "ambiguous", 8)])
JB = {"case": [crow(scheduled=100, on_time=80, cancelled=3, diverted=1, late=16)], "dot": [dotrow()],
      "cm_late": [row("cm_late", unit=B6, late_arrivals=16)]}
single("case-jetblue", B6, JB,
       [("case", "scheduled", 101), ("case", "on_time", 81), ("case", "cancelled", 4), ("case", "diverted", 2),
        ("case", "late", 17), ("cm_late", "late_arrivals", 15)],
       {"case": [crow(scheduled=0, on_time=0, cancelled=0, diverted=0, late=0)], "dot": [ZDOT],
        "cm_late": [row("cm_late", unit=B6)]})
DL = "audit/2024/2024-04/DL"
DE = {"case": [crow(scheduled=100, late=16, bts_rows=98, bts_late=15, rows_diff=2, late_diff=1)], "dot": [dotrow()],
      "cm_counts": [row("cm_counts", unit=DL, rows=98)], "cm_late": [row("cm_late", unit=DL, late_arrivals=15)]}
single("case-delta", DL, DE,
       [("case", "scheduled", 101), ("case", "late", 17), ("cm_counts", "rows", 97), ("cm_late", "late_arrivals", 14),
        ("case", "rows_diff", 3), ("case", "late_diff", 2)],
       {"case": [crow(scheduled=0, late=0, bts_rows=0, bts_late=0, rows_diff=0, late_diff=0)], "dot": [ZDOT],
        "cm_counts": [row("cm_counts", unit=DL)], "cm_late": [row("cm_late", unit=DL)]})
SWU = "audit/2026/2026-10/WN"
SWD = dotrow(sched=300, on=240, canc=8, div=2, counts=(24, 3, 12, 0, 11),
             pct=("8.00", "1.00", "4.00", "0.00", "3.64"))
CSW = {"case": [crow(scheduled=300, on_time=240, cancelled=8, diverted=2, late=50, late_pct="16.666667",
                     pct_sum="16.64", pct_upper="16.665", pct_centre="49.92", shortfall="0.005")], "dot": [SWD]}
single("case-southwest", SWU, CSW,
       [("case", "scheduled", 301), ("case", "on_time", 241), ("case", "cancelled", 9), ("case", "diverted", 3),
        ("case", "pct_sum", "16.65"), ("case", "pct_upper", "16.664"), ("case", "pct_centre", "49.93"),
        ("case", "shortfall", "0.006")],
       {"case": [crow(scheduled=0, on_time=0, cancelled=0, diverted=0, late=0, late_pct="0.000000", pct_sum="0",
                      pct_upper="0.025", pct_centre="0", shortfall="0")], "dot": [ZDOT]}, "U")
ZSW = {"case": [crow(scheduled=0, on_time=0, cancelled=0, diverted=0, late=0, late_pct="0.000000", pct_sum="0",
                     pct_upper="0.025", pct_centre="0", shortfall="0")], "dot": [ZDOT]}
case("case-southwest", "zero-scheduled-rest-fails", SWU, edit(ZSW, "case", shortfall="1"), "UNSAT")
# every dot figure but scheduled at its minimum: 100.000000 x 300 / 100 = 300; 300 x 0.025 / 100 = 0.075
case("case-southwest", "dot-at-minimum", SWU,
     {"case": [crow(scheduled=300, on_time=0, cancelled=0, diverted=0, late=300, late_pct="100.000000",
                    pct_sum="0.00", pct_upper="0.025", pct_centre="0", shortfall="299.925")],
      "dot": [dotrow(sched=300, on=0, canc=0, div=0, pct=("0.00",) * 5)]}, "SAT")
case("case-southwest", "late-pct-near-miss", SWU, edit(CSW, "case", late_pct="16.666666"), "UNSAT")
case("case-southwest", "late-pct-five-decimals", SWU, edit(CSW, "case", late_pct="16.66667"), "U")
case("case-southwest", "printed-late-not-scheduled-rest", SWU, edit(CSW, "dot", on_time=239), "UNSAT")
T4 = {"case": [crow(carrier_delay=6, weather=1, nas=5, security=0, late_aircraft=4, carrier_delay_pct="6.00",
                    weather_pct="1.00", nas_pct="5.00", security_pct="0.00", late_aircraft_pct="4.00",
                    cause_sum=16, pct_sum="16.00")], "dot": [dotrow()]}
single("case-table4", B6, T4,
       [("case", f, v) for f, v in zip(CAUSES + PCTS, ["7", "2", "6", "1", "5", "6.01", "1.01", "5.01", "0.01",
                                                       "4.01"])] + [("case", "cause_sum", 17),
                                                                    ("case", "pct_sum", "16.01")],
       {"case": [crow(**{f: 0 for f in CAUSES + PCTS + ["cause_sum", "pct_sum"]})], "dot": [ZDOT]})
RG = {"case": [crow(range_low="5.995", range_high="6.005")], "dot": [dotrow(counts=(5, 1, 5, 0, 4),
                                                                          pct=("6.00", "1.00", "5.00", "0.00", "4.00"))]}
single("case-range", B6, RG, [("case", "range_low", "5.994"), ("case", "range_high", "6.006"),
                              ("dot", "carrier_delay", "6")],
       # section 5: case-range is not covered by the zero rule and is decided by its equations
       {"case": [crow(range_low="0", range_high="0")], "dot": [ZDOT]}, "UNSAT")
case("case-range", "carrier-delay-at-minimum", B6, edit(RG, "dot", carrier_delay=0), "SAT")
case("case-range", "pct-at-minimum", B6,
     edit(edit(RG, "dot", carrier_delay_pct="0.00"), "case", range_low="-0.005", range_high="0.005"), "UNSAT")
SB = {"case": [crow(substitute=4, new_gap=2)], "dot": [dotrow()]}
single("case-substitute", B6, SB, [("case", "substitute", 5), ("case", "new_gap", 3)],
       {"case": [crow(substitute=0, new_gap=0)], "dot": [ZDOT]})
case("case-substitute", "carrier-delay-left-out", B6, edit(SB, "dot", carrier_delay=90), "SAT")

# section 25
DD = {"dot": [dotrow()], "dotrows": [dr(UNIT, dotrow())]}
x = "dotrows-dot"
case(x, "fits", UNIT, DD, "SAT")
for f in DOT:
    case(x, f"fails-{f}", UNIT, edit(DD, "dot", **{f: str(int(Q(DD['dot'][0][f])) + 1) + (".00" if f in PCTS else "")}),
         "UNSAT")
    case(x, f"blank-dotrows-{f}", UNIT, edit(DD, "dotrows", **{f: ""}), "NA")
case(x, "all-zero", UNIT, {"dot": [ZDOT], "dotrows": [dr(UNIT, ZDOT)]}, "SAT")
standard(x, DD, UNIT)
case(x, "no-dotrows", UNIT, with_(DD, dotrows=[]), "NA")
case(x, "two-dotrows-same-sum", UNIT, with_(DD, dotrows=DD["dotrows"] + [dr("audit/2024/2024-07/DL", ZDOT)]), "U")
case(x, "blank-key", UNIT, edit(DD, "dotrows", unit=""), "U")


# ---------------------------------------------------------------- equation values worked by hand (NOTES.md)
def pts(*pairs):
    return [((p, p, p), (q, q, q)) for p, q in pairs]


def one(v, lo, hi):
    return [(("100",) * 3, (v, lo, hi))]


HAND = {
    "counts-fits": one("100", "98", "102.5"), "wide-fits": one("100", "96", "105"),
    "percentages-fits": one("100", "99.98", "100.025"), "tolerance-percentage-fits": one("100", "99.96", "100.05"),
    "tolerance-two-flights-fits": one("100", "93", "110"),
    "boundary-two-flights-fits": pts(("110", "110")),
    "gap-zero-fits": pts(("100", "100"), ("16", "16"), ("16", "16"), ("0", "0")),
    "gap-1-fits-plus": pts(("100", "100"), ("15", "15"), ("16", "16"), ("1", "1")),
    "gap-2-fits-plus": pts(("100", "100"), ("14", "14"), ("16", "16"), ("2", "2")),
    "gap-10-37-fits": pts(("100", "100"), ("16", "16"), ("52", "52"), ("36", "10"), ("36", "37")),
    "day-counts-fits": pts(("12", "12"), ("4", "4"), ("1", "1"), ("1", "1")),
    "day-late-fits": pts(("5", "5"), ("1", "1")), "day-late-causes-fits": pts(("5", "5"), ("1", "1")),
    "day-zero-fits": pts(("1", "1"), ("1", "1"), ("28", "28")),
    "cm-counts-fits": pts(("100", "100"), ("1", "1"), ("3", "3"), ("1", "1")),
    "cm-late-fits": pts(("16", "16"), ("1", "1"), ("3", "3"), ("8", "8"), ("16", "16"), ("0", "0"), ("0", "0"),
                        ("0", "0")),
    "cm-zero-fits": pts(("5", "5"), ("1", "1"), ("35", "35"), ("5", "5"), ("0", "0"), ("0", "0"), ("5", "5"),
                        ("0", "0")),
    "study-counts-fits": pts(("1007", "1007"), ("1", "1")),
    "study-late-fits": pts(("507", "507"), ("1", "1"), ("2", "2"), ("505", "505")),
    "study-zero-fits": pts(("4", "4"), ("1", "1"), ("7.5", "7.5")),
    "dot-study-fits": pts(("503", "503"), ("5023", "5023"), ("3514", "3514"), ("502", "502"), ("0", "0"),
                          ("5023", "5023"), ("1004", "1004"), ("1007", "1007")),
    "period-fits": pts(("3", "3"), ("160", "160"), ("159", "159"), ("26", "26")),
    "excluded-share-fits": [(("49.9982", "49.97305", "50.02335"), ("50",) * 3)] + pts(("50", "50")),
    "southwest-gap-sum-fits": pts(("104", "104")),
    "subsets-fits": pts(*[(v, v) for v in "509 8 9 10 111 12 13 14 15".split()]),
    "rows-match-fits": pts(("100", "100")), "cancelled-match-fits": pts(("3", "3")),
    "diverted-match-fits": pts(("1", "1")),
    "counts-net-zeros-fits": [(("102",) * 3, ("102", "100", "104.5"))],
    "table3-fits": pts(("16", "16"), ("15", "15"), ("1", "1"), ("1", "1"), ("1", "1")),
    "case-yx-fits": pts(("7", "7")),
    "case-jetblue-fits": pts(("100", "100"), ("80", "80"), ("3", "3"), ("1", "1"), ("100", "100"), ("16", "16")),
    "case-delta-fits": pts(("100", "100"), ("100", "100"), ("98", "98"), ("15", "15"), ("100", "100"), ("16", "16")),
    "case-southwest-fits": pts(("300", "300"), ("240", "240"), ("8", "8"), ("2", "2"), ("300", "300"))
    + [(("50.000001", "49.9999995", "50.0000025"), ("50",) * 3)]
    + pts(("16.64", "16.64"), ("16.665", "16.665"), ("49.92", "49.92"), ("50", "50")),
    "case-table4-fits": pts(*[(v, v) for v in "6 1 5 0 4 6 1 5 0 4 16 16".split()]),
    "case-range-fits": pts(("6", "6"), ("6.005", "6.005"), ("5.995", "5.5")),
    "case-substitute-fits": pts(("100", "100")),
    "dotrows-dot-fits": pts(*[(v, v) for v in "100 80 3 1 6 1 5 0 4 6 1 5 0 4".split()]),
}
by_id = {c_["id"]: c_ for c_ in CASES}
assert {k.rsplit("-fits", 1)[0] for k in HAND} == set(CLAIMS), set(CLAIMS) ^ {k.rsplit("-fits", 1)[0] for k in HAND}
for key, want in HAND.items():
    reading = next(iter(by_id[key]["readings"].values()))
    got = [((e["left"]["value"], e["left"]["low"], e["left"]["high"]),
            (e["right"]["value"], e["right"]["low"], e["right"]["high"])) for e in reading["equations"]]
    norm = [tuple(tuple(map(Q, s)) for s in p) for p in got]
    assert norm == [tuple(tuple(map(Q, s)) for s in p) for p in want], (key, got, want)

# ---------------------------------------------------------------- write
OBJECTIONS = []
claims_out, rests = [], {}
for cid, c_ in CLAIMS.items():
    place = [{"document": "manual", "place": c_.pop("_section")}]
    claims_out.append(c_)
    rests[cid] = {r["id"]: {"reading": place, "equations": [place for _ in r["equations"]]} for r in c_["readings"]}
used_tables = set()
for cid in CLAIMS:
    used_tables |= set(claim_tables(cid))
assert used_tables == set(TABLES)
example = {"schema": "bettong.example/1",
           "author": {"agent_id": "PLACEHOLDER-AGENT-ID", "session_id": "PLACEHOLDER-SESSION-ID"},
           "documents": {"manual": {"from": None, "to": None}}, "copies_confirmed": ["manual"],
           "rule": {"tables": list(TABLES.values()), "claims": claims_out}, "rests_on": rests,
           "objections": OBJECTIONS, "cases": CASES}
for old in OUT.glob("*.csv"):  # ids changed case; the file system does not tell 9E from 9e
    old.unlink()
for name, data in FILES.items():
    (OUT / name).write_bytes(data)
(OUT / "example.json").write_text(json.dumps(example, separators=(",", ":")) + "\n")
back = json.loads((OUT / "example.json").read_text())
assert set(back) == {"schema", "author", "documents", "copies_confirmed", "rule", "rests_on", "objections", "cases"}
print("claims", len(claims_out), "cases", len(CASES), "hand", len(HAND))
print("json MB", (OUT / "example.json").stat().st_size / 1e6, "csv MB", sum(map(len, FILES.values())) / 1e6)
verdicts = {}
for c_ in CASES:
    verdicts.setdefault(c_["claim"], set()).add(c_["verdict"])
assert all({"SAT", "UNSAT", "UNAVAILABLE", "UNKNOWN"} <= v for v in verdicts.values()), verdicts
