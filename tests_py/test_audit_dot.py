import json

from aviation.audit_dot import reconstruct
from aviation.flights import CAUSES


def test_reconstruction_exact_and_unknown():
    row = {
        "month": "2026-09",
        "carrier": "A",
        "scheduled": 10,
        "on_time": 8,
        "cancelled": 1,
        "diverted": 0,
        "on_time_pct": "80.00",
        "cancelled_pct": "10.00",
        "diverted_pct": "0.00",
        "reliability": {
            "on_time_source_status": "AVAILABLE",
            "on_time_pct": "80.0",
            "on_time_rank": 1,
            "cancelled_source_status": "AVAILABLE",
            "cancelled_pct": "10.0",
            "cancelled_rank": 1,
            "scheduled": 10,
            "cancelled": 1,
        },
    }
    for key in ("carrier_delay", "weather", "nas", "security", "late_aircraft"):
        row[key] = 1 if key == "carrier_delay" else 0
        row[key + "_pct"] = "10.00" if key == "carrier_delay" else "0.00"
    allocations = {c: "1" if c == CAUSES[0] else "0" for c in CAUSES}
    rounded = {c: int(allocations[c]) for c in CAUSES}
    raw = {
        "scheduled": 10,
        "on_time": 8,
        "cancelled": 1,
        "diverted": 0,
        "unknown": 0,
        "allocation": allocations,
        "allocation_incomplete": 0,
        "checks": {},
        "allocation_flight_rounded": rounded,
        "allocation_airport_rounded": rounded,
    }
    cells = reconstruct("2026-09", [row], {"A": raw})
    assert len(cells) == 23
    assert all(c["status"] == "SAT" for c in cells)
    json.dumps(cells)
    raw["unknown"] = 1
    cells = reconstruct("2026-09", [row], {"A": raw})
    assert next(c for c in cells if c["metric"] == "on_time" and c["table"] == "7A")["status"] == "UNKNOWN"
    assert next(c for c in cells if c["metric"] == "carrier_delay")["status"] == "UNKNOWN"
