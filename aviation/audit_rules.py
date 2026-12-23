"""Independent checks of public BTS export fields, not legal determinations.

Delay-minute, indicator and interval columns are derived public export fields.
Directive 31 supplies the reporting baseline for 2023/24 (37/38), with 39
and 40 applicable in 2025 and 2026 respectively.
"""

from __future__ import annotations

import re
import shutil
import tempfile
import zipfile
from pathlib import Path

import duckdb

from aviation.flights import NAMES

IDENTITY = ("FlightDate", "Reporting_Airline", "Flight_Number_Reporting_Airline", "Origin", "Dest")
FIELDS = (
    "DepDelay",
    "DepDelayMinutes",
    "DepDel15",
    "DepartureDelayGroups",
    "ArrDelay",
    "ArrDelayMinutes",
    "ArrDel15",
    "ArrivalDelayGroups",
    "CRSElapsedTime",
    "ActualElapsedTime",
    "AirTime",
    "TaxiOut",
    "TaxiIn",
    "Flights",
    "Cancelled",
    "CancellationCode",
    "Diverted",
    "DivAirportLandings",
)
RULES = (
    "departure_minutes",
    "departure_indicator",
    "departure_group",
    "arrival_minutes",
    "arrival_indicator",
    "arrival_group",
    "nonnegative_durations",
    "flight_units",
    "cancellation_code",
    "code9_status",
)


def _delay_rules(prefix: str, group: str) -> list[str]:
    delay, minutes, indicator = (f'"{prefix}{suffix}"' for suffix in ("Delay", "DelayMinutes", "Del15"))
    group = f'"{group}"'
    expected = (
        f"greatest(0, {delay})",
        f"CASE WHEN {delay} >= 15 THEN 1 ELSE 0 END",
        f"greatest(-2, least(12, floor({delay} / 15)))",
    )
    return [
        f"CASE WHEN {delay} IS NULL THEN CASE WHEN {actual} IS NULL AND (Cancelled=1 OR Diverted=1) THEN 'na' ELSE 'unknown' END WHEN {actual} IS NULL THEN 'unknown' WHEN {actual} = {target} THEN 'pass' ELSE 'fail' END"
        for actual, target in zip((minutes, indicator, group), expected, strict=True)
    ]


