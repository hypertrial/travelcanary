"""Private, retrospective corroboration checks. No independent labels are issued."""

import sqlite3
import subprocess
from collections import Counter, defaultdict
from datetime import datetime

import z3

from scripts.alaska_registry import get_record, releases, snapshot_metadata, verified
from scripts.alaska_study import save, table
from scripts.mainland_release import load, require
from scripts.rotation_alaska import read


def address_check(addresses, certificates, screened):
    codes = {}
    for row in addresses:
        tail = "N" + row["reg"]
        pair = (row["hex"].lower(), row["serial"])
        require(
            int(row["oct"], 8) == int(row["hex"], 16) and codes.setdefault(tail, pair) == pair,
            "conflicting Mode S code",
        )
    dates = {"N" + r["reg"]: r for r in certificates}
    require(len(dates) == len(certificates) and dates.keys() == codes.keys(), "missing certificate")
    require(len({x[0] for x in codes.values()}) == len(codes), "reused address")
    repeats = [
        {(r["tracked"], r["icao"]) for r in screened if r["day"] == d and r["label"] == label}
        for d, label in [("21", "old"), ("22", "new")]
    ]
    require(repeats[0] & repeats[1] == {(k, v[0]) for k, v in codes.items()}, "adjacent evidence differs")
    output = []
    for tail, (code, serial) in sorted(codes.items()):
        c = dates[tail]
        require(c["serial"] == serial, "serial mismatch")
        start, end = [
            datetime.strptime(c[field], "%m/%d/%Y").date().isoformat() for field in ("issue", "expiry")
        ]
        rows = [r for r in screened if r["tracked"] == tail]
        output.append(
            dict(
                tail=tail,
                icao=code,
                serial=serial,
                issue=start,
                expiry=end,
                spans_dates=start <= "2026-04-21" and end >= "2026-04-22",
                observations=len(rows),
                mismatches=sum(r["icao"] != code for r in rows),
                url=c["url"],
            )
        )
    return output


def schedule(rows):
    bydate = defaultdict(list)
    for r in rows:
        bydate[r["date"]].append(r)
    result = []
    for day, group in sorted(bydate.items()):
        tails = {r["tail"] for r in group}
        out = sorted(r["flight"] for r in group if (r["origin"], r["destination"]) == ("HNL", "OGG"))
        back = sorted(r["flight"] for r in group if (r["origin"], r["destination"]) == ("OGG", "HNL"))
        result.append(
            dict(
                date=day,
                tails=" ".join(sorted(tails)),
                outbound=" ".join(out),
                inbound=" ".join(back),
                legs=len(group),
                fits=len(tails) == 1
                and len(group) == 6
                and len(out) == len(set(out)) == len(back) == len(set(back)) == 3,
            )
        )
    return result


def cuts(rows):
    result = []
    for field in ("route", "tracked"):
        groups = defaultdict(list)
        for r in rows:
            if r["label"] in ("new", "old"):
                groups[r[field]].append(r)
        for key, rs in sorted(groups.items()):
            old = [int(r["day"]) for r in rs if r["label"] == "old"]
            new = [int(r["day"]) for r in rs if r["label"] == "new"]
            lo, hi = max(old, default=0) + 1, min(new, default=31)
            feasible = [d for d in range(1, 32) if all(t < d for t in old) and all(t >= d for t in new)]
            require(feasible == list(range(lo, hi + 1)), "date enumeration")
            result.append(
                dict(
                    group=field,
                    key=key,
                    old=len(old),
                    new=len(new),
                    first=lo,
                    last=hi,
                    possible=len(feasible),
                )
            )
    return result


