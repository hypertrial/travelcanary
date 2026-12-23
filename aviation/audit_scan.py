"""Independent DuckDB and Lean row-by-row audit of a BTS archive."""

from __future__ import annotations

import filecmp
import json
import re
import shutil
import subprocess
import tempfile
import zipfile
from pathlib import Path

import duckdb

from aviation.flights import NAMES

FIELDS = (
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
    "DivAirportLandings",
    "CarrierDelay",
    "WeatherDelay",
    "NASDelay",
    "SecurityDelay",
    "LateAircraftDelay",
)
IDENTITY = ("FlightDate", "Reporting_Airline", "Flight_Number_Reporting_Airline", "Origin", "Dest")
BINARY = Path(__file__).resolve().parents[1] / "proofs/.lake/build/bin/audit"


def scan(path: Path, month: str, exceptions: Path) -> dict[str, dict]:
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
        con = duckdb.connect(
            config={"threads": 1, "memory_limit": "800MB", "temp_directory": str(Path(tmp) / "spill")}
        )
        try:
            con.execute("SET enable_progress_bar=false")
            con.read_csv(str(csv_path), all_varchar=True, strict_mode=True, parallel=False).create_view("raw")
            available = {r[0] for r in con.execute("DESCRIBE raw").fetchall()}
            projected = ", ".join(f'"{f}"' for f in (*IDENTITY, *FIELDS) if f in available)
            con.execute(
                f"CREATE TABLE source AS SELECT row_number() OVER () + 1 AS csv_row, {projected} FROM raw",
            )
            columns = {r[1] for r in con.execute("PRAGMA table_info('source')").fetchall()}
            if not set(IDENTITY + FIELDS[:10] + FIELDS[11:]).issubset(columns):
                raise ValueError("missing required flight fields")
            if "DivAirportLandings" not in columns:
                con.execute('ALTER TABLE source ADD COLUMN "DivAirportLandings" VARCHAR')
            if con.execute(
                "SELECT count(*) FROM source WHERE try_cast(FlightDate AS DATE) IS NULL OR FlightDate NOT LIKE ?",
                [month + "-%"],
            ).fetchone()[0]:
                raise ValueError("invalid flight date or another month")
            if con.execute("SELECT count(*) FROM source").fetchone()[0] > 3_000_000:
                raise ValueError("flight population exceeds bounds")
            invalid = " OR ".join(
                f'''("{f}" IS NOT NULL AND trim("{f}") <> '' AND (NOT regexp_full_match(trim("{f}"), '[+-]?[0-9]+(\\.0{{1,3}})?') OR try_cast("{f}" AS DECIMAL(15,3)) IS NULL OR abs(try_cast("{f}" AS DECIMAL(15,3))) > 1000000))'''
                for f in FIELDS
            )
            if con.execute(f"SELECT count(*) FROM source WHERE {invalid}").fetchone()[0]:
                raise ValueError("noninteger or invalid audit field")
            nums = ", ".join(f'try_cast(nullif(trim("{f}"), \'\') AS BIGINT) AS "{f}"' for f in FIELDS)
            identity = ", ".join(f'"{f}"' for f in IDENTITY)
            con.execute(f"CREATE TABLE numbers AS SELECT csv_row, {identity}, {nums} FROM source")
            if con.execute(
                "SELECT count(*) FROM numbers WHERE Reporting_Airline IS NULL OR Reporting_Airline NOT IN (SELECT unnest(?))",
                [list(NAMES)],
            ).fetchone()[0]:
                raise ValueError("unreviewed reporting carrier")
            con.execute("""CREATE TABLE results AS SELECT *,
              CASE WHEN Cancelled NOT IN (0,1) OR Diverted NOT IN (0,1) OR Cancelled IS NULL OR Diverted IS NULL OR (Cancelled=1 AND Diverted=1) THEN 'unknown'
                   WHEN Cancelled=1 THEN 'cancelled' WHEN Diverted=1 THEN 'diverted'
                   WHEN ArrDelay IS NULL OR ArrDel15 IS NULL OR ArrDel15 NOT IN (0,1) OR (ArrDelay >= 15) <> (ArrDel15 = 1) THEN 'unknown'
                   WHEN ArrDel15=1 THEN 'late' ELSE 'on_time' END AS outcome
              FROM numbers""")
            checks = """CASE WHEN outcome NOT IN ('on_time','late') THEN 'na' WHEN DepDelay IS NULL OR ActualElapsedTime IS NULL OR CRSElapsedTime IS NULL THEN 'unknown' WHEN DepDelay + ActualElapsedTime - CRSElapsedTime = ArrDelay THEN 'pass' ELSE 'fail' END AS delay_check,
              CASE WHEN outcome NOT IN ('on_time','late') THEN 'na' WHEN ActualElapsedTime IS NULL OR AirTime IS NULL OR TaxiOut IS NULL OR TaxiIn IS NULL THEN 'unknown' WHEN AirTime + TaxiOut + TaxiIn = ActualElapsedTime THEN 'pass' ELSE 'fail' END AS elapsed_check,
              CASE WHEN outcome NOT IN ('on_time','late') OR ArrDelay < 15 THEN 'na' WHEN CarrierDelay IS NULL OR WeatherDelay IS NULL OR NASDelay IS NULL OR SecurityDelay IS NULL OR LateAircraftDelay IS NULL OR least(CarrierDelay,WeatherDelay,NASDelay,SecurityDelay,LateAircraftDelay) < 0 THEN 'unknown' WHEN CarrierDelay + WeatherDelay + NASDelay + SecurityDelay + LateAircraftDelay = ArrDelay THEN 'pass' ELSE 'fail' END AS cause_check"""
            con.execute(f"CREATE TABLE audited AS SELECT *, {checks} FROM results")
            # Compare entire ordered streams before reducing either one to counts.
            # COPY preserves the row order explicitly and avoids Python objects for every cell.
            fields = ", ".join(FIELDS)
            verdicts = ("outcome", "delay_check", "elapsed_check", "cause_check")
            for name, columns in (("inputs", fields), ("expected", ", ".join(verdicts))):
                con.sql(f"SELECT {columns} FROM audited ORDER BY csv_row").write_csv(
                    str(Path(tmp) / name), sep=" ", header=False, na_rep="x"
                )
            with (Path(tmp) / "inputs").open("rb") as inp, (Path(tmp) / "actual").open("wb") as actual:
                subprocess.run([str(BINARY)], stdin=inp, stdout=actual, check=True, timeout=600)
            if not filecmp.cmp(Path(tmp) / "expected", Path(tmp) / "actual", shallow=False):
                raise ValueError(f"SQL and Lean disagree in {month}")
            out = {}
            for code, outcome, delay, elapsed, cause, n, returns, zeros in con.execute("""
                SELECT Reporting_Airline,outcome,delay_check,elapsed_check,cause_check,count(*),
                countif(DivAirportLandings=9),countif(outcome='late' AND CarrierDelay=0 AND WeatherDelay=0
                AND NASDelay=0 AND SecurityDelay=0 AND LateAircraftDelay=0)
                FROM audited GROUP BY ALL ORDER BY ALL""").fetchall():
                result = out.setdefault(
                    NAMES[code],
                    {
                        **dict.fromkeys(
                            (
                                "scheduled",
                                "on_time",
                                "late",
                                "cancelled",
                                "diverted",
                                "unknown",
                                "code9",
                                "cause_zero",
                            ),
                            0,
                        ),
                        "checks": {
                            key: dict.fromkeys(("pass", "fail", "unknown", "na"), 0)
                            for key in ("delay_identity", "elapsed_identity", "cause_minutes")
                        },
                    },
                )
                result["scheduled"] += n
                result[outcome] += n
                result["code9"] += returns or 0
                result["cause_zero"] += zeros or 0
                for key, value in zip(result["checks"], (delay, elapsed, cause), strict=True):
                    result["checks"][key][value] += n
            with exceptions.open("w", encoding="utf-8") as exc:
                cursor = con.execute("""SELECT * FROM audited WHERE outcome='unknown' OR DivAirportLandings=9
                    OR delay_check IN ('fail','unknown') OR elapsed_check IN ('fail','unknown')
                    OR cause_check IN ('fail','unknown') ORDER BY csv_row""")
                while rows := cursor.fetchmany(1024):
                    for row in rows:
                        exc.write(
                            json.dumps(
                                dict(
                                    csvRow=row[0],
                                    month=month,
                                    date=row[1],
                                    carrier=row[2],
                                    flight=row[3],
                                    origin=row[4],
                                    destination=row[5],
                                    fields=dict(zip(FIELDS, row[6:22], strict=True)),
                                    sql=row[22:],
                                    lean=row[22:],
                                )
                            )
                            + "\n"
                        )
            return out
        finally:
            con.close()
