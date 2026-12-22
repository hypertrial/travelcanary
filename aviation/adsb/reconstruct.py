"""Read matches across UTC boundaries. Retain measured transitions and ambiguity."""

import csv
import datetime as dt
import gzip
import json
import math
from collections import defaultdict

from .source import address, events, gate_anchor


def utc(t):
    return dt.datetime.fromtimestamp(t, dt.UTC).isoformat(timespec="milliseconds").replace("+00:00", "Z")


def distance(p, q):
    a, b, c, d = map(math.radians, (*p[1:3], *q))
    return 12742 * math.asin(
        math.sqrt(math.sin((c - a) / 2) ** 2 + math.cos(a) * math.cos(c) * math.sin((d - b) / 2) ** 2)
    )


def traces(keys, archives):
    pts = defaultdict(list)
    for k in sorted(keys):
        for raw in archives[k].values():
            d = json.loads(gzip.decompress(raw))
            for p in d["trace"]:
                if p[3] is None or None in p[1:3]:
                    continue
                pts[(d.get("r", ""), d["icao"])].append(
                    (
                        d["timestamp"] + p[0],
                        p[1],
                        p[2],
                        p[3],
                        p[6],
                        (p[8] or {}).get("flight", "").strip(),
                        p[9],
                    )
                )
    return {k: sorted(v, key=lambda p: p[0]) for k, v in pts.items()}


def write(name, header, rows):
    with name.with_suffix(".csv").open("x", newline="") as f:
        w = csv.writer(f)
        w.writerow(header.split())
        w.writerows(rows)


def analyze(cohort, archives, airports, out):
    eventrows = []
    trackrows = []
    journeys = []
    evidence = []
    for r in cohort:
        times = events(r)
        keys = {t.strftime("%m%d") for t in times}
        traceset = traces(keys, archives)
        flight = r["Flight_Number_Reporting_Airline"]
        orig = r["Origin"]
        dest = r["Dest"]
        prefix = [r["FlightDate"], "WN" + flight, orig, dest]
        selected = []
        for i, (start, end) in enumerate([(times[0], times[1]), (times[2], times[3])], 1):
            t1 = start.timestamp()
            t2 = end.timestamp()
            airport = orig if i == 1 else dest
            matches = []
            # Restrict exceptions to the specific local flight date, never a repeated flight number.
            special = (r["FlightDate"], flight)
            alternate_call = {("2026-07-10", "3038"): "SWA9005", ("2026-06-13", "938"): "SWA9001"}.get(
                special
            )
            for (reg, hexid), pts in traceset.items():
                seg = [p for p in pts if t1 - 600 <= p[0] <= t2 + 600]
                if not seg:
                    continue
                tags = {p[5] for p in seg if p[5] and t1 <= p[0] <= t2}
                n = sum(p[5] in ("SWA" + flight, "SWA" + flight.zfill(4)) for p in seg if t1 <= p[0] <= t2)
                if reg not in (r["Tail_Number"], r["Div1TailNum"]) and not n:
                    continue
                ev = []
                for landing, t, apt in [(False, t1, orig), (True, t2, airport)]:
                    choices = [
                        j
                        for j in range(1, len(seg))
                        if (seg[j][3] == "ground") == landing
                        and (seg[j - 1][3] == "ground") != landing
                        and abs(seg[j][0] - t) <= (2100 if not landing and i == 1 and gate_anchor(r) else 600)
                        and distance(seg[j], airports[apt]) < 5
                    ]
                    ev.append(min(choices, key=lambda j: abs(seg[j][0] - t)) if choices else None)
                evidence.append(
                    prefix
                    + [i, reg, hexid, n, " ".join(sorted(tags)), *[utc(seg[j][0]) if j else "" for j in ev]]
                )
                if len(seg) >= 2 and (n or all(ev) or (alternate_call in tags and any(ev))):
                    matches.append((reg, hexid, seg, ev, n))
            # The prior aircraft still carried the callsign on the ground at Denver.
            if special == ("2026-05-03", "1924") and i == 2:
                matches = [m for m in matches if m[3][0] is not None and m[4]]
            if alternate_call:
                matches = [m for m in matches if any(p[5] == alternate_call for p in m[2])]
            if len(matches) != 1:
                selected.append("?")
                continue
            reg, hexid, seg, ev, n = matches[0]
            if address(r["Div1TailNum" if i == 1 else "Tail_Number"]) != hexid:
                raise ValueError(f"Aircraft address conflict for {prefix} attempt {i}")
            selected.append(reg)
            a, b = ev
            track = seg[a - 1 if a else 0 : b + 1 if b else len(seg)]
            gap, u, v = max((v[0] - u[0], u, v) for u, v in zip(track, track[1:], strict=False))
            peak = max([p[3] for p in track if p[3] != "ground"] or [0])
            for j, t, apt, kind in [(a, t1, orig, "takeoff"), (b, t2, airport, "landing")]:
                info = [""] * 9
                if j:
                    p = seg[j]
                    q = seg[j - 1]
                    info = [
                        utc(q[0]),
                        utc(p[0]),
                        round(p[0] - t, 3),
                        round(distance(p, airports[apt]), 3),
                        p[1],
                        p[2],
                        p[4],
                        p[6],
                        round(p[0] - q[0], 3),
                    ]
                eventrows.append(
                    prefix
                    + [i, reg, hexid, apt, kind, utc(t)]
                    + info
                    + [n, peak, round(gap, 2), utc(u[0]), utc(v[0])]
                )
            for p in track:
                trackrows.append(prefix + [i, reg, hexid, utc(p[0]), *p[1:]])
        journeys.append(prefix + [int(float(r["ArrDelay"])), r["Tail_Number"], r["Div1TailNum"], *selected])
    write(
        out / "events",
        "date flight origin destination leg aircraft icao airport event bts_utc previous_utc observed_utc diff_seconds airport_km lat lon flags source bracket_seconds callsign_samples peak_ft max_gap_seconds gap_start gap_end",
        eventrows,
    )
    write(
        out / "tracks",
        "date flight origin destination leg aircraft icao utc lat lon altitude_ft flags callsign source",
        trackrows,
    )
    write(
        out / "flights",
        "date flight origin destination delay_minutes Tail_Number Div1TailNum first_aircraft second_aircraft",
        journeys,
    )
    write(
        out / "candidates",
        "date flight origin destination leg aircraft icao callsign_samples callsigns takeoff_utc landing_utc",
        evidence,
    )
