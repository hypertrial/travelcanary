"""Independently replay selected rotation legs against preserved BTS CSVs."""

import csv
import hashlib
import io
import json
import os
import re
import sys
import zipfile
from collections import Counter, defaultdict
from datetime import UTC, date, datetime, time, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

from aviation.archive import ROOT
from aviation.audit_sources import inventory, original


def integer(value):
    if not re.fullmatch(r"-?\d+(?:\.0+)?", value):
        raise ValueError("invalid integer")
    return int(value.split(".")[0])


def check_leg(leg, source, zones):
    for key, column in [
        ("FlightDate", "FlightDate"),
        ("flight", "Flight_Number_Reporting_Airline"),
        ("Origin", "Origin"),
        ("Dest", "Dest"),
        ("tail", "Tail_Number"),
    ]:
        if leg[key] != source[column]:
            raise ValueError("identity " + key)
    if source["Reporting_Airline"] != "AS":
        raise ValueError("identity carrier")
    if any(integer(source[k]) != 0 for k in ("Cancelled", "Diverted", "DivAirportLandings")):
        raise ValueError("status")
    taxiout, air, taxiin, elapsed = (
        integer(source[k]) for k in ("TaxiOut", "AirTime", "TaxiIn", "ActualElapsedTime")
    )
    if min(taxiout, taxiin) < 0 or air <= 0 or elapsed != taxiout + air + taxiin:
        raise ValueError("durations")
    start, end = int(leg["takeoff"]), int(leg["landing"])
    if end - start != air * 60:
        raise ValueError("airborne interval")
    for seconds, airport, column in [
        (start - taxiout * 60, leg["Origin"], "DepTime"),
        (start, leg["Origin"], "WheelsOff"),
        (end, leg["Dest"], "WheelsOn"),
        (end + taxiin * 60, leg["Dest"], "ArrTime"),
    ]:
        local = datetime.fromtimestamp(seconds, UTC).astimezone(zones[airport])
        raw = integer(source[column])
        if raw == 2400:
            raw = 0
        if local.hour * 100 + local.minute != raw or local.second:
            raise ValueError("clock " + column)
    scheduled_clock = integer(source["CRSDepTime"])
    if scheduled_clock == 2400:
        scheduled = datetime.combine(date.fromisoformat(leg["FlightDate"]) + timedelta(days=1), time())
    else:
        scheduled = datetime.combine(
            date.fromisoformat(leg["FlightDate"]), time(scheduled_clock // 100, scheduled_clock % 100)
        )
    delay = integer(source["DepDelay"])
    zone = zones[leg["Origin"]]
    candidates = set()
    for fold in (0, 1):
        instant = scheduled.replace(tzinfo=zone, fold=fold).astimezone(UTC)
        if instant.astimezone(zone).replace(tzinfo=None) == scheduled:
            candidates.add(int(instant.timestamp()) + delay * 60)
    if start - taxiout * 60 not in candidates:
        raise ValueError("scheduled departure and delay")


def run(legs_path, recovery, airports_path, output):
    if output.resolve().is_relative_to(ROOT.resolve()):
        raise ValueError("private output required")
    data = legs_path.read_bytes()
    legs = list(csv.DictReader(io.StringIO(data.decode("utf-8-sig"), newline="")))
    if not legs:
        raise ValueError("empty legs")
    needed = defaultdict(dict)
    for leg in legs:
        period, row = leg["period"], int(leg["csv_row"])
        if (
            not re.fullmatch(r"20\d\d-(0[1-9]|1[0-2])", period)
            or row < 2
            or leg["leg_id"] != f"{period}_{row}"
        ):
            raise ValueError("invalid leg identity")
        if row in needed[period]:
            raise ValueError("duplicate leg row")
        needed[period][row] = leg
    with airports_path.open(newline="") as f:
        zones = {r["iata"]: ZoneInfo(r["tz"]) for r in csv.DictReader(f) if r["iata"]}
    zones["PBI"] = zones["DJT"]
    manifest = inventory(recovery)
    exceptions = []
    checked = 0
    for period, wanted in sorted(needed.items()):
        remaining = set(wanted)
        with zipfile.ZipFile(original(recovery, manifest[period]["flights"])) as archive:
            members = [
                x for x in archive.infolist() if x.filename.lower().endswith(".csv") and not x.is_dir()
            ]
            if len(members) != 1 or members[0].file_size > 3_000_000_000:
                raise ValueError("unexpected CSV archive")
            with (
                archive.open(members[0]) as raw,
                io.TextIOWrapper(raw, encoding="utf-8-sig", newline="") as stream,
            ):
                reader = csv.DictReader(stream)
                if len(set(reader.fieldnames or [])) != len(reader.fieldnames or []):
                    raise ValueError("duplicate headers")
                for rownum, source in enumerate(reader, 2):
                    if rownum not in remaining:
                        continue
                    remaining.remove(rownum)
                    checked += 1
                    try:
                        check_leg(wanted[rownum], source, zones)
                    except (ValueError, KeyError, TypeError, OverflowError, OSError) as exc:
                        exceptions.append({"leg_id": wanted[rownum]["leg_id"], "error": str(exc)})
        exceptions.extend(
            {"leg_id": wanted[n]["leg_id"], "error": "missing source row"} for n in sorted(remaining)
        )
        print(period, len(wanted), "checked", flush=True)
    summary = {
        "legs": len(legs),
        "rows_checked": checked,
        "legs_sha256": hashlib.sha256(data).hexdigest(),
        "airports_sha256": hashlib.sha256(airports_path.read_bytes()).hexdigest(),
        "exceptions": exceptions,
        "exception_counts": dict(Counter(x["error"] for x in exceptions)),
        "status": "passed" if not exceptions and checked == len(legs) else "exceptions",
    }
    output.mkdir(mode=0o700, parents=True, exist_ok=True)
    (output / "summary.json").write_text(json.dumps(summary, indent=2) + "\n")
    return summary


if __name__ == "__main__":
    os.umask(0o077)
    if len(sys.argv) != 5:
        raise SystemExit("usage: rotation_original.py legs.csv recovery airports.csv private-output")
    print(run(*(Path(x).resolve() for x in sys.argv[1:])))
