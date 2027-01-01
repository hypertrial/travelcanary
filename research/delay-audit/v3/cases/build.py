"""Writes the case files from the manual (documents/manual.md) and hand arithmetic.

Nothing here decides a verdict: every verdict is typed beside its rows, with the arithmetic in its note.
fl() fills the two derived flight fields as manual sections 11 and 12 define them. No checker or reader is run.
Run: python3 -I build.py
"""

import copy
import csv
import io
import json
from decimal import Decimal
from pathlib import Path

HERE = Path(__file__).resolve().parent

SAT, UNSAT, UNK, UNAV = "SAT", "UNSAT", "UNKNOWN", "UNAVAILABLE"

CAUSES = ["carrier_delay", "weather", "nas", "security", "late_aircraft"]
PCTS = [c + "_pct" for c in CAUSES]
K = ["carrierdelay", "weatherdelay", "nasdelay", "securitydelay", "lateaircraftdelay"]
CARRIERS = "9E AA AS B6 DL F9 G4 HA MQ NK OH OO UA WN YX".split()
MONTHS = [f"{y}-{m:02d}" for y in range(2023, 2027) for m in range(1, 13) if "2023-11" <= f"{y}-{m:02d}" <= "2026-10"]
WINDOW = [m for m in MONTHS if m >= "2026-03"]

DOT = ["scheduled", "on_time", "cancelled", "diverted"] + [x for c in CAUSES for x in (c, c + "_pct")]
COUNTS = ["unit", "rows", "ambiguous_outcome", "cancelled", "diverted"]
LATE = ["unit", "late_arrivals", "late_code_9"]
LCAUSE = ["unit", "late_missing_any_cause", "late_cause_conserving"]
ZERO = ["unit", "late_five_zero", "late_five_zero_code_9", "five_zero_arrival_delay_minutes"]
SUB_LATE = ["wn_window_late", "other_window_late", "f9_missing", "oo_code9"]
SUB_ZERO = ["wn_window_zero", "other_window_zero", "sep_oct_2025_zero", "wn_zero", "oo_zero_code9"]
CMLATE = LATE + LCAUSE[1:] + SUB_LATE
CMZERO = ZERO + SUB_ZERO
TABLES = {
    "dot": DOT,
    "dotrows": ["unit", "carrier", "month"] + DOT,
    "flight": ["row", "cancelled", "diverted", "arr_delay", "arr_del15"] + K
    + ["div_airport_landings", "unattributed_minutes", "ambiguous"],
    "day_counts": COUNTS, "days_counts": COUNTS, "cm_counts": COUNTS, "cms_counts": COUNTS,
    "day_late": LATE, "days_late": LATE,
    "day_late_causes": LCAUSE, "days_late_causes": LCAUSE,
    "day_zero": ZERO, "days_zero": ZERO,
    "cm_late": CMLATE, "cms_late": CMLATE, "cm_zero": CMZERO, "cms_zero": CMZERO,
    "implied": ["late", "cause_sum", "gap"],
    "period": ["carrier_months", "rows", "dot_late", "late_arrivals"],
    "study_counts": ["rows", "ambiguous_outcome"],
    "study_late": ["late_arrivals", "late_code_9", "late_missing_any_cause", "late_cause_conserving"],
    "study_zero": ["late_five_zero", "late_five_zero_code_9", "five_zero_arrival_delay_minutes"],
    "dot_total": ["rows", "scheduled", "on_time", "cancelled", "diverted", "late", "cause_sum", "gap"],
    "share": ["excluded_rows", "excluded_pct"],
    "wn_gaps": ["gap_sum"],
    "subsets": SUB_LATE + SUB_ZERO,
    "study_implied": ["unit", "gap"],
    "case": ("late cause_sum gap zeros gap_less_z ambiguous scheduled on_time cancelled diverted bts_rows bts_late "
             "rows_diff late_diff late_pct pct_sum pct_upper pct_centre shortfall carrier_delay weather nas security "
             "late_aircraft carrier_delay_pct weather_pct nas_pct security_pct late_aircraft_pct range_low "
             "range_high substitute new_gap").split(),
}

CASES = {}  # name -> (claim, verdict, rows, note)
PINS = []  # (claim, term, name_a, verdict_a, name_b, verdict_b)
PENDING = []
JOINS = []


# ---- helpers ----
def add(claim, slug, verdict, rows, note):
    name = f"{claim}/{slug}"
    old = CASES.get(name)
    assert old is None or old[1:3] == (verdict, rows), name
    CASES.setdefault(name, (claim, verdict, copy.deepcopy(rows), note))
    return name


def pin(claim, term, a, b):
    """a and b are (slug, verdict, rows, note): identical but for what the term governs."""
    assert a[1] != b[1] and a[2] != b[2], (claim, term)
    PINS.append((claim, term, add(claim, *a), a[1], add(claim, *b), b[1]))


def mod(source, table, index=0, /, **values):
    out = copy.deepcopy(source)
    out[table][index].update({k: str(v) for k, v in values.items()})
    return out


def bump(rows, table, field, by=1, index=0):
    return mod(rows, table, index, **{field: Decimal(rows[table][index][field]) + Decimal(str(by))})


def s(**values):
    return {k: str(v) for k, v in values.items()}


def generic(claim, base, needed, note="manual section 19"):
    """Section 19 on a SAT base: blank, non-number, absent, repeated, not whole, below the minimum."""
    sat = ("base", SAT, base, CASES.get(f"{claim}/base", (0, 0, 0, "base"))[3])
    for table, fields in needed.items():
        for f in fields:
            pin(claim, f"presence {table}.{f}", sat, (f"blank-{table}-{f}", UNAV, mod(base, table, **{f: ""}), f"blank needed number: {note}"))
        pin(claim, f"one {table} row present", sat, (f"norow-{table}", UNAV, {**base, table: []}, f"no reported row: {note}"))
        pin(claim, f"{table} row not repeated", sat, (f"repeat-{table}", UNK, {**base, table: base[table] * 2}, f"repeated reported row: {note}"))
        pin(claim, f"{table}.{fields[0]} is a number", sat, (f"text-{table}", UNAV, mod(base, table, **{fields[0]: "n/a"}), f"text that is not a number: {note}"))
    for table, fields in needed.items():
        whole = [f for f in fields if f not in CAUSES + PCTS + ["five_zero_arrival_delay_minutes", "excluded_pct", "late_pct",
                 "pct_sum", "pct_upper", "pct_centre", "shortfall", "range_low", "range_high"]]
        if whole:
            f = whole[0]
            pin(claim, f"{table}.{f} whole", sat, (f"frac-{table}", UNK, bump(base, table, f, "0.5"), f"not whole in a whole field: {note}"))
        if table == "dot":
            low = mod(base, table, **{fields[-1]: "-1"})
            if claim in ("wide", "tolerance-two-flights"):  # allowance 1 or 2 reaches 0
                why = {"wide": "-1+-1 cut to [0,0]; others at most 51, residual 60",
                       "tolerance-two-flights": "-1+-2 cut to [0,1]; others at most 55, total at most 56 < 60"}[claim]
                pin(claim, "allowance reaching the minimum is cut and decided", sat, ("negative-dot", UNSAT, low, f"section 19: {why}"))
            else:
                pin(claim, "dot minimum zero", sat, ("negative-dot", UNK, low, f"below stated minimum: {note}"))


# ---- allocation claims (sections 2-5, 17, 18) ----
def dot(sched=1000, on=900, canc=30, div=10, causes=(25, 5, 15, 2, 13), pcts=("50.00",) * 5):
    row = s(scheduled=sched, on_time=on, cancelled=canc, diverted=div)
    row.update({c: str(v) for c, v in zip(CAUSES, causes)})
    row.update(dict(zip(PCTS, pcts)))
    return {"dot": [row]}


OUTCOMES = ["scheduled", "on_time", "cancelled", "diverted"]


def flights_claim(claim, tol, extra=0, extra_rows=None):
    """Claims on printed counts: sched = on+canc+div+sum(alloc)+extra, alloc in [max(0,c-tol), c+tol]."""
    extra_rows = extra_rows or {}
    d = lambda **kw: {**dot(**kw), **copy.deepcopy(extra_rows)}
    # residual r = sched-on-canc-div = sched-940; causes sum 60
    base = d(sched=1000 + extra)
    add(claim, "base", SAT, base, f"940+60+{extra}={1000 + extra}")
    sat = ("base", SAT, base, "")
    for f in OUTCOMES:
        delta = 12
        pin(claim, f"term dot.{f}", sat, (f"term-{f}", UNSAT, bump(base, "dot", f, delta), f"{f}+{delta}: residual off by 12 > {5 * tol}"))
    for f in CAUSES:
        delta = int(5 * tol) + 2
        pin(claim, f"term dot.{f}", sat, (f"term-{f}", UNSAT, bump(base, "dot", f, delta),
            f"sum 60+{delta}; least allocation {60 + delta}-{5 * tol} > residual 60"))
    if tol:
        width = int(5 * tol) if 5 * tol == int(5 * tol) else None
        # edges. odd multiples of 1/2 need a half in one cause to land on a whole residual
        half = Decimal("0.5") if width is None else Decimal(0)
        on = lambda c0, r: d(sched=940 + r + extra, causes=(c0, 5, 15, 2, 13))
        top = int(60 + half + Decimal(str(5 * tol)))
        c_on = 25 + half
        c_out = c_on - Decimal("0.1")
        pin(claim, "upper tolerance edge", (f"upper-on", SAT, on(c_on, top), f"max {60 + half}+{5 * tol}={top}=residual"),
            ("upper-out", UNSAT, on(c_out, top), f"max {top}-0.1 < residual {top}"))
        add(claim, "upper-inside", SAT, on(c_on, top - 1), f"residual {top - 1} < max {top}")
        low = int(60 - half - Decimal(str(5 * tol)))
        c_lon, c_lout = 25 - half, 25 - half + Decimal("0.1")
        pin(claim, "lower tolerance edge", ("lower-on", SAT, on(c_lon, low), f"min {60 - half}-{5 * tol}={low}=residual"),
            ("lower-out", UNSAT, on(c_lout, low), f"min {low}+0.1 > residual {low}"))
        # zero clip: causes 20,0,0,0,0: min is max(0,20-tol)
        z = lambda r: d(sched=940 + r + extra, causes=(20, 0, 0, 0, 0))
        m = 20 - tol
        m_int = int(m) if m == int(m) else int(m) + 1
        pin(claim, "allocations stop at zero", ("clip-in", SAT, z(m_int), f"clipped min {m} <= {m_int} (zero causes pin the zero rule)"),
            ("clip-out", UNSAT, z(m_int - 1), f"residual {m_int - 1} < clipped min {m}; unclipped min {20 - 5 * tol} would fit"))
    else:
        pin(claim, "exact counts (no tolerance)", sat, ("half", UNSAT, bump(base, "dot", "carrier_delay", "0.5"), "60.5 != 60"))
        pin(claim, "exact counts below", sat, ("one-short", UNSAT, bump(base, "dot", "scheduled", -1), "59 != 60"))
    generic(claim, base, {"dot": OUTCOMES + CAUSES, **{t: [k for k in extra_rows[t][0] if k == "late_five_zero"] for t in extra_rows}})
    # ignored percentages
    add(claim, "pct-blank", SAT, mod(base, "dot", **{p: "" for p in PCTS}), "percentages are not used")
    return base


