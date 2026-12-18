import random
from copy import deepcopy

import pytest

from aviation import analysis, verify
from aviation.archive import CAUSES
from aviation.flights import CAUSES as FLIGHT_CAUSES


def row():
    r = {
        "month": "2026-01",
        "carrier": "EXAMPLE AIR",
        "page": 1,
        "scheduled": 100,
        "on_time": 90,
        "cancelled": 0,
        "diverted": 0,
        "on_time_pct": "90.00",
        "cancelled_pct": "0.00",
        "diverted_pct": "0.00",
    }
    for cause in CAUSES:
        r[cause] = 2
        r[cause + "_pct"] = "2.00"
    return r


def test_randomized_three_checker_agreement():
    rng = random.Random(7601)
    samples = []
    for _ in range(60):
        r = row()
        r["on_time"] = rng.randrange(0, 101)
        for cause in CAUSES:
            r[cause] = rng.randrange(0, 30)
            r[cause + "_pct"] = f"{rng.randrange(0, 3000) / 100:.2f}"
        samples.append(r)
    outcomes = verify.evaluate(samples)
    for item in outcomes:
        for model in item.values():
            assert model["status"] in {"SAT", "UNSAT"}
            assert model["status"] == model["z3"] == model["lean"] == model["python"]


def test_inclusive_rounding_bound_and_wider_model():
    r = row()
    r["on_time"] = 87  # 13 late versus 10 attributed
    checks = verify.evaluate([r])[0]
    assert checks["counts"]["status"] == "UNSAT"
    assert checks["wide"]["status"] == "SAT"
    r["on_time"] = 85  # exactly 5 above cause totals, all five endpoints included
    assert verify.evaluate([r])[0]["wide"]["status"] == "SAT"


def test_missing_checker_and_invalid_population_are_not_passes(monkeypatch):
    r = row()
    monkeypatch.setattr(verify, "LEAN", verify.ROOT / "missing-checker")
    # default argument to lean_batch is already bound, exercise unavailable executable directly
    assert verify.lean_batch([[1, 0, 1]], executable=verify.ROOT / "missing-checker") == ["ERROR"]
    monkeypatch.setattr(verify, "lean_batch", lambda queries: ["TIMEOUT"] * len(queries))
    assert verify.evaluate([r])[0]["counts"]["status"] == "TIMEOUT"
    r["cancelled"] = 11
    with pytest.raises(ValueError):
        verify.evaluate([r])


def test_ranking_ties_and_empty_denominator():
    a = row()
    b = deepcopy(a)
    b["carrier"] = "ANOTHER AIR"
    a["reliability"] = {"on_time_rank": 2, "on_time_pct": "90.0", "cancelled_rank": 1, "cancelled_pct": "0.0"}
    result = analysis.reliability(a, [a, b])
    assert result["status"] == "SAT"
    assert result["metrics"]["on_time"]["rankRange"] == [1, 2]
    a["scheduled"] = 0
    assert analysis.reliability(a, [a])["status"] == "UNKNOWN"


def flight(r):
    alloc = dict(zip(FLIGHT_CAUSES, [2] * 5, strict=True))
    return {
        **{key: r[key] for key in ("scheduled", "on_time", "cancelled", "diverted")},
        "unknown": 0,
        "allocation_incomplete": 0,
        "checks": {"cause_minutes": {"pass": 10, "fail": 0, "unknown": 0}},
        "allocation": {k: str(v) for k, v in alloc.items()},
        "allocation_flight_rounded": alloc,
        "allocation_airport_rounded": alloc,
        "airport_allocations": {},
    }


def test_flight_reconciliation_requires_matching_population_and_complete_causes():
    r = row()
    f = flight(r)
    assert analysis.reconcile(r, None)["status"] == "UNAVAILABLE"
    assert analysis.reconcile(r, {r["carrier"]: f})["status"] == "SAT"
    f["scheduled"] += 1
    assert analysis.reconcile(r, {r["carrier"]: f})["status"] == "UNKNOWN"
    f["scheduled"] -= 1
    f["allocation_incomplete"] = 1
    assert analysis.reconcile(r, {r["carrier"]: f})["status"] == "UNKNOWN"


def test_study_excludes_inconclusive_rows():
    def point(carrier, gap, status):
        return {
            "month": "2026-03",
            "carrier": carrier,
            "gap": gap,
            "impliedLate": 100,
            "checks": {"counts": status},
            "source": "baseline",
        }

    result = analysis.study(
        [
            point("SOUTHWEST AIRLINES", 20, "UNSAT"),
            point("CONTROL AIR", -1, "SAT"),
            point("UNKNOWN AIR", 100, "UNKNOWN"),
        ]
    )
    assert result["series"][0]["controls"] == 1
    assert result["series"][0]["largestControlAbsGap"] == 1
    assert result["periods"][2]["ratio"] == "1/5"
