"""Independently compare a mainland flight frame with retained original BTS ZIPs."""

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

ROOT = Path(__file__).resolve().parents[1]
STATES = set(
    "AL AZ AR CA CO CT DE DC FL GA ID IL IN IA KS KY LA ME MD MA MI MN MS MO MT NE NV NH NJ NM NY NC ND OH OK OR PA RI SC SD TN TX UT VT VA WA WV WI WY".split()
)


def digest(path):
    h = hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def num(value):
    if not re.fullmatch(r"-?\d+(?:\.0+)?", value or ""):
        return None
    return int(value.split(".")[0])


def region(state):
    return "HI" if state == "HI" else "mainland" if state in STATES else "other"


def clock_candidates(row, zone):
    clock, delay = num(row["CRSDepTime"]), num(row["DepDelay"])
    if clock is None or delay is None or clock < 0 or clock > 2400 or clock % 100 >= 60:
        return set()
    day = date.fromisoformat(row["FlightDate"])
    if clock == 2400:
        day += timedelta(days=1)
        clock = 0
    local = datetime.combine(day, time(clock // 100, clock % 100))
    candidates = set()
    for fold in (0, 1):
        utc = local.replace(tzinfo=zone, fold=fold).astimezone(UTC)
        if utc.astimezone(zone).replace(tzinfo=None) == local:
            candidates.add(int(utc.timestamp()) + 60 * delay)
    return candidates


def compare(row, leg, zones):
    errors = []
    for target, source in [
        ("FlightDate", "FlightDate"),
        ("flight", "Flight_Number_Reporting_Airline"),
        ("Origin", "Origin"),
        ("Dest", "Dest"),
        ("tail", "Tail_Number"),
    ]:
        actual = (row[source] or "").strip().upper() if target == "tail" else row[source]
        if leg[target] != actual:
            errors.append("identity:" + target)
    if row["Reporting_Airline"] != "AS":
        errors.append("identity:carrier")
    if leg["exclusion"] != "eligible":
        return errors
    values = {
        k: num(row[k])
        for k in (
            "Cancelled",
            "Diverted",
            "DivAirportLandings",
            "TaxiOut",
            "TaxiIn",
            "AirTime",
            "ActualElapsedTime",
        )
    }
    if any(values[k] != 0 for k in ("Cancelled", "Diverted", "DivAirportLandings")):
        errors.append("status")
    taxiout, taxiin, air, elapsed = (values[k] for k in ("TaxiOut", "TaxiIn", "AirTime", "ActualElapsedTime"))
    if (
        any(x is None for x in (taxiout, taxiin, air, elapsed))
        or taxiout < 0
        or taxiin < 0
        or air <= 0
        or elapsed != taxiout + taxiin + air
    ):
        return errors + ["durations"]
    try:
        start, end = int(leg["takeoff"]), int(leg["landing"])
        candidates = clock_candidates(row, zones[leg["Origin"]])
        if len(candidates) != 1 or start != next(iter(candidates)) + 60 * taxiout:
            errors.append("departure-instant")
        if end - start != air * 60:
            errors.append("airborne-duration")
        for ts, airport, field in (
            (start - 60 * taxiout, leg["Origin"], "DepTime"),
            (start, leg["Origin"], "WheelsOff"),
            (end, leg["Dest"], "WheelsOn"),
            (end + 60 * taxiin, leg["Dest"], "ArrTime"),
        ):
            local = datetime.fromtimestamp(ts, UTC).astimezone(zones[airport])
            v = num(row[field])
            if v is None or (v % 2400) != local.hour * 100 + local.minute or local.second:
                errors.append("clock:" + field)
    except (KeyError, ValueError, OverflowError, OSError):
        errors.append("timing-unavailable")
    return errors


def read(path):
    with path.open(newline="", encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))


def run(data):
    data = data.resolve()
    out = data / "mainland-v1/original"
    if out.exists():
        raise ValueError("fresh output required")
    population_path = data / "mainland-v1/routes/population.csv"
    population = read(population_path)
    legs = {r["leg_id"]: r for r in population}
    if len(legs) != len(population) or not legs:
        raise ValueError("duplicate or empty population")
    airport_path = data / "rotations-v1/airports.csv"
    airports = {r["iata"]: r for r in read(airport_path) if r["iata"]}
    airports["PBI"] = airports["DJT"]
    zones = {k: ZoneInfo(v["tz"]) for k, v in airports.items() if v["tz"]}
    original = json.loads((data / "rotation-extended/evidence/associations.json").read_text())
    controls = {r["control_leg"] for r in read(data / "rotation-extended/match/controls.csv")}
    oldlegs = {r["leg_id"]: r for r in read(data / "rotation-extended/match/legs.csv")}
    hi = {k for k, v in airports.items() if v["country"] == "US" and v["subd"] == "Hawaii"}
    state_names = set(
        "Alabama|Arizona|Arkansas|California|Colorado|Connecticut|Delaware|District of Columbia|Florida|Georgia|Idaho|Illinois|Indiana|Iowa|Kansas|Kentucky|Louisiana|Maine|Maryland|Massachusetts|Michigan|Minnesota|Mississippi|Missouri|Montana|Nebraska|Nevada|New Hampshire|New Jersey|New Mexico|New York|North Carolina|North Dakota|Ohio|Oklahoma|Oregon|Pennsylvania|Rhode Island|South Carolina|South Dakota|Tennessee|Texas|Utah|Vermont|Virginia|Washington|West Virginia|Wisconsin|Wyoming".split(
            "|"
        )
    )
    mainland = {k for k, v in airports.items() if v["country"] == "US" and v["subd"] in state_names}
    discovery = {
        k
        for k in controls
        if original[k]["status"] == "suffix"
        and (
            (oldlegs[k]["Origin"] in hi and oldlegs[k]["Dest"] in mainland)
            or (oldlegs[k]["Dest"] in hi and oldlegs[k]["Origin"] in mainland)
        )
    }
    errors, checked, expected, sources = [], set(), set(), {}
    for month in range(1, 11):
        period = f"2026-{month:02d}"
        path = data / f"frozen-20261220/{period}.zip"
        meta = json.loads(path.with_suffix(".zip.json").read_text())
        actual_hash = digest(path)
        if actual_hash != meta["sha"]:
            raise ValueError(f"changed source: {period}")
        sources[period] = {"sha256": actual_hash, "url": meta["url"]}
        with zipfile.ZipFile(path) as archive:
            members = [
                x for x in archive.infolist() if x.filename.lower().endswith(".csv") and not x.is_dir()
            ]
            if len(members) != 1:
                raise ValueError("unexpected source CSV")
            with (
                archive.open(members[0]) as binary,
                io.TextIOWrapper(binary, encoding="utf-8-sig", newline="") as stream,
            ):
                reader = csv.DictReader(stream)
                if len(set(reader.fieldnames or [])) != len(reader.fieldnames or []):
                    raise ValueError("duplicate source headers")
                for i, row in enumerate(reader, 2):
                    key = f"{period}_{i}"
                    qualifies = row["Reporting_Airline"] == "AS" and {
                        region(row["OriginState"]),
                        region(row["DestState"]),
                    } == {"HI", "mainland"}
                    if qualifies:
                        expected.add(key)
                    if key in legs:
                        checked.add(key)
                        for error in compare(row, legs[key], zones):
                            errors.append({"leg_id": key, "error": error})
        print(period, len(expected), len(checked), flush=True)
    errors.extend({"leg_id": k, "error": "missing_from_population"} for k in sorted(expected - set(legs)))
    errors.extend({"leg_id": k, "error": "outside_BTS_state_frame"} for k in sorted(set(legs) - expected))
    errors.extend({"leg_id": k, "error": "missing_source_row"} for k in sorted(set(legs) - checked))
    inventory = defaultdict(lambda: defaultdict(set))
    for year in (2023, 2024, 2025):
        path = data / f"rotation-b43/{year}.zip"
        sources[f"fleet-{year}"] = {"sha256": digest(path)}
        with zipfile.ZipFile(path) as archive:
            members = [n for n in archive.namelist() if n.lower().endswith(".csv")]
            if len(members) != 1:
                raise ValueError("unexpected fleet CSV")
            with (
                archive.open(members[0]) as binary,
                io.TextIOWrapper(binary, encoding="utf-8-sig", newline="") as stream,
            ):
                for row in csv.DictReader(stream):
                    tail = row["TAIL_NUMBER"].strip().upper()
                    serial = row["SERIAL_NUMBER"].strip()
                    if tail and serial:
                        inventory[tail][str(year)].add(serial)
    findings = []
    for key in sorted(discovery):
        reported, observed = oldlegs[key]["tail"], original[key]["registration"]
        findings.append(
            {
                "leg_id": key,
                "in_population": key in legs,
                "reported": reported,
                "observed": observed,
                "fleet_serials": {
                    tail: {yr: sorted(vals) for yr, vals in inventory[tail].items()}
                    for tail in (reported, observed)
                },
            }
        )
    out.mkdir(mode=0o700, parents=True)
    (out / "discrepancies.json").write_text(json.dumps(errors, indent=2) + "\n")
    (out / "discovery.json").write_text(json.dumps(findings, indent=2) + "\n")
    summary = {
        "population_rows": len(population),
        "checked_rows": len(checked),
        "BTS_state_frame_rows": len(expected),
        "discovery_count": len(discovery),
        "discovery_in_population": sum(x["in_population"] for x in findings),
        "error_counts": dict(Counter(x["error"] for x in errors)),
        "sources": sources,
        "population_sha256": digest(population_path),
        "airports_sha256": digest(airport_path),
        "inputs": {
            str(p.relative_to(data)): digest(p)
            for p in (
                data / "rotation-extended/evidence/associations.json",
                data / "rotation-extended/match/controls.csv",
                data / "rotation-extended/match/legs.csv",
            )
        },
        "limitations": [
            "BTS state fields independently define the route frame; airport-edition discrepancies require review.",
            "Original clock checks apply only to eligible rows; excluded rows receive identity and frame checks.",
            "Annual fleet records do not establish aircraft identity or continuous registration.",
            "Source metadata hash is a local recorded digest, not independent upstream authentication.",
        ],
        "status": "passed" if not errors and len(discovery) == 24 else "exceptions",
    }
    (out / "summary.json").write_text(json.dumps(summary, indent=2) + "\n")
    return summary


if __name__ == "__main__":
    os.umask(0o077)
    print(json.dumps(run(Path(sys.argv[1])), indent=2))