flights_claim("counts", 0.5)
flights_claim("wide", 1)
flights_claim("tolerance-two-flights", 2)
# zero figures: each cause is cut to [0, tol], so a residual of -1 cannot be allocated (uncut [-tol, tol] would fit)
for claim in ("wide", "tolerance-two-flights"):
    z = lambda sched: dot(sched=sched, canc=0, div=0, causes=(0,) * 5)
    pin(claim, "dot minimum zero",
        ("zero-fit", SAT, z(900), "on_time 900, all else 0: residual 0"),
        ("zero-below", UNSAT, z(899), "section 2: intervals stop at zero, sum >= 0 > residual -1"))
flights_claim("boundary-two-flights", 0, extra=10)
b = CASES["boundary-two-flights/base"][2]
pin("boundary-two-flights", "the constant 10", ("base", SAT, b, "940+60+10=1010"),
    ("no-ten", UNSAT, mod(b, "dot", scheduled=1000), "940+60+10=1010 != 1000"))


def zrow(n):
    return {"cm_zero": [{f: "0" for f in CMZERO if f != "unit"} | {"late_five_zero": str(n), "unit": "x"}]}


nz = flights_claim("counts-net-zeros", 0.5, extra=7, extra_rows=zrow(7))
pin("counts-net-zeros", "term cm_zero.late_five_zero", ("base", SAT, nz, "940+60+7=1007"),
    ("zeros-more", UNSAT, mod(nz, "cm_zero", late_five_zero=12), "940+12+[57.5,62.5]=[1009.5,1014.5], 1007 outside"))


def pct_claim(claim, per):
    """per = tolerance in flights for one cause at S=20000 (1 for 0.005 pp, 2 for 0.01 pp)."""
    def d(on=18500, pcts=("2.50", "0.50", "1.50", "0.20", "1.30"), sched=20000, **kw):
        return dot(sched=sched, on=on, canc=200, div=100, causes=(999,) * 5, pcts=pcts, **kw)
    base = d()
    add(claim, "base", SAT, base, "residual 1200 = 20000*6.00/100")
    sat = ("base", SAT, base, "")
    w = 5 * per
    for f in ["on_time", "cancelled", "diverted"]:
        pin(claim, f"term dot.{f}", sat, (f"term-{f}", UNSAT, bump(base, "dot", f, 20), f"residual 1180 < {1200 - w}"))
    pin(claim, "term dot.scheduled (total)", sat, ("term-scheduled", UNSAT, bump(base, "dot", "scheduled", 100),
        "residual 1300 vs 20100*6/100=1206"))
    for i, f in enumerate(PCTS):
        delta = Decimal("0.07") if per == 1 else Decimal("0.11")
        pin(claim, f"term dot.{f}", sat, (f"term-{f}", UNSAT, bump(base, "dot", f, delta),
            f"+{delta} pp = +{delta * 200} flights; least {1200 + delta * 200 - w} > 1200"))
    p = lambda c0: (c0, "0.50", "1.50", "0.20", "1.30")
    top, low = 1200 + w, 1200 - w
    pin(claim, "upper tolerance edge", ("upper-on", SAT, d(on=20000 - 300 - top), f"1200+{w}={top}=residual"),
        ("upper-out", UNSAT, d(on=20000 - 300 - top, pcts=p("2.499")), f"max {top}-0.2={top - 0.2} < {top}"))
    pin(claim, "upper edge one flight", ("upper-inside", SAT, d(on=20000 - 300 - top + 1), f"residual {top - 1}"),
        ("upper-over", UNSAT, d(on=20000 - 300 - top - 1), f"residual {top + 1} > {top}"))
    pin(claim, "lower tolerance edge", ("lower-on", SAT, d(on=20000 - 300 - low), f"1200-{w}={low}=residual"),
        ("lower-out", UNSAT, d(on=20000 - 300 - low + 1), f"residual {low - 1} < {low}"))
    lone = ("6.00", "0.00", "0.00", "0.00", "0.00")
    m = 1200 - per
    pin(claim, "allocations stop at zero", ("clip-in", SAT, d(pcts=lone, on=20000 - 300 - m), f"clipped min {m} (zero percentages pin the zero rule)"),
        ("clip-out", UNSAT, d(pcts=lone, on=20000 - 300 - m + 1), f"residual {m - 1} < {m}; unclipped min {1200 - w}"))
    add(claim, "counts-blank", SAT, mod(base, "dot", **{c: "" for c in CAUSES}), "the five counts are ignored")
    generic(claim, base, {"dot": OUTCOMES + PCTS})


pct_claim("percentages", 1)
pct_claim("tolerance-percentage", 2)


# ---- gap claims (section 16) ----
def gaprows(gap):
    late = 60 + gap
    return {**dot(sched=940 + late), "implied": [s(late=late, cause_sum=60, gap=gap)]}


def gap_claim(claim, gap, others):
    base = gaprows(gap)
    slug = "base"
    add(claim, slug, SAT, base, f"late {60 + gap}=60+({gap}); 940+{60 + gap}={1000 + gap}; 25+5+15+2+13=60")
    sat = (slug, SAT, base, "")
    for f in OUTCOMES:
        pin(claim, f"scheduled equation: dot.{f}", sat, (f"term-{f}", UNSAT, bump(base, "dot", f), f"only the scheduled equation fails ({f}+1)"))
    for f in CAUSES:
        pin(claim, f"cause_sum equation: dot.{f}", sat, (f"term-{f}", UNSAT, bump(base, "dot", f), "61 != cause_sum 60; other equations hold"))
    x = bump(bump(base, "implied", "late", 3), "dot", "scheduled", 3)
    pin(claim, "core equation late = cause_sum + gap", sat, ("core", UNSAT, x,
        f"late {63 + gap}, cause_sum 60, gap {gap}: {63 + gap} != {60 + gap}; other equations hold"))
    for g, why in others:
        r = gaprows(g)
        pin(claim, f"gap equation (gap={g} rejected)", sat, (f"gap{g:+d}", UNSAT, r, f"consistent rows with gap {g}; {why}"))
    generic(claim, base, {"dot": OUTCOMES + CAUSES, "implied": ["late", "cause_sum", "gap"]})
    return base


gap_claim("gap-zero", 0, [(1, "gap must be 0"), (-1, "gap must be 0")])
gap_claim("gap-1", 1, [(0, "gap must be +-1"), (2, "gap must be +-1"), (-2, "gap must be +-1")])
pin("gap-1", "second reading gap = -1", ("minus", SAT, gaprows(-1), "late 59, 940+59=999"), ("gap-2", UNSAT, gaprows(-2), "-2 is neither reading"))
gap_claim("gap-2", 2, [(0, "gap must be +-2"), (1, "gap must be +-2"), (3, "gap must be +-2"), (-1, "gap must be +-2")])
pin("gap-2", "second reading gap = -2", ("minus", SAT, gaprows(-2), "late 58, 940+58=998"), ("gap-3", UNSAT, gaprows(-3), "-3 is neither reading"))
gap_claim("gap-10-37", 20, [(0, "below 10"), (-20, "negative")])
pin("gap-10-37", "gap >= 10", ("low-on", SAT, gaprows(10), "10 is included"), ("low-out", UNSAT, gaprows(9), "9 < 10"))
pin("gap-10-37", "gap <= 37", ("high-on", SAT, gaprows(37), "37 is included"), ("high-out", UNSAT, gaprows(38), "38 > 37"))


# ---- carrier-day claims (sections 11-13) ----
def fl(row, C="0.00", D="0.00", A="-1.00", F="0.00", k=("",) * 5, div="0"):
    num = lambda v: None if v == "" else Decimal(v)
    c, d, a, f = map(num, (C, D, A, F))
    amb = (c is None or d is None or c not in (0, 1) or d not in (0, 1) or (c == 1 and d == 1)
           or (c == 0 and d == 0 and (a is None or f is None or f not in (0, 1) or ((a >= 15) != (f == 1)))))
    late = c == 0 and d == 0 and a is not None and a >= 15 and f == 1
    ks = [num(v) for v in k]
    complete = all(v is not None and v >= 0 for v in ks)
    un = a - sum(ks) if late and complete else Decimal(0)
    return dict(zip(TABLES["flight"], [str(row), C, D, A, F, *k, div, f"{un:.2f}", "1" if amb else "0"]))


def kk(*v, blank=None):
    out = [f"{x:.2f}" for x in (v + (0,) * 5)[:5]]
    if blank is not None:
        out[blank] = ""
    return tuple(out)


def late(row, A="20.00", k=("",) * 5, div="0", **kw):
    return fl(row, A=A, F=kw.pop("F", "1.00"), k=k, div=div, **kw)


def day(table, published, flights):
    return {table: [s(**published)], "flight": flights}


# day-counts
def dc(extra=(), rows=5, amb=1, canc=2, div=1):
    base = [fl(1), fl(2, C="1.00", A="", F=""), fl(3, C="1.00", A="", F=""), fl(4, D="1.00", A="", F=""),
            fl(5, C="1.00", D="1.00", A="", F="")]
    return day("day_counts", dict(rows=rows, ambiguous_outcome=amb, cancelled=canc, diverted=div), base + list(extra))


base = dc()
add("day-counts", "base", SAT, base, "5 rows; ambiguous: row 5; cancelled: rows 2,3; diverted: row 4")
sat = ("base", SAT, base, "")
for f in ["rows", "ambiguous_outcome", "cancelled", "diverted"]:
    pin("day-counts", f"equation day_counts.{f}", sat, (f"pub-{f}", UNSAT, bump(base, "day_counts", f), f"published {f} one more than the records"))