def checks(data, db, out, boundary):
    v = data / "alaska-v4"
    screened = read(boundary / "screened.csv")
    addresses = address_check(load(v / "faa/addresses.json"), load(v / "faa/certificates.json"), screened)
    table(out / "addresses.csv", addresses)
    alternatives = cuts(screened)
    table(out / "alternatives.csv", alternatives)
    db.row_factory = sqlite3.Row
    sql = """FROM records WHERE carrier='AS' AND cohort='interisland' AND eligible=1 AND class='AS' AND date>='2026-04-22'"""
    rows = list(db.execute("SELECT * " + sql + " ORDER BY date,flight"))
    days = schedule(rows)
    require(
        len(rows) == sum(r["legs"] for r in days) and len({r["leg_id"] for r in rows}) == len(rows),
        "leg counts",
    )
    actual = [
        tuple(r)
        for r in db.execute(
            "SELECT date,count(*),count(distinct tail),count(distinct case when origin='HNL' and destination='OGG' then flight end),count(distinct case when origin='OGG' and destination='HNL' then flight end) "
            + sql
            + " GROUP BY date ORDER BY date"
        )
    ]
    require(
        [(r["date"], r["legs"], r["fits"]) for r in days]
        == [(d, n, (n, t, a, b) == (6, 1, 3, 3)) for d, n, t, a, b in actual],
        "schedule disagreement",
    )
    table(out / "schedule.csv", days)
    src = data / "alaska-v2/sources"
    catalog = releases(src)
    registry = []
    tails = sorted({r["tail"] for r in rows})
    snapshots = {
        "2026-10-03": "cf0aad2420cbc2bfe9c982f2ce6907bafc44127e1dc53622d956ffd481918ccf",
        "2026-10-04": "0200f37a2b4e9d6026552d47a2ab12bea6dff599d817bb2c9d5e3ef00cf33327",
    }
    for day, expected in snapshots.items():
        path = src / f"aircraft-{day}.db"
        require(
            path.resolve() == path and catalog[day]["sha256"] == expected and verified(path, catalog[day]),
            "registry hash",
        )
        with sqlite3.connect(path.as_uri() + "?mode=ro&immutable=1", uri=True) as con:
            snapshot_metadata(con, day)
            require(con.execute("select count(*) from master").fetchone()[0] >= 250000, "small registry")
            for tail in tails:
                rec = get_record(con, tail) or {}
                registry.append(
                    dict(
                        snapshot=day,
                        sha256=expected,
                        tail=tail,
                        mfr=rec.get("manufacturer"),
                        model=rec.get("model"),
                    )
                )
    table(out / "october-registry.csv", registry)
    leads = []
    for r in load(v / "context/leads.json"):
        candidates = list(
            db.execute(
                "select leg_id,tail from records where date=:date and flight=:flight and origin=:origin and destination=:destination and carrier='AS'",
                r,
            )
        )
        leads.append(
            dict(
                **r,
                matches=len(candidates),
                reported=candidates[0]["tail"] if len(candidates) == 1 else "",
                status="description only, independence unknown",
            )
        )
    table(out / "leads.csv", leads)
    # Negative control and timing sensitivity. Keep the two eras and unmatched observations explicit.
    contrasts = []
    for k in range(15, 30):
        day = f"2026-04-{k:02}"
        for r in db.execute(
            """SELECT cohort,carrier='AS' alaska,date>=? later,count(*) n,sum(class='HA') ha
        FROM records WHERE eligible=1 AND date BETWEEN '2026-04-01' AND '2026-04-30'
        GROUP BY 1,2,3 ORDER BY 1,2,3""",
            (day,),
        ):
            contrasts.append(dict(cut=day, **dict(r)))
    table(out / "placebos.csv", contrasts)
    result = dict(
        days=len(days),
        legs=len(rows),
        first=days[0]["date"],
        last=days[-1]["date"],
        fits=sum(r["fits"] for r in days),
        tails=len(tails),
        models=Counter(r["model"] or "missing" for r in registry),
        addresses=len(addresses),
        spans=sum(r["spans_dates"] for r in addresses),
        observations=sum(r["observations"] for r in addresses),
        mismatches=sum(r["mismatches"] for r in addresses),
        cuts={
            f: dict(
                Counter(
                    "impossible" if not r["possible"] else "unique" if r["possible"] == 1 else "multiple"
                    for r in alternatives
                    if r["group"] == f
                )
            )
            for f in ("route", "tracked")
        },
    )
    certify(out, days, alternatives)
    return result


def certify(out, days, alternatives):
    # Independent finite solver over interval intersections for a shared switch.
    d = z3.Int("cut")
    s = z3.Solver()
    s.add(d >= 1, d <= 31)
    for r in alternatives:
        s.add(r["first"] <= d, d <= r["last"])
    possible = []
    for i in range(1, 32):
        status = s.check(d == i)
        require(status in (z3.sat, z3.unsat), "unknown")
        if status == z3.sat:
            possible.append(i)
    save(out / "solver.json", dict(shared=possible, z3=z3.get_version_string()))
    counts = [r["legs"] for r in days]
    bounds = [(r["first"], r["last"]) for r in alternatives]
    src = out / "Observed.lean"
    src.write_text(f"""import Lean
def counts : List Nat := {counts}
def bounds : List (Nat × Nat) := {bounds}
theorem sum_of_legs : counts.sum = {sum(counts)} := by decide
def allowed (d : Nat) := bounds.all (fun p => decide (p.1 ≤ d ∧ d ≤ p.2))
theorem observed_shared : ((List.range 31).map Nat.succ).filter allowed = {possible} := by
  set_option maxRecDepth 10000 in
    set_option maxHeartbeats 2000000 in
      decide +kernel
#print axioms sum_of_legs
#print axioms observed_shared
""")
    with (out / "lean.log").open("x") as f:
        subprocess.run(["lean", str(src)], stdout=f, stderr=subprocess.STDOUT, check=True)
