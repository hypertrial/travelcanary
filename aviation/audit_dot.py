"""Reconstruct DOT table cells from independently parsed flight records."""

from fractions import Fraction

from .flights import CAUSES

CAUSE_FIELDS = dict(
    zip(("carrier_delay", "weather", "nas", "security", "late_aircraft"), CAUSES, strict=True)
)


def _half_up(value):
    return (2 * value.numerator + value.denominator) // (2 * value.denominator)


def reconstruct(month, reports, flights):
    """Return cell-level comparisons, retaining uncertainty instead of guessing missing flights."""
    if any(row.get("month") != month for row in reports):
        raise ValueError("report month mismatch")
    if len({r["carrier"] for r in reports}) != len(reports):
        raise ValueError("duplicate reporting carrier")
    cells = []
    names = {r["carrier"] for r in reports}
    population_complete = set(flights) == names

    def emit(row, table, metric, published, computed, status, detail=None):
        cells.append(
            dict(
                carrier=row["carrier"],
                table=table,
                metric=metric,
                published=published,
                computed=computed,
                status=status,
                detail=detail or {},
            )
        )

    def bounds(raw, key):
        return raw[key], raw[key] + raw["unknown"]

    for row in reports:
        raw = flights.get(row["carrier"])
        n = raw["scheduled"] if raw else 0
        for key in ("scheduled", "on_time", "cancelled", "diverted"):
            if raw is None:
                emit(row, "7A", key, row[key], None, "UNAVAILABLE")
                continue
            lo, hi = (n, n) if key == "scheduled" else bounds(raw, key)
            status = "SAT" if lo == hi == row[key] else "UNSAT" if not lo <= row[key] <= hi else "UNKNOWN"
            emit(row, "7A", key, row[key], lo if lo == hi else None, status, {"bounds": [lo, hi]})

        for key in ("on_time", "cancelled", "diverted"):
            for table, precision in (
                ("7A", 200),
                *([("1A" if key == "on_time" else "6A", 20)] if key != "diverted" else []),
            ):
                claims = row.get("reliability", {})
                source = claims.get(key + "_source_status", "UNAVAILABLE") if table != "7A" else "AVAILABLE"
                published = row[key + "_pct"] if table == "7A" else claims.get(key + "_pct")
                if source != "AVAILABLE" or raw is None or not n:
                    emit(
                        row,
                        table,
                        key + "_pct",
                        published,
                        None,
                        "UNAVAILABLE" if source == "UNAVAILABLE" or raw is None else "UNKNOWN",
                    )
                    continue
                lo, hi = bounds(raw, key)
                low, high = Fraction(100 * lo, n), Fraction(100 * hi, n)
                p = Fraction(published)
                fits = low <= p + Fraction(1, precision) and high >= p - Fraction(1, precision)
                status = "UNSAT" if not fits else "SAT" if lo == hi else "UNKNOWN"
                emit(
                    row,
                    table,
                    key + "_pct",
                    published,
                    str(low) if lo == hi else None,
                    status,
                    {
                        "percentageBounds": [str(low), str(high)],
                        "roundingMargin": str(Fraction(1, precision)),
                    },
                )

        for key, table, direction in (("on_time", "1A", -1), ("cancelled", "6A", 1)):
            claims = row.get("reliability", {})
            source = claims.get(key + "_source_status", "UNAVAILABLE")
            published = claims.get(key + "_rank")
            peers = [flights.get(name) for name in names]
            if (
                source != "AVAILABLE"
                or raw is None
                or not population_complete
                or any(not p or not p["scheduled"] for p in peers)
            ):
                emit(
                    row,
                    table,
                    key + "_rank",
                    published,
                    None,
                    "UNAVAILABLE" if source == "UNAVAILABLE" or raw is None else "UNKNOWN",
                )
                continue
            lo, hi = (Fraction(x, n) for x in bounds(raw, key))
            certain, possible = 0, 0
            for peer in peers:
                if peer is raw:
                    continue
                pl, ph = (Fraction(x, peer["scheduled"]) for x in bounds(peer, key))
                if direction == -1:
                    certain += pl > hi
                    possible += ph >= lo
                else:
                    certain += ph < lo
                    possible += pl <= hi
            rank_range = [certain + 1, possible + 1]
            exact = certain == possible and all(p["unknown"] == 0 for p in peers)
            status = (
                "UNSAT" if not rank_range[0] <= published <= rank_range[1] else "SAT" if exact else "UNKNOWN"
            )
            emit(row, table, key + "_rank", published, rank_range, status, {"rankRange": rank_range})

        for key, cause in CAUSE_FIELDS.items():
            complete = (
                raw is not None
                and not raw["unknown"]
                and not raw["allocation_incomplete"]
                and sum(Fraction(raw["allocation"][c]) for c in CAUSES)
                == raw["scheduled"] - raw["on_time"] - raw["cancelled"] - raw["diverted"]
                and all(raw[k] == row[k] for k in ("scheduled", "on_time", "cancelled", "diverted"))
                and not raw["checks"].get("arrival_classification", {}).get("fail", 0)
            )
            value = Fraction(raw["allocation"][cause]) if raw else None
            detail = {}
            if raw:
                detail = {
                    "carrierHalfUp": _half_up(value),
                    "flightHalfUp": raw["allocation_flight_rounded"][cause],
                    "airportHalfUp": raw["allocation_airport_rounded"][cause],
                }
            status = (
                "UNAVAILABLE"
                if raw is None
                else "UNKNOWN"
                if not complete
                else "SAT"
                if abs(value - row[key]) <= Fraction(1, 2)
                else "UNSAT"
            )
            emit(row, "7A", key, row[key], str(value) if value is not None else None, status, detail)
            pct = row[key + "_pct"]
            if row["scheduled"]:
                published_ratio = Fraction(100 * row[key], row["scheduled"])
                detail = dict(
                    detail,
                    displayedCountPct=str(published_ratio),
                    displayedCountFits=abs(published_ratio - Fraction(pct)) <= Fraction(1, 200),
                )
            if not complete or not n:
                pct_status = "UNAVAILABLE" if raw is None else "UNKNOWN"
            else:
                pct_status = "SAT" if abs(100 * value / n - Fraction(pct)) <= Fraction(1, 200) else "UNSAT"
            emit(
                row,
                "7A",
                key + "_pct",
                pct,
                str(100 * value / n) if value is not None and n else None,
                pct_status,
                detail.copy(),
            )
        for key in ("scheduled", "cancelled"):
            claims = row.get("reliability", {})
            source = claims.get("cancelled_source_status", "UNAVAILABLE")
            published = claims.get(key)
            if source != "AVAILABLE" or raw is None:
                emit(
                    row,
                    "6A",
                    key,
                    published,
                    None,
                    "UNAVAILABLE" if source == "UNAVAILABLE" or raw is None else "UNKNOWN",
                )
            else:
                lo, hi = (n, n) if key == "scheduled" else bounds(raw, key)
                emit(
                    row,
                    "6A",
                    key,
                    published,
                    lo if lo == hi else None,
                    "SAT" if lo == hi == published else "UNSAT" if not lo <= published <= hi else "UNKNOWN",
                    {"bounds": [lo, hi]},
                )
    return cells