pin("day-counts", "same content at two positions counts twice", ("twice", SAT, dc([fl(6)], rows=6), "rows 1 and 6 differ only in row"),
    ("twice-once", UNSAT, dc([fl(6)], rows=5), "6 records, 5 claimed"))
# probe = sixth record; published figures say what it must be counted as
NEUTRAL, CANC, DIVD = dict(rows=6, amb=1, canc=2, div=1), dict(rows=6, amb=1, canc=3, div=1), dict(rows=6, amb=1, canc=2, div=2)
AMB = dict(rows=6, amb=2, canc=2, div=1)
ontime = fl(6)
cancel = fl(6, C="1.00", A="", F="")
divert = fl(6, D="1.00", A="", F="")
for term, probe, counts, counter, why in [
    ("cancelled: C = 1 (C=0 not counted)", ontime, NEUTRAL, cancel, "on-time record"),
    ("cancelled: C = 1 (C=2 not counted)", fl(6, C="2.00", A="", F=""), AMB, cancel, "C=2: ambiguous only"),
    ("cancelled: D = 0", fl(6, C="1.00", D="1.00", A="", F=""), AMB, cancel, "C=1,D=1: ambiguous only"),
    ("cancelled: D present", fl(6, C="1.00", D="", A="", F=""), AMB, cancel, "blank D: ambiguous, not cancelled, unit stays decided"),
    ("cancelled: D not other value", fl(6, C="1.00", D="-1.00", A="", F=""), AMB, cancel, "D=-1"),
    ("diverted: D = 1 (D=2 not counted)", fl(6, D="2.00", A="", F=""), AMB, divert, "D=2: ambiguous only"),
    ("diverted: D = 1 (D=0 not counted)", ontime, NEUTRAL, divert, "on-time record"),
    ("diverted: C = 0", fl(6, C="1.00", D="1.00", A="", F=""), AMB, divert, "C=1,D=1"),
    ("diverted: C present", fl(6, C="", D="1.00", A="", F=""), AMB, divert, "blank C with D=1 is not diverted (section 13)"),
    ("diverted: C not other value", fl(6, C="-1.00", D="1.00", A="", F=""), AMB, divert, "C=-1"),
    ("ambiguous = 1 (ambiguous=0 not counted)", ontime, NEUTRAL, fl(6, A="20.00"), "A>=15 with F=0 is the ambiguous counter-probe"),
]:
    slug = term.split(" (")[0].replace(":", "").replace(" ", "-") + "-" + "_".join(probe[k] or "blank" for k in ("cancelled", "diverted", "ambiguous"))
    pin("day-counts", term, (slug, SAT, dc([probe], **counts), f"sixth record: {why}; counts {counts}"),
        (slug + "-flip", UNSAT, dc([counter], **counts), "sixth record changed so one figure is off by one"))
generic("day-counts", base, {"day_counts": ["rows", "ambiguous_outcome", "cancelled", "diverted"]})

# the late-record conditions, used by day-late, day-late-causes and day-zero: (term, field changes that break it)
NOT_LATE = [
    ("cancelled = 0 (C=1)", dict(C="1.00")), ("cancelled = 0 (C=-1)", dict(C="-1.00")), ("cancelled present", dict(C="")),
    ("diverted = 0 (D=1)", dict(D="1.00")), ("diverted = 0 (D=-1)", dict(D="-1.00")), ("diverted present", dict(D="")),
    ("arr_delay >= 15", dict(A="14.99")), ("arr_delay present", dict(A="")),
    ("arr_del15 = 1 (F=0)", dict(F="0.00")), ("arr_del15 = 1 (F=2)", dict(F="2.00")), ("arr_del15 present", dict(F="")),
]


def slugify(text):
    return "".join(ch if ch.isalnum() else "-" for ch in text.replace(">=", "ge").replace("=", "is")).strip("-")


# day-late
def dl(extra=(), n=2, code9=1):
    base = [late(1, A="15.00"), late(2, A="30.00", div="9"), fl(3)]
    return day("day_late", dict(late_arrivals=n, late_code_9=code9), base + list(extra))


base = dl()
add("day-late", "base", SAT, base, "late: rows 1 (A=15 exactly), 2; code 9: row 2")
sat = ("base", SAT, base, "")
for f in ["late_arrivals", "late_code_9"]:
    pin("day-late", f"equation day_late.{f}", sat, (f"pub-{f}", UNSAT, bump(base, "day_late", f), "published one more"))
passing = ("probe-late", UNSAT, dl([late(4, div="9")]), "probe is late with code 9: 3 and 2, claimed 2 and 1")
for term, change in NOT_LATE:
    pin("day-late", term, ("no-" + slugify(term), SAT, dl([late(4, div="9", **change)]), f"probe with code 9 fails '{term}': stays 2 and 1"), passing)
pin("day-late", "late_code_9: landings = 9 (3 rejected)", ("landings-3", SAT, dl([late(4, div="3")], n=3), "late, not code 9: 3 and 1"),
    ("landings-9", UNSAT, dl([late(4, div="9")], n=3), "code 9 becomes 2"))
pin("day-late", "late_code_9: landings = 9 (10 rejected)", ("landings-10", SAT, dl([late(4, div="10")], n=3), "10 is not 9"),
    ("landings-9", UNSAT, dl([late(4, div="9")], n=3), ""))
pin("day-late", "late_code_9: landings present", ("landings-blank", SAT, dl([late(4, div="")], n=3), "blank landings: late, not code 9"),
    ("landings-9", UNSAT, dl([late(4, div="9")], n=3), ""))
generic("day-late", base, {"day_late": ["late_arrivals", "late_code_9"]})


# day-late-causes
def dlc(extra=(), missing=1, cons=2):
    base = [late(1, A="30.00", k=kk(30)), late(2, A="40.00", k=kk(10, 10, 10, 5, 5)), late(3, A="25.00"),
            late(4, A="50.00", k=kk(10)), fl(5)]
    return day("day_late_causes", dict(late_missing_any_cause=missing, late_cause_conserving=cons), base + list(extra))


base = dlc()
add("day-late-causes", "base", SAT, base, "late 4; missing: row 3 (1+3 present=4); conserving: rows 1,2 (row 4 has 40.00 left)")
sat = ("base", SAT, base, "")
pin("day-late-causes", "equation missing + complete-present = late", sat,
    ("pub-missing", UNSAT, bump(base, "day_late_causes", "late_missing_any_cause"), "2+3 != 4"))
pin("day-late-causes", "equation late_cause_conserving", sat,
    ("pub-conserving", UNSAT, bump(base, "day_late_causes", "late_cause_conserving"), "3 != 2"))
pin("day-late-causes", "conserving: unattributed = 0 (positive)", sat,
    ("unattr-zero", UNSAT, mod(base, "flight", 3, carrierdelay="50.00", unattributed_minutes="0.00"), "row 4 now conserving: 3 != 2"))
pin("day-late-causes", "conserving: unattributed = 0 (negative)",
    ("unattr-negative", SAT, dlc([late(6, A="20.00", k=kk(30))]), "complete, unattributed -10.00: not conserving"),
    ("unattr-exact", UNSAT, dlc([late(6, A="20.00", k=kk(20))]), "unattributed 0.00: conserving 3 != 2"))
for i, f in enumerate(K):
    # negative cause: present (so not missing), not complete (so unattributed 0.00 but not conserving)
    neg = [35 if i == 0 else 0, 35 if i != 0 else 0, 0, 0, 0]
    neg = [0, 0, 0, 0, 0]
    neg[i], neg[(i + 1) % 5] = -5, 25
    good = list(neg)
    good[i], good[(i + 1) % 5] = 0, 20
    pin("day-late-causes", f"conserving: {f} >= 0",
        (f"negative-{f}", SAT, dlc([late(6, k=kk(*neg))]), "negative cause: record is present but not complete; counts stay 1 and 2"),
        (f"nonneg-{f}", UNSAT, dlc([late(6, k=kk(*good))]), "same record complete and conserving: 3 != 2"))
    pin("day-late-causes", f"{f} present",
        (f"blank-{f}", SAT, dlc([late(6, k=kk(20, blank=i) if i else kk(0, 20, blank=0))], missing=2), "probe is missing one cause: 2+3=5, conserving 2"),
        (f"filled-{f}", UNSAT, dlc([late(6, k=kk(20) if i else kk(0, 20))], missing=2), "probe complete: 2+4 != 5"))
# a probe pair with all causes blank and with all causes present, so a condition dropped from either side shows
for term, change in NOT_LATE:
    A = change.get("A", "20.00")
    k = kk(float(A)) if A else kk(20)
    extra = [late(6, **change), late(7, k=k, **change)]
    counter = [late(6), late(7, k=kk(20))]
    pin("day-late-causes", term, ("no-" + slugify(term), SAT, dlc(extra), f"one blank-cause and one full-cause probe fail '{term}': stays 1 and 2"),
        ("probe-late", UNSAT, dlc(counter), "both probes late: missing 2, conserving 3"))
generic("day-late-causes", base, {"day_late_causes": ["late_missing_any_cause", "late_cause_conserving"]})


# day-zero
def dz(extra=(), zeros=2, code9=1, minutes="115.00"):
    base = [late(1, A="30.00", k=kk()), late(2, A="45.00", k=kk(), div="9"), late(3, A="20.00", k=kk(20)),
            late(4, A="50.00", k=kk(10)), fl(5)]
    return day("day_zero", dict(late_five_zero=zeros, late_five_zero_code_9=code9, five_zero_arrival_delay_minutes=minutes), base + list(extra))


base = dz()
add("day-zero", "base", SAT, base, "five zeros: rows 1,2; code 9: row 2; minutes 30+45+0+40=115 over ALL records")
sat = ("base", SAT, base, "")
for f, by in [("late_five_zero", 1), ("late_five_zero_code_9", 1), ("five_zero_arrival_delay_minutes", "0.01")]:
    pin("day-zero", f"equation day_zero.{f} (exact)", sat, (f"pub-{f}", UNSAT, bump(base, "day_zero", f, by), f"published +{by}"))
pin("day-zero", "minutes summed over all records, not only five-zero ones", sat,
    ("zeros-only-sum", UNSAT, mod(base, "day_zero", five_zero_arrival_delay_minutes="75.00"), "75 = rows 1,2 only; all records give 115"))
