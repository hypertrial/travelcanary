"""Private first-of-month cross-check. Providers can observe the same broadcasts."""

import csv
import json
import os
import sys
from collections import Counter, defaultdict
from datetime import UTC, datetime
from pathlib import Path

from aviation.adsb.source import address
from aviation.archive import ROOT, filehash
from scripts.rotation_alaska import read


def compare(legs, events, airports, tolerance):
    links = {}
    uses = Counter()
    for leg in legs:
        key = ("ASA" + str(int(leg["flight"])), airports[leg["Origin"]], airports[leg["Dest"]])
        matches = [
            e
            for e in events.get(key, [])
            if all(abs(e[field] - int(leg[field])) <= tolerance for field in ("takeoff", "landing"))
        ]
        links[leg["leg_id"]] = matches
        uses.update(e["key"] for e in matches)
    for leg in legs:
        matches = links[leg["leg_id"]]
        if not matches:
            continue
        row = dict(
            leg_id=leg["leg_id"],
            era="before" if leg["FlightDate"] < "2026-04-22" else "after",
            candidates=len(matches),
            key="",
            classification="ambiguous",
            comparison="unavailable",
            registration="",
            icao="",
        )
        event = matches[0]
        if len(matches) == 1 and uses[event["key"]] == 1:
            reg = event["reg"]
            row.update(key=event["key"], registration=reg, icao=event["hex"])
            try:
                consistent = address(reg) == event["hex"]
            except ValueError:
                consistent = False
            tail = leg["tail"]
            row["classification"] = (
                "identity_unresolved"
                if not consistent
                else "same"
                if tail == reg
                else "suffix"
                if tail.endswith("AS") and reg == tail[:-2] + "HA"
                else "other"
            )
            if consistent and leg["associated_icao"]:
                row["comparison"] = (
                    "agree"
                    if (event["hex"], reg) == (leg["associated_icao"], leg["associated_registration"])
                    else "disagree"
                )
        yield row


def run(data):
    base = data / "mainland-v1"
    src = base / "ax"
    out = base / "provider"
    if data.is_relative_to(ROOT) or out.exists():
        raise ValueError("fresh private output required")
    airports = {r["iata"]: r["icao"] for r in read(data / "rotations-v1/airports.csv") if r["iata"]}
    airports["PBI"] = airports["DJT"]
    events = defaultdict(list)
    pins = {}
    for month in range(1, 11):
        path = src / f"{month:02}.csv"
        pins[path.name] = filehash(path)
        with path.open(newline="") as f:
            for e in csv.DictReader(f):
                if (
                    not e["callsign"].startswith("ASA")
                    or e["status"] != "COMPLETED"
                    or not e["depTime"]
                    or not e["arrTime"]
                ):
                    continue
                for field, name in [("depTime", "takeoff"), ("arrTime", "landing")]:
                    e[name] = datetime.fromisoformat(e[field]).replace(tzinfo=UTC).timestamp()
                e["key"] = e["depTime"][:10] + "/" + e["key"]
                events[e["callsign"], e["orig"], e["dest"]].append(e)
    legs = [r for r in read(base / "routes/flights.csv") if r["exclusion"] == "eligible"]
    out.mkdir(mode=0o700)
    summary = {}
    for seconds in (180, 300, 600):
        items = list(compare(legs, events, airports, seconds))
        with (out / f"{seconds}.csv").open("x", newline="") as f:
            w = csv.DictWriter(f, fieldnames=list(items[0]))
            w.writeheader()
            w.writerows(items)
        summary[seconds] = {
            era: {
                k: dict(Counter(r[k] for r in items if r["era"] == era))
                for k in ("classification", "comparison")
            }
            for era in ("before", "after")
        }
    (out / "summary.json").write_text(
        json.dumps(
            dict(
                samples=pins,
                code=filehash(Path(__file__)),
                flights=filehash(base / "routes/flights.csv"),
                airports=filehash(data / "rotations-v1/airports.csv"),
                output=filehash(out / "300.csv"),
                results=summary,
                primary_seconds=300,
                assumption="Times interpreted as UTC. Shared broadcast sources possible. Evaluation use only.",
            ),
            indent=2,
        )
    )
    print(summary[300])


if __name__ == "__main__":
    os.umask(0o077)
    run(Path(sys.argv[1]).resolve())
