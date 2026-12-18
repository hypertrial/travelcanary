"""Bounded BTS flight archive checks, preserving inconclusive populations."""

from __future__ import annotations

import csv
import hashlib
import io
import re
import zipfile
from collections import defaultdict
from datetime import date
from decimal import Decimal, InvalidOperation
from fractions import Fraction
from functools import lru_cache
from pathlib import Path

NAMES = {
    "9E": "ENDEAVOR AIR",
    "AS": "ALASKA AIRLINES",
    "G4": "ALLEGIANT AIR",
    "AA": "AMERICAN AIRLINES",
    "DL": "DELTA AIR LINES",
    "MQ": "ENVOY AIR",
    "F9": "FRONTIER AIRLINES",
    "B6": "JETBLUE AIRWAYS",
    "OH": "PSA AIRLINES",
    "YX": "REPUBLIC AIRWAYS",
    "OO": "SKYWEST AIRLINES",
    "WN": "SOUTHWEST AIRLINES",
    "NK": "SPIRIT AIRLINES",
    "UA": "UNITED AIRLINES",
    "HA": "HAWAIIAN AIRLINES",
}
REQUIRED = {
    "FlightDate",
    "Flight_Number_Reporting_Airline",
    "Origin",
    "Dest",
    "CRSDepTime",
    "Reporting_Airline",
    "Cancelled",
    "Diverted",
    "ArrDelay",
    "ArrDel15",
    "DepDelay",
    "ActualElapsedTime",
    "CRSElapsedTime",
    "AirTime",
    "TaxiOut",
    "TaxiIn",
    "CarrierDelay",
    "WeatherDelay",
    "NASDelay",
    "SecurityDelay",
    "LateAircraftDelay",
}
CAUSES = ("CarrierDelay", "WeatherDelay", "NASDelay", "SecurityDelay", "LateAircraftDelay")


@lru_cache(maxsize=8192)
def number(value: str) -> Fraction | None:
    if value is None or not value.strip():
        return None
    try:
        if len(value) > 20 or not re.fullmatch(r"[+-]?\d+(?:\.\d{1,3})?", value.strip()):
            raise ValueError("numeric value exceeds format bounds")
        d = Decimal(value)
        if not d.is_finite() or abs(d) > 1_000_000:
            raise ValueError("nonfinite number")
        return Fraction(d)
    except InvalidOperation as exc:
        raise ValueError("invalid numeric value") from exc


def _flag(r, row, count, digest, issues, arrival, landings):
    # Only documented public BTS fields are carried forward. Limit values even
    # when the source archive includes unreviewed optional columns.
    optional = (
        "ArrTime",
        "WheelsOn",
        "Div1Airport",
        "Div1WheelsOn",
        "Div1WheelsOff",
        "DepTime",
        "WheelsOff",
        "CRSArrTime",
        "ArrDelay",
        "Cancelled",
        "Diverted",
        "ArrDel15",
        "DepDelay",
        "ActualElapsedTime",
        "CRSElapsedTime",
        "AirTime",
        "TaxiIn",
        "TaxiOut",
        "OriginCityName",
        "DestCityName",
        *(f"Div{i}{part}" for i in range(2, 6) for part in ("Airport", "WheelsOn", "WheelsOff")),
    )
    fields = {key: row.get(key, "") for key in optional}
    if any(len(value) > (32 if key in optional[:5] else 128) for key, value in fields.items()):
        raise ValueError("oversized optional flight field")
    r["flagged"].append(
        {
            "recordId": digest.hex(),
            "csvRow": count + 1,
            "date": row["FlightDate"],
            "carrier": row["Reporting_Airline"],
            "flight": row["Flight_Number_Reporting_Airline"],
            "origin": row["Origin"],
            "destination": row["Dest"],
            "scheduledDeparture": row["CRSDepTime"],
            "arrivalDelay": str(arrival) if arrival is not None else "",
            "causeMinutes": {c: row[c] for c in CAUSES},
            "divAirportLandings": str(landings) if landings is not None else None,
            "sourceFields": fields,
            "issues": issues,
        }
    )