pin("day-zero", "minutes include negative unattributed",
    ("negative-in-sum", SAT, dz([late(6, A="20.00", k=kk(30))], minutes="105.00"), "115-10=105"),
    ("negative-left-out", UNSAT, dz([late(6, A="20.00", k=kk(30))]), "115 claimed, sum is 105"))
for i, f in enumerate(K):
    only = lambda v, j=i: kk(*[v if n == j else 0 for n in range(5)])
    pin("day-zero", f"{f} <= 0",
        (f"positive-{f}", SAT, dz([late(6, k=only(20), div="9")]), "one cause 20 = A: unattributed 0, not five zeros; 2,1,115"),
        (f"zero-{f}", UNSAT, dz([late(6, k=only(0), div="9")]), "five zeros: 3,2,135"))
    pin("day-zero", f"{f} >= 0",
        (f"negative-{f}", SAT, dz([late(6, k=only(-5), div="9")]), "negative cause: not complete, unattributed 0.00; 2,1,115"),
        (f"zero-{f}", UNSAT, dz([late(6, k=only(0), div="9")]), "3,2,135"))
    pin("day-zero", f"{f} present",
        (f"blank-{f}", SAT, dz([late(6, k=kk(blank=i), div="9")]), "blank cause: not five zeros; 2,1,115"),
        (f"zero-{f}", UNSAT, dz([late(6, k=only(0), div="9")]), "3,2,135"))
for term, change in NOT_LATE:
    pin("day-zero", term, ("no-" + slugify(term), SAT, dz([late(6, k=kk(), div="9", **change)]), f"five-zero code-9 probe fails '{term}': 2,1,115"),
        ("probe-late", UNSAT, dz([late(6, k=kk(), div="9")]), "3,2,135"))
for div, label in [("3", "3"), ("10", "10"), ("", "blank")]:
    pin("day-zero", f"code 9: landings = 9 and present ({label})",
        (f"landings-{label}", SAT, dz([late(6, k=kk(), div=div)], zeros=3, minutes="135.00"), "3 five zeros, code 9 stays 1"),
        ("landings-9", UNSAT, dz([late(6, k=kk(), div="9")], zeros=3, minutes="135.00"), "code 9 becomes 2"))
generic("day-zero", base, {"day_zero": ["late_five_zero", "late_five_zero_code_9", "five_zero_arrival_delay_minutes"]})


# ---- carrier-month claims (section 14) ----
def dmonth(carrier, month, causes=(25, 5, 15, 2, 13), **kw):
    row = dot(causes=causes, **kw)["dot"][0]
    return {"carrier": carrier, "month": month, **row}


COUNT_F = ["rows", "ambiguous_outcome", "cancelled", "diverted"]
cmc = {"cm_counts": [s(rows=22, ambiguous_outcome=3, cancelled=7, diverted=11)],
       "days_counts": [s(rows=10, ambiguous_outcome=1, cancelled=3, diverted=5), s(rows=12, ambiguous_outcome=2, cancelled=4, diverted=6)]}
add("cm-counts", "base", SAT, cmc, "10+12=22, 1+2=3, 3+4=7, 5+6=11")
for f in COUNT_F:
    pin("cm-counts", f"equation {f}: published", ("base", SAT, cmc, ""), (f"pub-{f}", UNSAT, bump(cmc, "cm_counts", f), "published +1"))
    pin("cm-counts", f"equation {f}: sum over every day", ("base", SAT, cmc, ""), (f"day-{f}", UNSAT, bump(cmc, "days_counts", f, 1, 1), "second day +1"))
generic("cm-counts", cmc, {"cm_counts": COUNT_F})


def cml(carrier, month, **override):
    """days: late 4+5=9, code9 1+2=3, missing 1+1=2, conserving 3+4=7."""
    win = month in WINDOW
    pub = dict(late_arrivals=9, late_code_9=3, late_missing_any_cause=2, late_cause_conserving=7,
               wn_window_late=9 if carrier == "WN" and win else 0, other_window_late=9 if carrier != "WN" and win else 0,
               f9_missing=2 if carrier == "F9" else 0, oo_code9=3 if carrier == "OO" else 0)
    pub.update(override)
    return {"cm_late": [s(**pub)], "dotrows": [dmonth(carrier, month)],
            "days_late": [s(late_arrivals=4, late_code_9=1), s(late_arrivals=5, late_code_9=2)],
            "days_late_causes": [s(late_missing_any_cause=1, late_cause_conserving=3), s(late_missing_any_cause=1, late_cause_conserving=4)]}


def cmz(carrier, month, **override):
    """days: five-zero 2+3=5, code9 1+1=2, minutes 75.50+40.25=115.75."""
    win, wn = month in WINDOW, carrier == "WN"
    pub = dict(late_five_zero=5, late_five_zero_code_9=2, five_zero_arrival_delay_minutes="115.75",
               wn_window_zero=5 if wn and win else 0, other_window_zero=5 if not wn and win else 0,
               sep_oct_2025_zero=5 if month in ("2025-09", "2025-10") else 0, wn_zero=5 if wn else 0,
               oo_zero_code9=2 if carrier == "OO" else 0)
    pub.update(override)
    return {"cm_zero": [s(**pub)], "dotrows": [dmonth(carrier, month)],
            "days_zero": [s(late_five_zero=2, late_five_zero_code_9=1, five_zero_arrival_delay_minutes="75.50"),
                          s(late_five_zero=3, late_five_zero_code_9=1, five_zero_arrival_delay_minutes="40.25")]}


for claim, make, table, direct, subs, record in [
    ("cm-late", cml, "cm_late", CMLATE[1:5], SUB_LATE, ["days_late", "days_late_causes"]),
    ("cm-zero", cmz, "cm_zero", CMZERO[1:4], SUB_ZERO, ["days_zero"]),
]:
    base = make("WN", "2026-05")
    add(claim, "base", SAT, base, "WN 2026-05: two days summed; zero subset columns pin the zero rule")
    sat = ("base", SAT, base, "")
    for f in direct:
        t = next(r for r in record if f in base[r][0])
        pin(claim, f"equation {f}: published", sat, (f"pub-{f}", UNSAT, bump(base, table, f), "published +1"))
        pin(claim, f"equation {f}: sum over every day", sat, (f"day-{f}", UNSAT, bump(base, t, f, 1, 1), "second day +1"))
    # sweeps: every carrier code and every month of the window of section 1 (pins each listed code)
    sweeps = [(c, "2026-05") for c in CARRIERS] + [(c, "2025-09") for c in CARRIERS]
    sweeps += [(c, m) for c in ("WN", "OO", "F9") for m in MONTHS]
    for c, m in sorted(set(sweeps)):
        add(claim, f"sweep-{c}-{m}", SAT, make(c, m), f"{c} {m}: subset columns per section 14 (zeros pin the zero rule)")
    # each subset: membership in and out, both published the same way
    def flip(term, column, inside, outside, value):
        ci, mi = inside
        co, mo = outside
        pin(claim, term, (f"{column}-in-{ci}-{mi}", SAT, make(ci, mi), f"{column}={value} for {ci} {mi}"),
            (f"{column}-claimed-out-{co}-{mo}", UNSAT, make(co, mo, **{column: value}), f"{co} {mo} is outside the subset: {column} must be 0, claimed {value}"))
        pin(claim, term + " (dropped when inside)", (f"{column}-in-{ci}-{mi}", SAT, make(ci, mi), ""),
            (f"{column}-zero-in-{ci}-{mi}", UNSAT, make(ci, mi, **{column: 0}), f"{column} must be {value}, claimed 0"))
    if claim == "cm-late":
        flip("wn_window_late: carrier WN", "wn_window_late", ("WN", "2026-05"), ("AA", "2026-05"), 9)
        flip("wn_window_late: window from 2026-03", "wn_window_late", ("WN", "2026-03"), ("WN", "2026-02"), 9)
        flip("wn_window_late: window through 2026-10", "wn_window_late", ("WN", "2026-10"), ("WN", "2025-10"), 9)
        flip("other_window_late: carrier not WN", "other_window_late", ("AA", "2026-05"), ("WN", "2026-05"), 9)
        flip("other_window_late: window", "other_window_late", ("AA", "2026-03"), ("AA", "2026-02"), 9)
        flip("f9_missing: carrier F9", "f9_missing", ("F9", "2023-11"), ("AA", "2023-11"), 2)
        flip("oo_code9: carrier OO", "oo_code9", ("OO", "2023-11"), ("AA", "2023-11"), 3)
    else:
        flip("wn_window_zero: carrier WN", "wn_window_zero", ("WN", "2026-05"), ("AA", "2026-05"), 5)
        flip("wn_window_zero: window", "wn_window_zero", ("WN", "2026-03"), ("WN", "2026-02"), 5)
        flip("other_window_zero: carrier not WN", "other_window_zero", ("AA", "2026-05"), ("WN", "2026-05"), 5)
        flip("other_window_zero: window", "other_window_zero", ("AA", "2026-03"), ("AA", "2026-02"), 5)
        flip("sep_oct_2025_zero: 2025-09 in, 2025-08 out", "sep_oct_2025_zero", ("AA", "2025-09"), ("AA", "2025-08"), 5)
        flip("sep_oct_2025_zero: 2025-10 in, 2025-11 out", "sep_oct_2025_zero", ("WN", "2025-10"), ("WN", "2025-11"), 5)
        flip("wn_zero: carrier WN, all months", "wn_zero", ("WN", "2023-11"), ("AA", "2023-11"), 5)
        flip("oo_zero_code9: carrier OO", "oo_zero_code9", ("OO", "2023-11"), ("AA", "2023-11"), 2)
    pin(claim, "needs a dotrows row", sat, ("no-dotrows", UNAV, {**base, "dotrows": []}, "section 14: UNAVAILABLE"))
    pin(claim, "carrier listed in section 9", sat, ("bad-carrier", UNK, mod(base, "dotrows", carrier="ZZ"), "section 14: UNKNOWN"))
    for m in ("2023-10", "2026-11"):
        pin(claim, f"month inside 2023-11..2026-10 ({m})", sat, (f"month-{m}", UNK, mod(base, "dotrows", month=m), "section 14: UNKNOWN"))
    generic(claim, base, {table: direct + subs})
    PENDING.append((claim, "two-dotrows", "UNKNOWN", "UNSAT", {**base, "dotrows": base["dotrows"] * 2}, "section 14 says exactly one dotrows row; no verdict for two"))
    for t in record:
        f = [x for x in TABLES[t] if x != "unit"][0]
        PENDING.append((claim, f"blank-some-{t}", "UNKNOWN", "UNAVAILABLE", mod(base, t, 1, **{f: ""}), "open point C"))
        PENDING.append((claim, f"no-records-{t}", "UNAVAILABLE", "UNKNOWN", {**base, t: []}, "no day rows at all"))
