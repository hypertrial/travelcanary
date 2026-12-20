"""Independent SQL cross-check of the frozen flight investigation."""

import csv
import shutil
import tempfile
import zipfile
from decimal import Decimal
from pathlib import Path

import duckdb

from .archive import months

PERIOD = months("2026-10", 8)
CAUSES = ("CarrierDelay", "WeatherDelay", "NASDelay", "SecurityDelay", "LateAircraftDelay")


def inspect_archive(path, month):
    """Aggregate recorded flight fields without the production flight parser."""
    with zipfile.ZipFile(path) as archive, tempfile.TemporaryDirectory(prefix="canary-independent-") as tmp:
        entries = archive.infolist()
        candidates = [e for e in entries if e.filename.lower().endswith(".csv") and not e.is_dir()]
        if len(entries) > 100 or len(candidates) != 1:
            raise ValueError("Unexpected independent archive layout")
        member = candidates[0]
        if (
            member.flag_bits & 1
            or member.file_size > 3_000_000_000
            or member.file_size > max(100_000_000, member.compress_size * 300)
        ):
            raise ValueError("Independent archive exceeds bounds")
        target = Path(tmp) / "source.csv"
        with archive.open(member) as source, target.open("wb") as out:
            shutil.copyfileobj(source, out, length=1024 * 1024)
        with target.open(newline="", encoding="utf-8-sig") as source:
            headers = next(csv.reader(source))
        required = {
            "FlightDate",
            "Reporting_Airline",
            "Flight_Number_Reporting_Airline",
            "Origin",
            "Dest",
            "ArrDelay",
            "ArrDel15",
            "Cancelled",
            "Diverted",
            "DivAirportLandings",
            *CAUSES,
        }
        if not required.issubset(headers) or len(set(headers)) != len(headers):
            raise ValueError("Independent input schema invalid")
        with duckdb.connect(
            ":memory:",
            config={"threads": 1, "memory_limit": "256MB", "temp_directory": str(Path(tmp) / "spill")},
        ) as db:
            db.execute(
                "CREATE TABLE flights AS SELECT * FROM read_csv(?, all_varchar=true, nullstr='', strict_mode=true)",
                [str(target)],
            )
            late = "TRY_CAST(ArrDelay AS DECIMAL(18,3))"
            flag = "TRY_CAST(ArrDel15 AS INTEGER)"
            zero = " AND ".join(f'TRY_CAST("{c}" AS DECIMAL(18,3)) = 0' for c in CAUSES)
            missing = " OR ".join(f'TRY_CAST("{c}" AS DECIMAL(18,3)) IS NULL' for c in CAUSES)
            negative = " OR ".join(f'TRY_CAST("{c}" AS DECIMAL(18,3)) < 0' for c in CAUSES)
            malformed = " OR ".join(
                f'("{c}" IS NOT NULL AND TRY_CAST("{c}" AS DECIMAL(18,3)) IS NULL)' for c in CAUSES
            )
            if db.execute(f"SELECT count(*) FROM flights WHERE {malformed}").fetchone()[0]:
                raise ValueError("Malformed cause value")
            invalid = db.execute(
                f"""SELECT count(*) FROM flights WHERE FlightDate IS NULL OR left(FlightDate,7) <> ? OR Reporting_Airline IS NULL OR TRY_CAST(Cancelled AS INTEGER) NOT IN (0,1) OR TRY_CAST(Cancelled AS INTEGER) IS NULL OR TRY_CAST(Diverted AS INTEGER) NOT IN (0,1) OR TRY_CAST(Diverted AS INTEGER) IS NULL OR (TRY_CAST(Cancelled AS INTEGER)=1 AND TRY_CAST(Diverted AS INTEGER)=1) OR (TRY_CAST(Cancelled AS INTEGER)=0 AND TRY_CAST(Diverted AS INTEGER)=0 AND ({late} IS NULL OR {flag} IS NULL OR {flag} NOT IN (0,1) OR ({late} >= 15) <> ({flag}=1)))""",
                [month],
            ).fetchone()[0]
            if invalid:
                raise ValueError(f"Independent flight classification invalid for {month}: {invalid}")
            eligible = f"TRY_CAST(Cancelled AS INTEGER)=0 AND TRY_CAST(Diverted AS INTEGER)=0 AND {late} >= 15 AND {flag}=1"
            if db.execute(f"SELECT count(*) FROM flights WHERE {eligible} AND ({negative})").fetchone()[0]:
                raise ValueError("Negative cause values")
            result = db.execute(
                f"""SELECT Reporting_Airline, count(*) FILTER (WHERE {eligible}), count(*) FILTER (WHERE {eligible} AND {zero}), count(*) FILTER (WHERE {eligible} AND ({missing})), count(*) FILTER (WHERE {eligible} AND {zero} AND TRY_CAST(DivAirportLandings AS INTEGER)=9), coalesce(sum({late}) FILTER (WHERE {eligible} AND {zero}),0) FROM flights GROUP BY 1"""
            ).fetchall()
            featured = (
                db.execute(
                    """SELECT ArrDelay, CarrierDelay, WeatherDelay, NASDelay, SecurityDelay, LateAircraftDelay, DivAirportLandings FROM flights WHERE FlightDate='2026-06-01' AND Reporting_Airline='WN' AND Flight_Number_Reporting_Airline='247' AND Origin='LAS' AND Dest='SNA' """
                ).fetchall()
                if month == "2026-06"
                else []
            )
            return {row[0]: row[1:] for row in result}, featured


def crosscheck(store, study):
    totals = {"zero": 0, "late": 0, "minutes": 0, "peerZero": 0, "peerLate": 0, "peerMissing": 0}
    for month in PERIOD:
        source = store.editions(month, "flights")
        if not source:
            raise ValueError(f"Missing independent flight archive {month}")
        groups, featured = inspect_archive(store.original(source[0]["sha"]), month)
        rows = [r for r in study["rows"] if r["month"] == month]
        if {r["code"] for r in rows} != set(groups):
            raise ValueError(f"Independent carrier population differs for {month}")
        for row in rows:
            eligible, zero, missing, returns, minutes = groups[row["code"]]
            if not row["matched"] or row["impliedLate"] != eligible or row["zero"] != zero:
                raise ValueError(f"Independent flight totals differ for {month} {row['code']}")
            if row["code"] == "WN":
                witnesses = [
                    f
                    for f in study["flights"]
                    if f["date"][:7] == month and f["carrier"] == "WN" and "cause_minutes_zero" in f["issues"]
                ]
                if len(witnesses) != zero or any(
                    f["divAirportLandings"] != "9"
                    or "air_return_code_9_without_cancellation_or_diversion" not in f["issues"]
                    for f in witnesses
                ):
                    raise ValueError("Independent return witnesses differ")
                if returns != zero:
                    raise ValueError("Southwest zero records lack return code 9")
                totals["zero"] += zero
                totals["late"] += eligible
                totals["minutes"] += minutes
            else:
                totals["peerZero"] += zero
                totals["peerLate"] += eligible
                totals["peerMissing"] += missing
        if month == "2026-06":
            f = study["feature"]["flight"]
            expected = (f["arrivalDelay"], *(f["causeMinutes"][c] for c in CAUSES), f["divAirportLandings"])
            if len(featured) != 1 or any(
                Decimal(a) != Decimal(b) for a, b in zip(featured[0], expected, strict=True)
            ):
                raise ValueError("Independent featured flight differs")
    if any(totals[k] != study["feature"][k] for k in totals):
        raise ValueError("Independent featured comparison differs")
    return totals
