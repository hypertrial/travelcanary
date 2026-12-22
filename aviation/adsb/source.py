"""BTS case selection, UTC rollover and US aircraft identifiers."""

import csv
import datetime as dt
import hashlib
import io
import json
import re
import zipfile
from decimal import Decimal
from pathlib import Path
from zoneinfo import ZoneInfo


def gate_anchor(r):
    return (r["FlightDate"], r["Flight_Number_Reporting_Airline"]) in {
        ("2026-10-05", "477"),
        ("2026-10-23", "3895"),
    }


zones = {
    a: ZoneInfo(z)
    for z, group in [
        (
            "America/New_York",
            "ATL BOS BWI CMH CVG DCA DJT DTW FLL GSP IND JAX LGA MCO MHT ORF PBI PHL PVD RDU RIC RSW SDF TPA TYS",
        ),
        (
            "America/Chicago",
            "AMA AUS BNA DAL HOU ICT JAN LBB LIT MAF MCI MDW MKE MSP MSY OKC OMA ORD SAT STL TUL VPS",
        ),
        ("America/Denver", "ABQ BOI BZN COS DEN ELP MTJ SLC"),
        ("America/Phoenix", "PHX TUS"),
        ("America/Los_Angeles", "BUR LAS LAX OAK ONT RNO SAN SJC SMF SNA STS"),
        ("Pacific/Honolulu", "HNL ITO KOA LIH OGG"),
        ("America/Puerto_Rico", "SJU"),
    ]
    for a in group.split()
}


def events(r):
    def minutes(s):
        return int(s[:2]) * 60 + int(s[2:])

    base = dt.datetime.fromisoformat(r["FlightDate"])
    times = []
    for field in ["WheelsOff", "Div1WheelsOn", "Div1WheelsOff", "WheelsOn"]:
        # For two rows the given wheels-off belongs to the second attempt.
        # Use the first gate departure as a search anchor only.
        if field == "WheelsOff" and gate_anchor(r):
            field = "FirstDepTime"
        zone = zones[r["Dest" if field == "WheelsOn" else "Origin"]]
        t = (base + dt.timedelta(minutes=minutes(r[field]))).replace(tzinfo=zone).astimezone(dt.UTC)
        if not times:
            expected = minutes(r["CRSDepTime"]) + (
                0 if field == "FirstDepTime" else float(r["DepDelay"]) + float(r["TaxiOut"])
            )
            t += dt.timedelta(days=round((expected - minutes(r[field])) / 1440))
        while times and t < times[-1]:
            t += dt.timedelta(days=1)
        times.append(t)
    return times


def address(reg):
    letters = "ABCDEFGHJKLMNPQRSTUVWXYZ"
    if not re.fullmatch(r"N[1-9][0-9]{0,4}[A-HJ-NP-Z]{0,2}", reg) or len(reg) > 6:
        raise ValueError("Invalid US aircraft registration")
    s = reg[1:]
    result = 0xA00001 + (int(s[0]) - 1) * 101711
    for i, step in enumerate([10111, 951, 35], 1):
        if not s[i:]:
            break
        if s[i].isdigit():
            result += 601 + int(s[i]) * step
        else:
            result += letters.index(s[i]) * 25 + 1
            if len(s) > i + 1:
                result += letters.index(s[i + 1]) + 1
            break
    else:
        if len(s) == 5:
            result += letters.index(s[4]) + 1 if s[4].isalpha() else int(s[4]) + 25
    return f"{result:06x}"


def digest(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def airport_locations(folder):
    file = folder / "airports.csv"
    if digest(file) != (folder / "airports.sha256").read_text().split()[0]:
        raise ValueError("Airport digest mismatch")
    with file.open(newline="") as f:
        airports = {
            r["iata_code"]: (float(r["latitude_deg"]), float(r["longitude_deg"]))
            for r in csv.DictReader(f)
            if r["iso_country"] in ("US", "PR") and r["iata_code"] in zones
        }
    airports["PBI"] = airports["DJT"]
    if airports.keys() != zones.keys():
        raise ValueError("Incomplete airport reference")
    return airports


def flagged(r):
    fields = "CarrierDelay WeatherDelay NASDelay SecurityDelay LateAircraftDelay".split()
    return (
        r["Reporting_Airline"] == "WN"
        and bool(r["ArrDel15"])
        and Decimal(r["ArrDel15"]) == 1
        and Decimal(r["ArrDelay"]) >= 15
        and all(r[k] and Decimal(r[k]) == 0 for k in ["Cancelled", "Diverted", *fields])
    )


def cases(root):
    manifest = json.loads((Path(__file__).resolve().parents[2] / "publication/manifest.json").read_text())
    hashes = {s["month"]: s["sha256"] for s in manifest["sources"] if s["kind"] == "flights"}
    result = []
    for month in range(3, 11):
        period = f"2026-{month:02}"
        src = root / "frozen-20261220" / (period + ".zip")
        if digest(src) != hashes[period]:
            raise ValueError(f"Original BTS digest mismatch for {period}")
        with zipfile.ZipFile(src) as z:
            (name,) = [n for n in z.namelist() if n.endswith(".csv")]
            with z.open(name) as f:
                reader = csv.reader(io.TextIOWrapper(f, encoding="latin1", newline=""))
                keys = next(reader)
                carrier = keys.index("Reporting_Airline")
                for row in reader:
                    if row[carrier] != "WN":
                        continue
                    r = dict(zip(keys, row, strict=True))
                    if not flagged(r):
                        continue
                    if (
                        not r["FlightDate"].startswith(period + "-")
                        or r["DivAirportLandings"] != "9"
                        or r["Origin"] != r["Div1Airport"]
                        or r["Div2Airport"]
                    ):
                        raise ValueError("Air return classification changed")
                    result.append(r)
    if len(result) != 165 or len(
        {(r["FlightDate"], r["Flight_Number_Reporting_Airline"]) for r in result}
    ) != len(result):
        raise ValueError("Unexpected cohort or duplicate flight identity")
    return sorted(result, key=lambda r: (r["FlightDate"], r["Flight_Number_Reporting_Airline"]))