PENDING.append(("cm-counts", "blank-some", "UNKNOWN", "UNAVAILABLE", mod(cmc, "days_counts", 1, rows=""), "open point C"))
PENDING.append(("cm-counts", "blank-all", "UNAVAILABLE", "UNKNOWN", mod(mod(cmc, "days_counts", 0, rows=""), "days_counts", 1, rows=""), "blank in every row"))
PENDING.append(("cm-counts", "no-records", "UNAVAILABLE", "UNKNOWN", {**cmc, "days_counts": []}, "no day rows at all"))


# ---- cross-source, table3, single carrier-month claims ----
def simple(claim, base, note, changes, needed):
    """changes: (term, [(table, field, delta), ...], why) each making only that equation fail."""
    add(claim, "base", SAT, base, note)
    for term, deltas, why in changes:
        rows = base
        for table, field, delta in deltas:
            rows = bump(rows, table, field, delta)
        pin(claim, term, ("base", SAT, base, note), (slugify(term), UNSAT, rows, why))
    generic(claim, base, needed)


for claim, cf, df in [("rows-match", "rows", "scheduled"), ("cancelled-match", "cancelled", "cancelled"), ("diverted-match", "diverted", "diverted")]:
    base = {**dot(), "cm_counts": [s(rows=1000, ambiguous_outcome=4, cancelled=30, diverted=10)]}
    simple(claim, base, f"cm_counts.{cf} = dot.{df}", [
        (f"term cm_counts.{cf}", [("cm_counts", cf, 1)], "claimed +1"),
        (f"term dot.{df}", [("dot", df, -1)], "printed -1")], {"cm_counts": [cf], "dot": [df]})

t3 = {"case": [s(late=67, cause_sum=60, gap=7, zeros=5, gap_less_z=2)], "implied": [s(late=67, cause_sum=60, gap=7)],
      "cm_zero": [s(late_five_zero=5)]}
simple("table3", t3, "67=67, 60=60, 7=7, 5=5, 7=5+2", [
    ("case.late = implied.late", [("case", "late", 1)], "68 != 67"),
    ("case.cause_sum = implied.cause_sum", [("case", "cause_sum", 1)], "61 != 60"),
    ("case.gap = implied.gap", [("implied", "gap", 1)], "7 != 8; case.gap = zeros+gap_less_z still holds"),
    ("case.zeros = cm_zero.late_five_zero", [("cm_zero", "late_five_zero", 1)], "5 != 6"),
    ("case.gap = zeros + gap_less_z", [("case", "gap_less_z", 1)], "7 != 5+3"),
], {"case": ["late", "cause_sum", "gap", "zeros", "gap_less_z"], "implied": ["late", "cause_sum", "gap"], "cm_zero": ["late_five_zero"]})

yx = {"case": [s(ambiguous=13)], "cm_counts": [s(ambiguous_outcome=13)]}
simple("case-yx", yx, "13=13", [("case.ambiguous = cm_counts.ambiguous_outcome", [("case", "ambiguous", 1)], "14 != 13")],
       {"case": ["ambiguous"], "cm_counts": ["ambiguous_outcome"]})

jb = {**dot(), "case": [s(scheduled=1000, on_time=900, cancelled=30, diverted=10, late=60)], "cm_late": [s(late_arrivals=60)]}
simple("case-jetblue", jb, "900+30+10+60=1000; cm late 60", [
    *[(f"case.{f} = dot.{f}", [("case", f, 1)], "case figure +1") for f in OUTCOMES],
    ("dot.scheduled = outcomes + case.late", [("dot", "scheduled", 1), ("case", "scheduled", 1)], "900+30+10+60 != 1001"),
    ("case.late = cm_late.late_arrivals", [("cm_late", "late_arrivals", 1)], "60 != 61"),
], {"case": OUTCOMES + ["late"], "dot": OUTCOMES, "cm_late": ["late_arrivals"]})

t4 = {**dot(pcts=("2.50", "0.50", "1.50", "0.20", "1.30"))}
t4["case"] = [{**{f: t4["dot"][0][f] for f in CAUSES + PCTS}, "cause_sum": "60", "pct_sum": "6.00"}]
simple("case-table4", t4, "counts 25+5+15+2+13=60; pct 2.50+0.50+1.50+0.20+1.30=6.00", [
    *[(f"case.{f} = dot.{f}", [("case", f, "0.01" if f in PCTS else 1)], "case figure differs") for f in CAUSES + PCTS],
    ("cause_sum = five counts", [("case", "cause_sum", 1)], "61 != 60"),
    ("pct_sum = five percentages", [("case", "pct_sum", "0.01")], "6.01 != 6.00"),
], {"case": CAUSES + PCTS + ["cause_sum", "pct_sum"], "dot": CAUSES + PCTS})

dlt = {**dot(), "case": [s(scheduled=1000, late=60, bts_rows=990, bts_late=65, rows_diff=10, late_diff=-5)],
       "cm_counts": [s(rows=990)], "cm_late": [s(late_arrivals=65)]}
simple("case-delta", dlt, "1000=900+30+10+60; 1000=990+10; 60=65-5", [
    ("case.scheduled = dot.scheduled", [("case", "scheduled", 1), ("case", "rows_diff", 1)], "1001 != 1000; 1001=990+11 holds"),
    ("dot.scheduled = outcomes + case.late", [("dot", "on_time", 1)], "901+30+10+60 != 1000"),
    ("case.bts_rows = cm_counts.rows", [("cm_counts", "rows", 1)], "990 != 991"),
    ("case.bts_late = cm_late.late_arrivals", [("cm_late", "late_arrivals", 1)], "65 != 66"),
    ("case.scheduled = bts_rows + rows_diff", [("case", "rows_diff", 1)], "1000 != 990+11"),
    ("case.late = bts_late + late_diff", [("case", "late_diff", 1)], "60 != 65-4"),
], {"case": ["scheduled", "late", "bts_rows", "bts_late", "rows_diff", "late_diff"], "dot": OUTCOMES, "cm_counts": ["rows"], "cm_late": ["late_arrivals"]})


def sw(sched=20000, on=18500, late=1220, late_pct="6.100000", shortfall=15, pct_sum="6.00", upper="6.025", centre=1200):
    r = dot(sched=sched, on=on, canc=200, div=80, causes=(999,) * 5, pcts=("2.50", "0.50", "1.50", "0.20", "1.30"))
    r["case"] = [s(scheduled=sched, on_time=on, cancelled=200, diverted=80, late=late, late_pct=late_pct, pct_sum=pct_sum,
                   pct_upper=upper, pct_centre=centre, shortfall=shortfall)]
    return r


swn = ["scheduled", "on_time", "cancelled", "diverted", "late", "late_pct", "pct_sum", "pct_upper", "pct_centre", "shortfall"]
simple("case-southwest", sw(), "18500+200+80+1220=20000; 6.100000*200=1220; upper 6.025*200=1205, +15=1220; centre 1200", [
    *[(f"case.{f} = dot.{f}", [("case", f, 1)], "case figure +1") for f in OUTCOMES],
    ("dot.scheduled = outcomes + case.late", [("dot", "on_time", 1), ("case", "on_time", 1)], "18501+200+80+1220 != 20000"),
    ("case.pct_sum = five percentages", [("case", "pct_sum", "0.01"), ("case", "pct_upper", "0.01"), ("case", "shortfall", -2)], "6.01 != 6.00; upper 6.035=6.01+0.025, 1207+13=1220"),
    ("case.pct_upper = pct_sum + 0.025", [("case", "pct_upper", "0.01"), ("case", "shortfall", -2)], "6.035 != 6.025"),
    ("case.pct_centre = sum S*pct/100", [("case", "pct_centre", 1)], "1201 != 1200"),
    ("case.late = S*upper/100 + shortfall", [("case", "shortfall", 1)], "1205+16 != 1220"),
    ("case.late = late_pct*S/100", [("case", "late_pct", "0.000001")], "6.1000005..6.1000015 times 200 = 1220.0001..1220.0003"),
], {"case": swn, "dot": OUTCOMES + PCTS})
# 6 decimals, half a unit: S=200000000, late=12200001 -> true pct 6.1000005, exactly between two printed values
edge = lambda p: sw(sched=200000000, on=200000000 - 280 - 12200001, late=12200001, late_pct=p, shortfall=12200001 - 12050000, centre=12000000)
pin("case-southwest", "late_pct allowance upper end", ("edge-low-print", SAT, edge("6.100000"), "6.100000+0.0000005 = 12200001/2000000: touching counts"),
    ("edge-two-below", UNSAT, edge("6.099999"), "6.099999+0.0000005 < 6.1000005"))
pin("case-southwest", "late_pct allowance lower end", ("edge-high-print", SAT, edge("6.100001"), "6.100001-0.0000005 = 6.1000005"),
    ("edge-two-above", UNSAT, edge("6.100002"), "6.1000015 > 6.1000005"))

rg = lambda carrier="498", low="499", high="501": {**dot(sched=20000, on=18000, causes=(carrier, 5, 15, 2, 13), pcts=("2.50", "0.50", "1.50", "0.20", "1.30")),
                                                 "case": [s(range_low=low, range_high=high)]}
simple("case-range", rg(), "S*2.50/100=500, S*0.005/100=1: low 499, high 501; 499 >= 498.5", [
    ("range_low + half = S*pct/100", [("case", "range_low", "0.5")], "499.5+1 != 500"),
    ("range_high = S*pct/100 + half", [("case", "range_high", "0.5")], "501.5 != 501"),
], {"case": ["range_low", "range_high"], "dot": ["scheduled", "carrier_delay", "carrier_delay_pct"]})
pin("case-range", "range_low >= carrier_delay + 1/2", ("on-half", SAT, rg("498.5"), "499 >= 499"), ("over-half", UNSAT, rg("498.6"), "499 < 499.1"))