def parse(path: Path, month: str) -> dict[str, dict]:
    if not re.fullmatch(r"20\d\d-(0[1-9]|1[0-2])", month) or month >= "2027-01":
        raise ValueError("unsupported reporting month")
    if path.stat().st_size > 500_000_000:
        raise ValueError("archive too large")
    out = defaultdict(
        lambda: {
            "scheduled": 0,
            "on_time": 0,
            "cancelled": 0,
            "diverted": 0,
            "unknown": 0,
            "checks": defaultdict(lambda: {"pass": 0, "fail": 0, "unknown": 0}),
            "allocation": {c: Fraction(0) for c in CAUSES},
            "allocation_flight_rounded": {c: 0 for c in CAUSES},
            "airport_allocations": defaultdict(lambda: {c: Fraction(0) for c in CAUSES}),
            "allocation_incomplete": 0,
            "allocation_missing": 0,
            "allocation_zero": 0,
            "eligibleLate": 0,
            "possibleReturns": 0,
            "allocation_other": 0,
            "flagged": [],
        }
    )
    with zipfile.ZipFile(path) as archive:
        infos = archive.infolist()
        csvs = [i for i in infos if i.filename.lower().endswith(".csv") and not i.is_dir()]
        if (
            len(infos) > 100
            or len(csvs) != 1
            or any(
                i.filename.startswith("/")
                or ".." in Path(i.filename).parts
                or "\\" in i.filename
                or i.file_size > 3_000_000_000
                or i.file_size > max(100_000_000, i.compress_size * 300)
                or i.flag_bits & 1
                for i in infos
            )
        ):
            raise ValueError("unexpected archive layout")
        info = csvs[0]
        if info.file_size > 3_000_000_000 or info.file_size > max(100_000_000, info.compress_size * 300):
            raise ValueError("uncompressed archive exceeds limit")
        with archive.open(info) as raw, io.TextIOWrapper(raw, encoding="utf-8-sig", newline="") as stream:
            reader = csv.DictReader(stream)
            if not REQUIRED.issubset(reader.fieldnames or []):
                raise ValueError("missing required flight fields")
            seen = set()
            if len(set(reader.fieldnames or [])) != len(reader.fieldnames or []):
                raise ValueError("duplicate CSV headers")
            for count, row in enumerate(reader, 1):
                if None in row or any(value is None for value in row.values()):
                    raise ValueError("malformed CSV row")
                try:
                    flight_date = date.fromisoformat(row["FlightDate"])
                except ValueError as exc:
                    raise ValueError("invalid flight date") from exc
                if (
                    count > 3_000_000
                    or flight_date.isoformat() != row["FlightDate"]
                    or row["FlightDate"][:7] != month
                ):
                    raise ValueError("flight population exceeds bounds or contains another month")
                identity = tuple(
                    row[k]
                    for k in (
                        "FlightDate",
                        "Reporting_Airline",
                        "Flight_Number_Reporting_Airline",
                        "Origin",
                        "Dest",
                        "CRSDepTime",
                    )
                )
                # Keep a blank source number distinct from any numbered flight.
                # The remaining fields must be present and the tuple must still be unique.
                if any(
                    not part and i != 2 or len(part) > 32 or "\0" in part for i, part in enumerate(identity)
                ):
                    raise ValueError("missing or oversized flight identity")
                if identity[2] and (
                    not identity[2].isascii() or not identity[2].isdigit() or len(identity[2]) > 6
                ):
                    raise ValueError("invalid flight number")
                digest = hashlib.sha256("\0".join(identity).encode("utf-8")).digest()
                if digest in seen:
                    raise ValueError("duplicate flight identity")
                seen.add(digest)
                carrier = NAMES.get(row["Reporting_Airline"])
                if carrier is None:
                    raise ValueError("unreviewed reporting carrier")
                r = out[carrier]
                r["scheduled"] += 1
                issues = []
                if not identity[2]:
                    issues.append("flight_number_missing")
                    r["checks"]["flight_number"]["unknown"] += 1
                cancel, divert = number(row["Cancelled"]), number(row["Diverted"])
                if cancel not in (0, 1) or divert not in (0, 1) or (cancel and divert):
                    r["unknown"] += 1
                    _flag(
                        r,
                        row,
                        count,
                        digest,
                        [*issues, "status_unknown"],
                        number(row["ArrDelay"]),
                        number(row.get("DivAirportLandings", "")),
                    )
                    continue
                if cancel or divert:
                    r["cancelled" if cancel else "diverted"] += 1
                    if issues:
                        _flag(
                            r,
                            row,
                            count,
                            digest,
                            issues,
                            number(row["ArrDelay"]),
                            number(row.get("DivAirportLandings", "")),
                        )
                    continue
                arrival, flag = number(row["ArrDelay"]), number(row["ArrDel15"])
                if arrival is None or flag not in (0, 1):
                    r["unknown"] += 1
                    _flag(
                        r,
                        row,
                        count,
                        digest,
                        [*issues, "arrival_missing"],
                        arrival,
                        number(row.get("DivAirportLandings", "")),
                    )
                    continue
                if flag == 0:
                    r["on_time"] += 1

                def check(name, valid, result=r):
                    result["checks"][name]["unknown" if valid is None else "pass" if valid else "fail"] += 1

                check("arrival_classification", int(arrival >= 15) == flag)
                dep, actual, scheduled = (
                    number(row[k]) for k in ("DepDelay", "ActualElapsedTime", "CRSElapsedTime")
                )
                check(
                    "delay_identity",
                    None if None in (dep, actual, scheduled) else dep + actual - scheduled == arrival,
                )
                air, taxiout, taxiin = (number(row[k]) for k in ("AirTime", "TaxiOut", "TaxiIn"))
                check(
                    "elapsed_identity",
                    None if None in (actual, air, taxiout, taxiin) else air + taxiout + taxiin == actual,
                )
                if int(arrival >= 15) != flag:
                    issues.append("arrival_classification")
                if None in (dep, actual, scheduled):
                    issues.append("delay_identity_missing")
                elif dep + actual - scheduled != arrival:
                    issues.append("delay_identity")
                if None in (actual, air, taxiout, taxiin):
                    issues.append("elapsed_identity_missing")
                elif air + taxiout + taxiin != actual:
                    issues.append("elapsed_identity")
                landings = number(row.get("DivAirportLandings", ""))
                if landings == 9:
                    issues.append("air_return_code_9_without_cancellation_or_diversion")
                if arrival >= 15 and flag == 1:
                    r["eligibleLate"] += 1
                    if landings == 9:
                        r["possibleReturns"] += 1
                if arrival >= 15:
                    causes = [number(row[c]) for c in CAUSES]
                    complete = all(c is not None and c >= 0 for c in causes)
                    check("cause_minutes", None if not complete else sum(causes) == arrival)
                    if complete and sum(causes) == arrival:
                        for name, value in zip(CAUSES, causes, strict=True):
                            fraction = value / arrival
                            r["allocation"][name] += fraction
                            r["airport_allocations"][row["Dest"]][name] += fraction
                            r["allocation_flight_rounded"][name] += (
                                2 * fraction.numerator + fraction.denominator
                            ) // (2 * fraction.denominator)
                    else:
                        r["allocation_incomplete"] += 1
                        category = "missing" if not complete else "zero" if sum(causes) == 0 else "other"
                        r["allocation_" + category] += 1
                        issues.append("cause_minutes_" + category)
                if issues:
                    _flag(r, row, count, digest, issues, arrival, landings)

    return {
        name: {
            **r,
            "checks": dict(r["checks"]),
            "allocation": {k: str(v) for k, v in r["allocation"].items()},
            "allocation_airport_rounded": {
                c: sum(
                    (2 * values[c].numerator + values[c].denominator) // (2 * values[c].denominator)
                    for values in r["airport_allocations"].values()
                )
                for c in CAUSES
            },
            "airport_allocations": {
                airport: {c: str(v) for c, v in values.items()}
                for airport, values in r["airport_allocations"].items()
            },
        }
        for name, r in out.items()
    }
