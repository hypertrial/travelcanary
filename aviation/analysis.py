"""Separate reported claims, eligible flight reconstructions and exploratory comparisons."""

import json
from fractions import Fraction as F

import duckdb

from .archive import CAUSES, FIELDS
from .flights import CAUSES as FLIGHT_CAUSES
from .verify import late


def reliability(row, peers):
    n = row["scheduled"]
    if not n:
        return {"status": "UNKNOWN", "reason": "Empty denominator"}
    results = {}
    claims = row.get("reliability", {})
    for key, sign in (("on_time", -1), ("cancelled", 1)):
        rate = F(row[key], n)
        rates = [F(o[key], o["scheduled"]) for o in peers if o["scheduled"]]
        ahead = sum(sign * f < sign * rate for f in rates)
        tied = rates.count(rate)
        pct = F(row[key + "_pct"])
        check = abs(100 * rate - pct) <= F(1, 200)
        result = {
            "ratio": str(rate),
            "rankRange": [1 + ahead, ahead + tied],
            "published7A": str(row[key + "_pct"]),
            "within7ABand": check,
        }
        if claims and claims.get(key + "_source_status", "AVAILABLE") == "AVAILABLE":
            result["publishedRank"] = claims[key + "_rank"]
            result["rankFits"] = 1 + ahead <= claims[key + "_rank"] <= ahead + tied
            result["withinHeadlineBand"] = abs(100 * rate - F(claims[key + "_pct"])) <= F(1, 20)
        if key == "on_time" and late(row) > 0:
            plus = F(row[key] + 1, n)
            result["oneMoreOnTimeWouldPass"] = [
                o["carrier"] for o in peers if o["scheduled"] and rate < F(o[key], o["scheduled"]) < plus
            ]
        results[key] = result
    flags = [v for d in results.values() for v in d.values() if isinstance(v, bool)]
    missing = [
        claims.get(k + "_source_status", "AVAILABLE" if claims else "UNAVAILABLE")
        for k in ("on_time", "cancelled")
    ]
    complete = "UNKNOWN" if "UNKNOWN" in missing else "UNAVAILABLE" if "UNAVAILABLE" in missing else "SAT"
    return {
        "status": "UNSAT" if not all(flags) else complete,
        "tables": "1A, 6A, 7A" if complete == "SAT" else "7A only, ranks recomputed from supplied rows",
        "metrics": results,
    }


def reconcile(row, observations):
    if observations is None:
        return {"status": "UNAVAILABLE", "reason": "No validated matching flight archive"}
    raw = observations.get(row["carrier"])
    if not raw:
        return {"status": "UNKNOWN", "reason": "Operating carrier absent"}
    # Include only normalized, aggregated public evidence.
    summary = {k: v for k, v in raw.items() if k not in {"airport_allocations", "flagged"}}
    mismatches = [k for k in FIELDS if raw[k] != row[k]]
    summary["populationDifferences"] = mismatches
    if mismatches or raw["unknown"]:
        return {**summary, "status": "UNKNOWN", "reason": "Population mismatch or incomplete classification"}
    failed = any(check["fail"] for check in raw["checks"].values())
    incomplete = any(check["unknown"] for check in raw["checks"].values())
    summary["flightIdentities"] = "UNSAT" if failed else "UNKNOWN" if incomplete else "SAT"
    values = [F(raw["allocation"][k]) for k in FLIGHT_CAUSES]
    summary["completeCaseCount"] = str(sum(values))
    summary["completeCaseFitsCarrierRounding"] = all(
        abs(x - row[k]) <= F(1, 2) for x, k in zip(values, CAUSES, strict=True)
    )
    if raw["allocation_incomplete"] or raw["checks"].get("arrival_classification", {}).get("fail"):
        return {
            **summary,
            "status": "UNKNOWN",
            "reason": "Flight checks incomplete or contradictory. Attribution comparison withheld.",
        }
    if sum(values) != late(row):
        return {**summary, "status": "UNKNOWN", "reason": "Allocation does not cover the implied population"}
    summary["fitsCarrierRounding"] = all(
        abs(x - row[k]) <= F(1, 2) for x, k in zip(values, CAUSES, strict=True)
    )
    for level in ("flight", "airport"):
        d = raw["allocation_" + level + "_rounded"]
        summary["fits_" + level + "_half_up"] = all(
            d[x] == row[y] for x, y in zip(FLIGHT_CAUSES, CAUSES, strict=True)
        )
    summary["status"] = "SAT" if summary["fitsCarrierRounding"] else "UNSAT"
    return summary


def study(rows):
    """Matched within-month controls; a descriptive comparison without causal attribution."""
    if not rows:
        return {"series": [], "periods": []}
    with duckdb.connect(":memory:", config={"threads": 1, "memory_limit": "128MB"}) as db:
        db.execute("create table measurements(m varchar,c varchar,g integer,l integer,v varchar,s varchar)")
        db.executemany(
            "insert into measurements values(?,?,?,?,?,?)",
            [
                (r["month"], r["carrier"], r["gap"], r["impliedLate"], r["checks"]["counts"], r["source"])
                for r in rows
            ],
        )
        data = db.execute("""
          select m, s, max(g) filter (where c='SOUTHWEST AIRLINES'),
                 max(l) filter (where c='SOUTHWEST AIRLINES'),
                 count(*) filter (where c!='SOUTHWEST AIRLINES'),
                 max(abs(g)) filter (where c!='SOUTHWEST AIRLINES'),
                 count(*) filter (where c!='SOUTHWEST AIRLINES' and v='UNSAT')
          from measurements where v in ('SAT','UNSAT') group by m,s order by m
        """).fetchall()
        series = [
            dict(
                zip(
                    [
                        "month",
                        "source",
                        "southwestGap",
                        "southwestLate",
                        "controls",
                        "largestControlAbsGap",
                        "controlContradictions",
                    ],
                    row,
                    strict=True,
                )
            )
            for row in data
        ]
        periods = []
        for name, start, end in [
            ("pre-discovery", "2023-01", "2026-01"),
            ("early discovery", "2026-01", "2026-03"),
            ("observed transition", "2026-03", "2026-11"),
            ("prospective", "2026-11", "2100-01"),
        ]:
            group = [r for r in series if start <= r["month"] < end and r["southwestGap"] is not None]
            denom = sum(r["southwestLate"] for r in group)
            diff = sum(r["southwestGap"] for r in group)
            periods.append(
                {
                    "period": name,
                    "observedMonths": len(group),
                    "gap": diff if group else None,
                    "late": denom if group else None,
                    "ratio": str(F(diff, denom)) if denom else None,
                }
            )
        return {
            "series": series,
            "periods": periods,
            "limits": "Matched airline months. No causal inference. Later reports may revise earlier figures.",
        }


def changes(editions, carrier):
    versions = []
    for edition in editions:
        record = next((r for r in json.loads(edition["normalized"]) if r["carrier"] == carrier), None)
        versions.append({"sha256": edition["sha"], "observed": edition["received"], "values": record})
    return versions