sb = {**dot(), "case": [s(substitute=20, new_gap=5)]}
# 900+30+10 + weather 5 + nas 15 + security 2 + late aircraft 13 + 20 + 5 = 1000
simple("case-substitute", sb, "940+5+15+2+13+20+5=1000 (carrier 25 left out)", [
    *[(f"term dot.{f}", [("dot", f, 1)], "+1 on one side") for f in OUTCOMES + CAUSES[1:]],
    ("term case.substitute", [("case", "substitute", 1)], "1001"), ("term case.new_gap", [("case", "new_gap", 1)], "1001"),
], {"case": ["substitute", "new_gap"], "dot": OUTCOMES + CAUSES[1:]})
pin("case-substitute", "printed carrier_delay left out", ("carrier-blank", SAT, mod(sb, "dot", carrier_delay=""), "not needed"),
    ("carrier-included", UNSAT, bump(sb, "case", "substitute", -25), "940+35+(-5)+5=975; would be 1000 only with carrier 25 added"))


# ---- year and study claims (sections 20-23) ----
N = 503


def members(table, special=100):
    """503 claimed carrier-month rows: column j holds j+1, the last row j+1+special+j."""
    fields = TABLES[table][1:]
    return [{f: str(j + 1 + (special + j if i == N - 1 else 0)) for j, f in enumerate(fields)} for i in range(N)]


def totals(rows, fields):
    return {f: str(sum(Decimal(r[f]) for r in rows)) for f in fields}


def study(claim, pub_table, record_table, fields):
    rows = members(record_table)
    base = {pub_table: [totals(rows, fields)], record_table: rows}
    add(claim, "base", SAT, base, f"503 rows; column j is 503*(j+1)+100+j: {base[pub_table][0]}")
    for f in fields:
        pin(claim, f"equation {f}", ("base", SAT, base, ""), (f"pub-{f}", UNSAT, bump(base, pub_table, f), "published +1"))
        pin(claim, f"{f}: sum reaches row 503", ("base", SAT, base, ""), (f"row-{f}", UNSAT, bump(base, record_table, f, 1, N - 1), "row 503 +1"))
    generic(claim, base, {pub_table: fields})
    PENDING.append((claim, "502-rows", "UNKNOWN", "UNSAT", {pub_table: [totals(rows[:-1], fields)], record_table: rows[:-1]}, "section 22 says 503 rows; no verdict for another count"))
    PENDING.append((claim, "blank-one-row", "UNKNOWN", "UNAVAILABLE", mod(base, record_table, 0, **{fields[0]: ""}), "open point C"))


study("study-counts", "study_counts", "cms_counts", TABLES["study_counts"])
study("study-late", "study_late", "cms_late", TABLES["study_late"])
study("study-zero", "study_zero", "cms_zero", TABLES["study_zero"])

subl, subz = members("cms_late"), members("cms_zero")
sbase = {"subsets": [{**totals(subl, SUB_LATE), **totals(subz, SUB_ZERO)}], "cms_late": subl, "cms_zero": subz}
add("subsets", "base", SAT, sbase, f"503 rows each; {sbase['subsets'][0]}")
for f in SUB_LATE + SUB_ZERO:
    pin("subsets", f"equation {f}", ("base", SAT, sbase, ""), (f"pub-{f}", UNSAT, bump(sbase, "subsets", f), "published +1"))
generic("subsets", sbase, {"subsets": SUB_LATE + SUB_ZERO})
for t, rows, cols in [("cms_late", subl, SUB_LATE), ("cms_zero", subz, SUB_ZERO)]:
    PENDING.append(("subsets", f"502-rows-{t}", "", "", {**sbase, t: rows[:-1], "subsets": [{**sbase["subsets"][0], **totals(rows[:-1], cols)}]}, "503 rows; the sums still agree"))


def dsum(rows, f):
    return sum(Decimal(r[f]) for r in rows)


two = [dmonth("AA", "2025-01"), dmonth("DL", "2025-02", sched=500, on=450, canc=10, div=5, causes=(10, 3, 12, 1, 6))]
# row 1: late 60, causes 60. row 2: late 35, causes 32.
ds = {"dot_total": [s(rows=2, scheduled=1500, on_time=1350, cancelled=40, diverted=15, late=95, cause_sum=92, gap=3)], "dotrows": two}
simple("dot-study", ds, "1500-1350-40-15=95; causes 60+32=92; 95=92+3", [
    *[(f"equation dot_total.{f}", [("dot_total", f, 1)], "published +1") for f in ["rows", "scheduled", "on_time", "cancelled", "diverted"]],
    ("sum scheduled = outcomes + late", [("dot_total", "late", 1), ("dot_total", "gap", 1)], "96: 1405+96 != 1500; 96=92+4 holds"),
    ("cause_sum = five column sums", [("dot_total", "cause_sum", 1), ("dot_total", "gap", -1)], "93 != 92; 95=93+2 holds"),
    ("late = cause_sum + gap", [("dot_total", "gap", 1)], "95 != 92+4"),
], {"dot_total": TABLES["dot_total"]})
for f in CAUSES:
    pin("dot-study", f"cause column dotrows.{f}", ("base", SAT, ds, ""), (f"column-{f}", UNSAT, bump(ds, "dotrows", f, 1, 1), "column sum 93 != 92"))


def per(months=2, n_cms=2, extra_dot=(), **pub):
    p = dict(carrier_months=months, rows=1500, dot_late=95, late_arrivals=93)
    p.update(pub)
    counts = [s(rows=1000, ambiguous_outcome=1, cancelled=30, diverted=10), s(rows=500, ambiguous_outcome=0, cancelled=10, diverted=5)]
    lates = [{f: "0" for f in CMLATE[1:]} | {"late_arrivals": str(v)} for v in (59, 34)]
    zero_c = [{f: "0" for f in COUNTS[1:]}]
    zero_l = [{f: "0" for f in CMLATE[1:]}]
    return {"period": [s(**p)], "dotrows": two + list(extra_dot), "cms_counts": counts + zero_c * (n_cms - 2), "cms_late": lates + zero_l * (n_cms - 2)}


pb = per()
simple("period", pb, "2 dotrows; 1500-1405=95; rows 1000+500; late 59+34=93", [
    ("sum scheduled = outcomes + dot_late", [("period", "dot_late", 1)], "96 != 95"),
    ("period.rows = sum cms_counts.rows", [("period", "rows", 1)], "1501 != 1500"),
    ("period.late_arrivals = sum cms_late", [("period", "late_arrivals", 1)], "94 != 93"),
], {"period": TABLES["period"]})
pin("period", "equation carrier_months", ("base", SAT, pb, ""),
    ("claimed-three", UNSAT, per(months=3, n_cms=3), "3 claimed, cms hold 3 rows (third all zero), dotrows hold 2"))
flat = dmonth("UA", "2025-03", sched=50, on=50, canc=0, div=0, causes=(0, 0, 0, 0, 0))
pin("period", "carrier_months = count(dotrows) alone", ("base", SAT, pb, ""),
    ("extra-dotrow", UNSAT, per(extra_dot=[flat]), "3 dotrows, claimed 2; the extra row adds 0 to every other figure"))
for t in ("cms_counts", "cms_late"):
    PENDING.append(("period", f"cms-extra-row-{t}", "", "", {**pb, t: per(n_cms=3)[t]}, "period.carrier_months rows needed; all sums unchanged"))


BIG = [10, -10, 37, -20, 12, -11, 15]
SMALL = [0, 9, -9, 1, -2]