def extra(path: Path, month: str) -> dict[str, dict]:
    """Scan one original ZIP; retain row indexes and rule statuses for exceptions."""
    if not re.fullmatch(r"20\d\d-(0[1-9]|1[0-2])", month) or month >= "2027-01":
        raise ValueError("unsupported reporting month")
    if path.stat().st_size > 500_000_000:
        raise ValueError("archive too large")
    with tempfile.TemporaryDirectory() as tmp, zipfile.ZipFile(path) as archive:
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
        csv_path = Path(tmp) / "flights.csv"
        with archive.open(csvs[0]) as src, csv_path.open("wb") as dst:
            shutil.copyfileobj(src, dst)
        con = duckdb.connect(config={"temp_directory": str(Path(tmp) / "spill")})
        try:
            con.execute("SET threads=1")
            con.execute("SET memory_limit='512MB'")
            con.execute("SET preserve_insertion_order=true")
            con.execute("SET enable_progress_bar=false")
            projection = ", ".join(IDENTITY + FIELDS)
            quoted_path = str(csv_path).replace("'", "''")
            con.execute(
                f"CREATE TEMP TABLE source AS SELECT row_number() OVER () + 1 AS csv_row, {projection} FROM read_csv('{quoted_path}', all_varchar=true, strict_mode=true, parallel=false)"
            )
            names = {col[0] for col in con.execute("DESCRIBE source").fetchall()}
            if not set(IDENTITY + FIELDS).issubset(names):
                raise ValueError("missing required audit fields")
            if con.execute(
                "SELECT count(*) FROM source WHERE try_cast(FlightDate AS DATE) IS NULL OR FlightDate NOT LIKE ? OR Reporting_Airline IS NULL OR Reporting_Airline NOT IN (SELECT unnest(?))",
                [month + "-%", list(NAMES)],
            ).fetchone()[0]:
                raise ValueError("invalid date or unreviewed carrier")
            numeric = [f for f in FIELDS if f != "CancellationCode"]
            projection = ", ".join(
                f'try_cast(nullif(trim("{f}"), \'\') AS DECIMAL(20,3)) AS "{f}"' for f in numeric
            )
            con.execute(
                f"CREATE VIEW numbers AS SELECT csv_row, Reporting_Airline, Origin, Dest, CancellationCode, {projection} FROM source"
            )
            expressions = _delay_rules("Dep", "DepartureDelayGroups") + _delay_rules(
                "Arr", "ArrivalDelayGroups"
            )
            expressions += [
                "CASE WHEN least(CRSElapsedTime,ActualElapsedTime,AirTime,TaxiOut,TaxiIn) < 0 THEN 'fail' WHEN CRSElapsedTime IS NULL AND ActualElapsedTime IS NULL AND AirTime IS NULL AND TaxiOut IS NULL AND TaxiIn IS NULL THEN 'unknown' ELSE 'pass' END",
                "CASE WHEN Flights IS NULL THEN 'unknown' WHEN Flights=1 THEN 'pass' ELSE 'fail' END",
                "CASE WHEN Cancelled IS NULL OR Cancelled NOT IN (0,1) THEN 'unknown' WHEN (Cancelled=1 AND CancellationCode IN ('A','B','C','D')) OR (Cancelled=0 AND (CancellationCode IS NULL OR trim(CancellationCode)='')) THEN 'pass' ELSE 'fail' END",
                "CASE WHEN DivAirportLandings IS NULL OR DivAirportLandings<>9 THEN 'na' WHEN Cancelled IS NULL OR Diverted IS NULL OR Cancelled NOT IN (0,1) OR Diverted NOT IN (0,1) THEN 'unknown' WHEN Cancelled=1 AND Diverted=0 THEN 'pass' ELSE 'fail' END",
            ]
            checks = ", ".join(
                f'{expression} AS "{rule}"' for rule, expression in zip(RULES, expressions, strict=True)
            )
            con.execute(
                f"CREATE TEMP TABLE audited AS SELECT csv_row, Reporting_Airline, {checks} FROM numbers"
            )
            counts = ", ".join(
                f"count(*) FILTER (WHERE \"{rule}\"='{status}')"
                for rule in RULES
                for status in ("pass", "fail", "unknown", "na")
            )
            grouped = con.execute(
                f"SELECT Reporting_Airline, count(*), {counts} FROM audited GROUP BY Reporting_Airline"
            ).fetchall()
            if sum(row[1] for row in grouped) > 3_000_000:
                raise ValueError("flight population exceeds bounds")
            result = {}
            for row in grouped:
                result[NAMES[row[0]]] = {
                    "airports": 0,
                    "checks": {
                        rule: dict(
                            zip(("pass", "fail", "unknown", "na"), row[2 + i * 4 : 6 + i * 4], strict=True)
                        )
                        for i, rule in enumerate(RULES)
                    },
                    "exceptions": [],
                }
            for carrier, count in con.execute(
                "SELECT Reporting_Airline, count(DISTINCT airport) FROM (SELECT Reporting_Airline, unnest([Origin, Dest]) AS airport FROM source) WHERE airport IS NOT NULL AND airport <> '' GROUP BY Reporting_Airline"
            ).fetchall():
                result[NAMES[carrier]]["airports"] = count
            selection = ", ".join(f'"{rule}"' for rule in RULES)
            where = " OR ".join(f"\"{rule}\" IN ('fail','unknown')" for rule in RULES)
            cursor = con.execute(
                f"SELECT csv_row, Reporting_Airline, {selection} FROM audited WHERE {where} ORDER BY csv_row"
            )
            while batch := cursor.fetchmany(2048):
                for row in batch:
                    result[NAMES[row[1]]]["exceptions"].append(
                        {
                            "csvRow": row[0],
                            "rules": {
                                rule: status
                                for rule, status in zip(RULES, row[2:], strict=True)
                                if status in ("fail", "unknown")
                            },
                        }
                    )
            return result
        finally:
            con.close()
