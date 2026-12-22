"""Strict, allowlisted projection of a verified private ADS-B replay."""

import csv
from collections import Counter
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

# Public regression target for this edition. Generation still requires replay.
EXPECTED = dict(
    version=1,
    flights=165,
    minutes=33806,
    returns=[112, 5, 41, 7],
    provisional=2,
    aircraft=[50, 106, 9],
    releases=145,
    candidates=377,
    unreadable=5,
    events=660,
    examples=[
        dict(flight="WN247", times=["7:13 AM", "7:58 AM", "9:39 AM", "10:19 AM"], delay=127, changed=True),
        dict(flight="WN808", times=["2:04 PM", "2:50 PM", "4:18 PM", "6:08 PM"], delay=127, changed=False),
    ],
)


def _rows(path):
    with path.open(newline="", encoding="utf-8") as stream:
        reader = csv.DictReader(stream)
        if not reader.fieldnames or len(reader.fieldnames) != len(set(reader.fieldnames)):
            raise ValueError("Invalid CSV header")
        rows = list(reader)
    if any(None in row or None in row.values() for row in rows):
        raise ValueError("Invalid CSV row")
    return rows


def _time(value, zone):
    instant = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if instant.utcoffset() != timedelta(0) or not value.endswith("Z"):
        raise ValueError("Expected UTC timestamp")
    local = (instant + timedelta(seconds=30)).astimezone(ZoneInfo(zone))
    return f"{local.hour % 12 or 12}:{local.minute:02d} {'AM' if local.hour < 12 else 'PM'}"


def project(out):
    """Project a replay already verified by the caller; reject unexpected results."""
    summary = _rows(out / "summary.csv")
    comparison = _rows(out / "comparison.csv")
    inventory = _rows(out / "inventory.csv")
    candidates = _rows(out / "candidates.csv")
    keys = [(r["date"], r["flight"]) for r in summary]
    if len(keys) != len(set(keys)) or keys != sorted(keys):
        raise ValueError("Invalid flight identity or order")
    returns = Counter(r["return_evidence"] for r in summary)
    aircraft = Counter(r["aircraft_change"] for r in summary)
    result = dict(
        version=1,
        flights=len(summary),
        minutes=sum(int(r["delay_minutes"]) for r in summary),
        returns=[returns[x] for x in ("Transition", "Later ground", "Gap", "Missing first track")],
        provisional=sum(
            r["return_evidence"] == "Transition" and r["identity"] == "Other callsign" for r in summary
        ),
        aircraft=[aircraft[x] for x in ("Changed", "Same", "Unknown")],
        releases=len(inventory),
        candidates=sum(int(r["candidates"]) for r in inventory),
        unreadable=sum(int(r["unreadable"]) for r in inventory),
        events=len(comparison),
    )
    if not keys:
        raise ValueError("Empty replay")
    expected_events = {
        (date, flight, str(leg), event)
        for date, flight in keys
        for leg in (1, 2)
        for event in ("takeoff", "landing")
    }
    event_keys = [(r["date"], r["flight"], r["leg"], r["event"]) for r in comparison]
    if len(event_keys) != len(set(event_keys)) or set(event_keys) != expected_events:
        raise ValueError("Invalid event coverage")
    examples = []
    for flight, origin, destination, zones in [
        ("WN247", "LAS", "SNA", ("America/Los_Angeles",) * 4),
        ("WN808", "OAK", "HNL", ("America/Los_Angeles",) * 3 + ("Pacific/Honolulu",)),
    ]:
        row = next((r for r in summary if (r["date"], r["flight"]) == ("2026-06-01", flight)), None)
        if not row or row["return_evidence"] != "Transition" or row["identity"] != "Both callsigns":
            raise ValueError("Missing or ambiguous tracking example")
        if (row["origin"], row["destination"], row["delay_minutes"]) != (origin, destination, "127"):
            raise ValueError("Unexpected example route")
        events = [
            next(
                r
                for r in comparison
                if (r["date"], r["flight"], r["leg"], r["event"]) == ("2026-06-01", flight, str(leg), event)
            )
            for leg in (1, 2)
            for event in ("takeoff", "landing")
        ]
        for i, event in enumerate(events):
            airport = destination if i == 3 else origin
            matched = [
                c
                for c in candidates
                if (c["date"], c["flight"], c["origin"], c["destination"], c["leg"], c["aircraft"], c["icao"])
                == ("2026-06-01", flight, origin, destination, event["leg"], event["aircraft"], event["icao"])
                and "SWA" + flight[2:] in c["callsigns"].split()
                and int(c["callsign_samples"]) > 0
            ]
            if event["airport"] != airport or len(matched) != 1:
                raise ValueError("Unexpected example identity")
        examples.append(
            dict(
                flight=flight,
                times=[_time(e["observed_utc"], z) for e, z in zip(events, zones, strict=True)],
                delay=int(row["delay_minutes"]),
                changed=row["aircraft_change"] == "Changed",
            )
        )
    result["examples"] = examples
    if result != EXPECTED:
        raise ValueError("Unexpected tracking results. Review this edition before publication.")
    return result