def shared(rows, pct, excluded=None, n=N):
    excluded = rows if excluded is None else excluded
    gaps = [BIG[i % 7] for i in range(excluded)] + [SMALL[i % 5] for i in range(N - excluded)]
    return {"share": [s(excluded_rows=rows, excluded_pct=pct)], "study_implied": [s(gap=g) for g in gaps],
            "dotrows": [dmonth(CARRIERS[i % 15], MONTHS[(i // 15) % 36]) for i in range(n)]}


es = shared(7, "1.39")
add("excluded-share", "base", SAT, es, "7 gaps with |gap|>=10 (10,-10,37,-20,12,-11,15); 7/503*100=1.3917, within 1.39+-0.005")
esat = ("base", SAT, es, "")
pin("excluded-share", "excluded_rows = count of study_implied with |gap|>=10", esat,
    ("claimed-eight", UNSAT, shared(8, "1.59", excluded=7), "8/503*100=1.5905 agrees with 1.59, but only 7 rows qualify"))
pin("excluded-share", "equation excluded_pct", esat, ("pct-off", UNSAT, mod(es, "share", excluded_pct="1.40"), "1.40-0.005=1.395 > 1.3917"))
# rows 0, 1 hold +10 and -10; rows 8, 9 hold +9 and -9
for term, i, g in [("gap >= 10 counts 10", 0, 9), ("gap <= -10 counts -10", 1, -9), ("9 is not counted", 8, 10), ("-9 is not counted", 9, -10)]:
    pin("excluded-share", term, esat, (f"gap-row{i}-is-{g}", UNSAT, mod(es, "study_implied", i, gap=g), f"count becomes {6 if i < 7 else 8}, claimed 7"))
pin("excluded-share", "allowance half a unit (true value below print)", ("edge-low-in", SAT, shared(197, "39.17"), "197/503*100=39.165010 >= 39.165"),
    ("edge-low-out", UNSAT, shared(197, "39.16"), "39.165010 > 39.165"))
pin("excluded-share", "allowance half a unit (true value above print)", ("edge-high-in", SAT, shared(306, "60.83"), "306/503*100=60.834990 <= 60.835"),
    ("edge-high-out", UNSAT, shared(306, "60.84"), "60.834990 < 60.835"))
for n in (502, 504):
    PENDING.append(("excluded-share", f"{n}-rows-dotrows", "", "", shared(7, "1.39", n=n), f"7/{n}*100 still rounds to 1.39"))
si = es["study_implied"]
for n, rows in [(502, si[:-1]), (504, si + si[-1:])]:
    PENDING.append(("excluded-share", f"{n}-rows-study_implied", "", "", {**es, "study_implied": rows}, "count of qualifying rows still 7"))
for t in ("study_implied", "dotrows"):
    PENDING.append(("excluded-share", f"no-records-{t}", "", "", {**es, t: []}, "no rows"))
PENDING.append(("excluded-share", "blank-some-gap", "", "", mod(es, "study_implied", 502, gap=""), "blank gap"))
PENDING.append(("excluded-share", "blank-every-gap", "", "", {**es, "study_implied": [s(gap="")] * N}, "blank gap in every row is still UNKNOWN"))
pin("excluded-share", "study_implied.gap whole", esat, ("frac-gap", UNK, mod(es, "study_implied", 8, gap="9.5"), "not whole"))
generic("excluded-share", es, {"share": ["excluded_rows", "excluded_pct"]})

dd = dot(pcts=("2.50", "0.50", "1.50", "0.20", "1.30"))
dd["dotrows"] = [{"carrier": "AA", "month": "2025-01", **dd["dot"][0]}]
add("dotrows-dot", "base", SAT, dd, "one dotrows row equal to dot in all 14 figures")
dsat = ("base", SAT, dd, "")
for f in DOT:
    by = "0.01" if f in PCTS else 1
    pin("dotrows-dot", f"equation {f}: dotrows side", dsat, (f"row-{f}", UNSAT, bump(dd, "dotrows", f, by), f"dotrows {f} +{by}"))
    pin("dotrows-dot", f"equation {f}: dot side", dsat, (f"dot-{f}", UNSAT, bump(dd, "dot", f, by), f"dot {f} +{by}"))
    pin("dotrows-dot", f"presence dotrows.{f}", dsat, (f"blank-dotrows-{f}", UNAV, mod(dd, "dotrows", **{f: ""}), "blank in every row read (section 27)"))
for f in ("carrier", "month"):
    for v, label in [("ZZ", "unlisted"), ("", "blank")]:
        rows = mod(dd, "dotrows", **{f: v})
        pin("dotrows-dot", f"{f} not tested ({label})", (f"{f}-{label}", SAT, rows, "section 25: text not tested"),
            (f"{f}-{label}-off", UNSAT, bump(rows, "dotrows", "nas"), "nas +1"))
zero = {"carrier": "AA", "month": "2025-01", **{f: "0.00" if f in PCTS else "0" for f in DOT}}
PENDING.append(("dotrows-dot", "two-dotrows", "", "", {**dd, "dotrows": dd["dotrows"] + [zero]}, "second row all zero (pins the count rule): sums still agree"))
PENDING.append(("dotrows-dot", "no-records-dotrows", "", "", {**dd, "dotrows": []}, "no rows"))
pin("dotrows-dot", "dotrows minimum zero", dsat, ("negative-dotrows", UNK, mod(dd, "dotrows", nas="-1"), "below stated minimum"))
generic("dotrows-dot", dd, {"dot": DOT})


def wnrows(gap=255, variant=None):
    rows = []
    gaps = dict(zip(WINDOW, [1, 2, 4, 8, 16, 32, 64, 128]))
    for m in MONTHS:  # 36 WN rows: window gaps above, 1000 each outside
        rows.append(dmonth("WN", m, sched=1000 + gaps.get(m, 1000)))
    for c in CARRIERS:
        if c != "WN":
            rows.append(dmonth(c, "2026-05", sched=1500))
    i = 0
    while len(rows) < N:
        rows.append(dmonth("AA", MONTHS[i % 36]))
        i += 1
    return {"wn_gaps": [s(gap_sum=gap)], "dotrows": rows}


wb = wnrows()
widx = MONTHS.index("2026-05")
add("southwest-gap-sum", "base", SAT, wb, "WN window gaps 1+2+4+8+16+32+64+128=255; WN outside window 1000 each and other carriers 500 each are excluded")
wsat = ("base", SAT, wb, "")
pin("southwest-gap-sum", "equation gap_sum", wsat, ("pub", UNSAT, wnrows(256), "256 != 255"))
pin("southwest-gap-sum", "filter carrier WN", wsat, ("all-carriers", UNSAT, wnrows(255 + 14 * 500), "would fit only if the 14 others were included"))
pin("southwest-gap-sum", "filter window months", wsat, ("all-months", UNSAT, wnrows(255 + 28 * 1000), "would fit only if 28 other WN months were included"))
for m, g in zip(WINDOW, [1, 2, 4, 8, 16, 32, 64, 128]):
    pin("southwest-gap-sum", f"window includes {m}", wsat, (f"without-{m}", UNSAT, wnrows(255 - g), f"fits only without {m}"))
for f in OUTCOMES + CAUSES:
    pin("southwest-gap-sum", f"term dotrows.{f}", wsat, (f"term-{f}", UNSAT, bump(wb, "dotrows", f, 1, widx), "one WN 2026-05 figure +1"))
generic("southwest-gap-sum", wb, {"wn_gaps": ["gap_sum"]})
PENDING.append(("southwest-gap-sum", "502-rows", "UNKNOWN", "SAT", {**wb, "dotrows": wb["dotrows"][:-1]}, "last row is outside the subset; section 23 says 503 rows"))
PENDING.append(("dot-study", "blank-one-row", "UNKNOWN", "UNAVAILABLE", mod(ds, "dotrows", 1, nas=""), "open point C"))
PENDING.append(("period", "blank-one-row", "UNKNOWN", "UNAVAILABLE", mod(pb, "dotrows", 1, on_time=""), "open point C"))
for claim in ("day-counts", "day-late", "day-late-causes", "day-zero"):
    PENDING.append((claim, "no-flight-rows", "UNAVAILABLE", "UNKNOWN", {**CASES[f"{claim}/base"][2], "flight": []}, "section 13 units always have a record; verdict without one not stated"))


# ---- section 19: an empty cell that only decides counting leaves the record out ----
extra = fl(6)
pin("day-counts", "ambiguous present", ("blank-ambiguous", SAT, dc([{**extra, "ambiguous": ""}], rows=6), "6 rows; ambiguous counts row 5 only: 1"),
    ("ambiguous-one", UNSAT, dc([{**extra, "ambiguous": "1"}], rows=6), "rows 5 and 6: 2, claimed 1"))
extra = late(6, k=kk(20))
pin("day-late-causes", "unattributed_minutes present",
    ("blank-unattributed", SAT, dlc([{**extra, "unattributed_minutes": ""}]), "late 5 = missing 1 + present 4; conserving rows 1,2 only: 2"),
    ("zero-unattributed", UNSAT, dlc([extra]), "conserving rows 1,2,6: 3, claimed 2"))
r = mod(CASES["gap-zero/base"][2], "implied", gap=1)
pin("gap-zero", "gap = 0 alone (late = cause_sum holds)", ("base", SAT, CASES["gap-zero/base"][2], ""),
    ("gap-field-only", UNSAT, r, "940+60=1000; cause_sum 60 = late 60; gap 1 != 0"))

# ---- section 27: day-zero sums unattributed_minutes, so a blank one is not left out ----
zb = CASES["day-zero/base"][2]
blank_all = copy.deepcopy(zb)
for r in blank_all["flight"]:
    r["unattributed_minutes"] = ""
for slug, verdict, rows in [("blank-one-unattributed", UNK, mod(zb, "flight", 4, unattributed_minutes="")), ("blank-all-unattributed", UNAV, blank_all)]:
    pin("day-zero", f"section 27: {slug}", ("base", SAT, zb, ""), (slug, verdict, rows, "section 27"))

# ---- section 27: rows missing, extra or blank ----
for claim, slug, _, _, rows, why in PENDING:
    verdict = UNAV if slug.startswith(("no-records", "no-flight", "blank-all")) else UNK
    pin(claim, f"section 27: {slug}", ("base", SAT, CASES[f"{claim}/base"][2], ""), (slug, verdict, rows, f"section 27: {why}"))


# ---- materialise rows: every field, unit names ----
def full(rows, unit):
    out = {}
    for table, items in rows.items():
        filled = []
        for i, item in enumerate(items):
            row = {f: item.get(f, "") for f in TABLES[table]}
            assert not set(item) - set(TABLES[table]), (table, set(item) - set(TABLES[table]))
            if "unit" in row:
                many = table.startswith("days_") or table.startswith("cms_") or table in ("dotrows", "study_implied")
                row["unit"] = f"{unit}/m{i:03d}" if many and table != "dotrows" else unit
                if table == "dotrows" and len(items) > 1:
                    row["unit"] = f"{unit}/m{i:03d}"
            filled.append(row)
        out[table] = filled
    return out


# ---- joins: tested_by (manual sections 10 and 20: the copies are the same rows) ----
def jrow(unit, table, values):
    return {f: (unit if f == "unit" else str(values.get(f, "0"))) for f in TABLES[table]}


def join(name, member_claim, copy_table, pub_table, total_claim, total_unit, member_units, build, total_rows):
    """build(i, value) -> (member rows without its claimed row, claimed values, true values)."""
    for kind, expected in [("same", "accepted"), ("copy-differs", "not accepted (join_mismatch)"), ("member-wrong", "not accepted (join_contradicted)")]:
        mem, copies = [], []
        for i, u in enumerate(member_units):
            support, claimed = build(i)
            wrong = i == len(member_units) - 1
            key = [f for f in TABLES[pub_table] if f != "unit"][0]
            altered = {**claimed, key: int(claimed[key]) + 1}
            pub = altered if wrong and kind == "member-wrong" else claimed
            mem.append({"unit_ref": u, "claim": member_claim, "verdict": UNSAT if wrong and kind == "member-wrong" else SAT,
                        "rows": {pub_table: [jrow(u, pub_table, pub)], **support}})
            copies.append(jrow(u, copy_table, altered if wrong and kind != "same" else claimed))
        JOINS.append({"name": f"{name}/{kind}", "total_claim": total_claim, "total_unit": total_unit, "copy_table": copy_table,
                      "total_verdict": SAT, "expected": expected, "members": mem,
                      "total_rows": {**total_rows(copies), copy_table: copies}})


def flight_full(rows):
    return [{f: r.get(f, "") for f in TABLES["flight"]} for r in rows]


def month_total(total, copy_table, copies):
    """cm-counts, cm-late or cm-zero of YX 2025-09 over the two copies; no subset but sep_oct_2025 applies."""
    unit = "audit/2025/2025-09/YX"
    table = total.replace("-", "_")
    row = {f: "0" for f in TABLES[table]} | totals(copies, [f for f in TABLES[copy_table] if f != "unit"]) | {"unit": unit}
    other = {}
    if total == "cm-late":
        t, src = ("days_late_causes", dlc) if copy_table == "days_late" else ("days_late", dl)
        rows = [jrow(f"{unit}/2025-09-{d:02d}", t, src()["day_" + t[5:]][0]) for d in (1, 2)]
        row |= totals(rows, [f for f in TABLES[t] if f != "unit"])
        other[t] = rows
    if total == "cm-zero":
        row["sep_oct_2025_zero"] = row["late_five_zero"]
    if total != "cm-counts":
        other["dotrows"] = [{"unit": unit, **dmonth("YX", "2025-09")}]
    return {table: [row], **other}


for tag, claim, pub, copy_table, rows_of, fields in [
    ("day-counts", "day-counts", "day_counts", "days_counts", dc, ["rows", "ambiguous_outcome", "cancelled", "diverted"]),
    ("day-late", "day-late", "day_late", "days_late", dl, ["late_arrivals", "late_code_9"]),
    ("day-late-causes", "day-late-causes", "day_late_causes", "days_late_causes", dlc, ["late_missing_any_cause", "late_cause_conserving"]),
    ("day-zero", "day-zero", "day_zero", "days_zero", dz, ["late_five_zero", "late_five_zero_code_9", "five_zero_arrival_delay_minutes"]),
]:
    r = rows_of()
    total = {"day-counts": "cm-counts", "day-late": "cm-late", "day-late-causes": "cm-late", "day-zero": "cm-zero"}[tag]
    join(f"day-to-month/{tag}", claim, copy_table, pub, total, "audit/2025/2025-09/YX",
         [f"audit/2025/2025-09/YX/2025-09-{d:02d}" for d in (1, 2)],
         lambda i, r=r, pub=pub: ({"flight": flight_full(r["flight"])}, r[pub][0]),
         lambda copies, total=total, copy_table=copy_table: month_total(total, copy_table, copies))


def upper_total(kind, copies):
    """The total unit's other rows, so that the total itself is SAT on the copies."""
    if kind == "cm-zero":
        return {"study_zero": [totals(copies, TABLES["study_zero"])]}
    # period: two carrier-months; the table not under test carries its own clean rows
    counts = copies if kind == "cm-counts" else per()["cms_counts"]
    lates = copies if kind == "cm-late" else per()["cms_late"]
    return {"period": [s(carrier_months=2, rows=dsum(counts, "rows"), dot_late=95, late_arrivals=dsum(lates, "late_arrivals"))],
            "dotrows": [{"unit": u, **r} for u, r in zip(year_units, two)],
            **{t: [{"unit": u, **{k: v for k, v in r.items() if k != "unit"}} for u, r in zip(year_units, rows)]
               for t, rows in [("cms_late", lates) if kind == "cm-counts" else ("cms_counts", counts)]}}


def cm_member(kind, i, carrier, month, unit):
    rows = full({"cm-counts": cmc, "cm-late": cml(carrier, month), "cm-zero": cmz(carrier, month)}[kind], unit)
    pub = {"cm-counts": "cm_counts", "cm-late": "cm_late", "cm-zero": "cm_zero"}[kind]
    claimed = rows.pop(pub)[0]
    claimed.pop("unit")
    return rows, claimed


year_units = ["audit/2025/2025-01/AA", "audit/2025/2025-02/DL"]
study_units = [f"audit/{m[:4]}/{m}/{c}" for m in MONTHS for c in CARRIERS][:N]
for kind, pub, copy_table, total in [("cm-counts", "cm_counts", "cms_counts", "period"), ("cm-late", "cm_late", "cms_late", "period"),
                                     ("cm-zero", "cm_zero", "cms_zero", "study-zero")]:
    units = year_units if total == "period" else study_units
    level, total_unit = ("month-to-year", "audit/2025") if total == "period" else ("month-to-study", "audit")
    join(f"{level}/{kind}", kind, copy_table, pub, total, total_unit, units,
         lambda i, kind=kind, units=units: cm_member(kind, i, units[i].split("/")[3], units[i].split("/")[2], units[i]),
         lambda copies, kind=kind: upper_total(kind, copies))


# ---- write ----
def dump(path, obj):
    path.write_text(json.dumps(obj, indent=1, sort_keys=False) + "\n")


def long_csv(units):
    out = io.StringIO()
    w = csv.writer(out, lineterminator="\n")
    w.writerow(["unit_ref", "table", "row", "field", "value"])
    for unit, rows in units:
        for table, items in rows.items():
            for i, row in enumerate(items, 1):
                for f, v in row.items():
                    w.writerow([unit, table, i, f, v])
    return out.getvalue()


claims = sorted({c for c, *_ in CASES.values()})
golden, expected, golden_rows = [], {}, {}
for claim in claims:
    chosen = {}
    for name, (c, verdict, rows, note) in CASES.items():
        # the SAT base, and the first UNSAT: the worked example's contradicting case
        if c == claim and verdict in (SAT, UNSAT) and verdict not in chosen and (verdict == UNSAT or name == f"{claim}/base"):
            chosen[verdict] = (name, rows, note)
    units = []
    for verdict, (name, rows, note) in chosen.items():
        unit = f"golden/{claim}/{verdict.lower()}"
        units.append((unit, verdict, full(rows, unit), name, note))
    for unit, verdict, rows, name, note in units:
        golden.append((unit, rows))
        expected.setdefault(claim, {})[unit] = verdict
        golden_rows.setdefault(claim, {})[unit] = name

text = long_csv(golden)
(HERE / "golden.csv").write_text(text)
dump(HERE / "expected.json", expected)
dump(HERE / "golden.json", golden_rows)

# controls: every case, in the NegativeControl shape
controls, notes = [], {}
for name, (claim, verdict, rows, note) in CASES.items():
    unit = f"ctl/{name}"
    controls.append({"name": name, "claim_id": claim, "unit_ref": unit, "expected": verdict,
                     "rows": {t: [{"ref": f"{t}{i}", "values": v} for i, v in enumerate(items, 1)] for t, items in full(rows, unit).items()}})
    notes[name] = note
(HERE / "controls.json").write_text("[\n" + ",\n".join(json.dumps(c, separators=(",", ":")) for c in controls) + "\n]\n")
dump(HERE / "notes.json", notes)
(HERE / "controls.py").write_text('''"""Negative controls, as bettong.regression.NegativeControl (docs/API.md). Data in controls.json."""

import json
from pathlib import Path

from bettong.regression import NegativeControl
from bettong.solver import Verdict

CONTROLS = [
    NegativeControl(c["name"], c["claim_id"], c["unit_ref"], c["rows"], Verdict[c["expected"]])
    for c in json.loads(Path(__file__).with_name("controls.json").read_text())
]
''')
(HERE / "joins.json").write_text(json.dumps(JOINS, separators=(",", ":")) + "\n")
open_lines = ["# Open cases", "", "None. Manual section 27 decides the 27 earlier entries and the ones added since; each is a control.", "",
              "| claim | case | verdict |", "| --- | --- | --- |"]
open_lines += [f"| {c} | {n} | {CASES[f'{c}/{n}'][1]} |" for c, n, *_ in PENDING]
(HERE / "OPEN.md").write_text("\n".join(open_lines) + "\n")
(HERE / "pending.json").write_text("[]\n")

cov = ["# Coverage", "",
       f"{len(CASES)} controls, {len(golden)} golden units, {len(JOINS)} join cases, 0 open cases.",
       "Verdicts come from `documents/manual.md` and hand arithmetic (`notes.json`). No checker or reader was run, so nothing here",
       "is shown to pass, and the claim that a deletion flips a pair is by design, not by a mutation run.", "",
       "## Independence", "",
       "The author printed the equations, filters and radii of `contract.json` while looking for the case format. That is more",
       "than the task allowed. Expected verdicts were taken from the manual, but the choice of probes (for example the lower",
       "bounds C=-1 and D=-1) was informed by the contract.",
       "The worked example was later rewritten by an independent author, after manual sections 25-27, and states rules",
       "(as reported by the operator; the author of these cases has not read it).",
       "Section 27 says it states what the contract does, so cases resting on it are not an independent check of the contract.",
       "", "## Not pinned", "",
       "- The derivations of `ambiguous` and `unattributed_minutes` (sections 11, 12): claims read the derived fields, so only a reader check can test them.",
       "- Out-of-definition values of `ambiguous` and `unattributed_minutes`: derived fields, not probed.",
       "- Blank-in-some and blank-in-all (section 27): one summed field per record table, not every field.",
       "- Population rules: which units a claim covers (sections 6, 20; ROWS section 6). A golden unit name carries no population.",
       "- A text that is not a number in a record table: the manual states no verdict (readers stop on it).",
       "- Published whole and minimum conditions are pinned for the first whole field of each table only; minimum zero on one dot field per claim.",
       "- Month codes of the subset filters are swept for WN, OO and F9, carrier codes for 2026-05 and 2025-09. Not every carrier with every month.",
       "- Carrier lists of `southwest-gap-sum`: one row per carrier is present, but no case drops one code at a time.",
       "- Joins: `joins.json` is not a Bettong format. The join is a gate over a run, not a verdict; it needs a harness that does not exist here. Each case checks one link (the total's other record tables have no members). Study level is built for `cms_zero` only.",
       "", "## Claim by term or condition", "",
       "Names are controls in `controls.json`, without the claim prefix.", "",
       "| claim | term or condition | case A | case B |", "| --- | --- | --- | --- |"]
for claim, term, a, va, b_, vb in sorted(PINS, key=lambda p: p[0]):
    cov.append(f"| {claim} | {term} | {a.split('/', 1)[1]} ({va}) | {b_.split('/', 1)[1]} ({vb}) |")
(HERE / "COVERAGE.md").write_text("\n".join(cov) + "\n")

# syntax and schema check of our own files only
for f in ["controls.json", "expected.json", "golden.json", "notes.json", "joins.json", "pending.json"]:
    json.loads((HERE / f).read_text())
for c in json.loads((HERE / "controls.json").read_text()):
    assert set(c) == {"name", "claim_id", "unit_ref", "rows", "expected"}
    assert c["expected"] in (SAT, UNSAT, UNK, UNAV)
    for t, items in c["rows"].items():
        assert all(set(r) == {"ref", "values"} and list(r["values"]) == TABLES[t] for r in items)
import re
sheet = (HERE.parent / "EXAMPLE_SHEET.md").read_text()
ids = set(re.findall(r"^\| `([a-z0-9-]+)` \| `", sheet.split("## Claims")[1], re.M))
assert ids == set(claims), ids ^ set(claims)
for c in ids:
    assert set(expected[c].values()) == {SAT, UNSAT}, c
for t, fields in re.findall(r"^- `(\w+)`: (.*)$", sheet, re.M):
    assert sorted(re.findall(r"`(\w+)`", fields)) == sorted(TABLES[t]), t
for j in JOINS:
    for t, rows in j["total_rows"].items():
        assert all(set(TABLES[t]) <= set(r) for r in rows if "unit" in TABLES[t]), (j["name"], t)
by = {}
for _, v, _, _ in CASES.values():
    by[v] = by.get(v, 0) + 1
print("claims", len(ids), "controls", len(CASES), by, "golden", len(golden), "pairs", len(PINS), "joins", len(JOINS), "section27", len(PENDING))
