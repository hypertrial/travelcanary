"""Airport table extraction with explicitly provisional flight comparisons."""

import re
import subprocess
import tempfile
import zipfile
from fractions import Fraction
from pathlib import Path

import duckdb

from .flights import NAMES
from .reports import MONTHS


def _published(text, month):
    date = f"{MONTHS[int(month[-2:]) - 1]} {month[:4]}"
    cells = []
    found = set()
    for page in text.split("\f"):
        match = re.search(r"TABLE\s+(2A|3|4|5)\.", page, re.I)
        if (
            not match
            or "REPORTING OPERATING CARRIER" not in page.upper()
            or "TABLE OF CONTENTS" in page.upper()
        ):
            continue
        table = match.group(1).upper()
        if date not in " ".join(page.upper().split()):
            raise ValueError(f"table {table} has unexpected month")
        found.add(table)
        lines = page.splitlines()
        if table == "5":
            pattern = r"\(([A-Z]{3})\)\s+(\d+\.\d)(?:\s+(\d+\.\d))?\s+([\d,]+)\s+([\d,]+)"
            for line in lines:
                for airport, arr, dep, an, dn in re.findall(pattern, line):
                    if not dep:
                        if int(dn) == 0 and int(an) > 0:
                            dep = None
                        elif int(an) == 0 and int(dn) > 0:
                            arr, dep = None, arr
                        else:
                            raise ValueError("Ambiguous blank airport percentage")
                    for metric, val in (
                        ("arrival_pct", arr),
                        ("departure_pct", dep),
                        ("arrival_count", an),
                        ("departure_count", dn),
                    ):
                        cells.append(
                            (
                                table,
                                "TOTAL",
                                airport,
                                None,
                                metric,
                                val.replace(",", "") if val is not None else None,
                            )
                        )
            continue
        header = next(
            (
                line.split()
                for line in lines
                if len(re.findall(r"\b[A-Z]{3}\b", line)) >= 5
                and not re.search(r"TABLE|CARRIER|AIRPORT|SCHEDULED", line)
            ),
            None,
        )
        if not header:
            raise ValueError(f"table {table} airport header unavailable")
        airports = [v for v in header if re.fullmatch(r"[A-Z]{3}", v)]
        for line in lines:
            if table == "2A":
                m = re.fullmatch(r"\s*([A-Z][A-Z .-]*?)(?:\d+)?\s+((?:[\d,]+\s+\d+\.\d\s*)+)\s*", line)
                if not m:
                    continue
                carrier, values = m.group(1).strip(), m.group(2).replace(",", "").split()
                if carrier not in NAMES.values() and carrier != "TOTAL":
                    continue
                if len(values) != 2 * len(airports):
                    raise ValueError("table 2A row width mismatch")
                for i, airport in enumerate(airports):
                    cells.extend(
                        (table, carrier, airport, None, metric, values[2 * i + j])
                        for j, metric in enumerate(("arrival_count", "arrival_pct"))
                    )
            else:
                m = re.fullmatch(r"\s*(\d{4}-\d{4}|TOTAL)\s+((?:\d+\.\d\s*)+)\s*", line)
                if not m:
                    continue
                slot, values = m.group(1), m.group(2).split()
                # The final column is a combined-airport total, not an airport code.
                if len(values) not in (len(airports), len(airports) + 1):
                    raise ValueError(f"table {table} row width mismatch")
                columns = airports + (["ALL30"] if len(values) > len(airports) else [])
                for airport, val in zip(columns, values, strict=True):
                    cells.append(
                        (
                            table,
                            "TOTAL",
                            airport,
                            slot,
                            "arrival_pct" if table == "3" else "departure_pct",
                            val,
                        )
                    )
    if found != {"2A", "3", "4", "5"}:
        raise ValueError("missing airport tables")
    return cells


def airport_cells(month: str, pdf: Path, archive: Path) -> list[dict]:
    if not re.fullmatch(r"20\d\d-(0[1-9]|1[0-2])", month):
        raise ValueError("invalid month")
    text = subprocess.run(
        ["pdftotext", "-layout", str(pdf), "-"], check=True, capture_output=True, timeout=60
    ).stdout.decode("utf-8", "strict")
    published = _published(text, month)
    with zipfile.ZipFile(archive) as z, tempfile.TemporaryDirectory() as tmp:
        infos = [i for i in z.infolist() if i.filename.lower().endswith(".csv") and not i.is_dir()]
        if len(infos) != 1 or infos[0].file_size > 3_000_000_000 or infos[0].flag_bits & 1:
            raise ValueError("unexpected flight archive")
        path = Path(tmp) / "flights.csv"
        with z.open(infos[0]) as src, path.open("wb") as dst:
            import shutil

            shutil.copyfileobj(src, dst)
        with duckdb.connect(
            ":memory:",
            config={"threads": 1, "memory_limit": "600MB", "temp_directory": str(Path(tmp) / "spill")},
        ) as db:
            db.execute("SET enable_progress_bar=false")
            db.execute(
                """CREATE TEMP TABLE f AS SELECT FlightDate, Reporting_Airline, Dest, Origin,
                    CRSArrTime, CRSDepTime, ArrDel15, DepDel15, Cancelled, Diverted
                    FROM read_csv(?, all_varchar=true,strict_mode=true)""",
                [str(path)],
            )
            if db.execute(
                "SELECT count(*) FROM f WHERE FlightDate IS NULL OR substr(FlightDate,1,7) != ?", [month]
            ).fetchone()[0]:
                raise ValueError("flight month mismatch")
            grouped = {}
            for direction, airport_col, time_col, flag, table in (
                ("arrival", "Dest", "CRSArrTime", "ArrDel15", "3"),
                ("departure", "Origin", "CRSDepTime", "DepDel15", "4"),
            ):
                airports = {a for t, _, a, _, _, _ in published if t == table and a != "ALL30"}
                if len(airports) != 30:
                    raise ValueError(f"Incomplete table {table} airport set")
                excluded = "Cancelled=1 OR Diverted=1" if direction == "arrival" else "Cancelled=1"
                query = f"""WITH base AS (SELECT Reporting_Airline, {airport_col} airport,
                cast({time_col} AS INTEGER) AS tm,
                CASE WHEN {excluded} THEN 1 ELSE cast({flag} AS INTEGER) END delayed FROM f)
                SELECT Reporting_Airline,airport,CASE WHEN tm BETWEEN 600 AND 2259 THEN tm//100 ELSE 23 END,
                count(*),coalesce(countif(delayed=0),0),countif(delayed IS NULL OR delayed NOT IN (0,1)),
                countif(tm IS NULL OR tm NOT BETWEEN 0 AND 2400 OR tm%100>59) FROM base GROUP BY ALL"""
                for code, airport, hour, n, on, unknown, bad in db.execute(query).fetchall():
                    if bad or code not in NAMES:
                        raise ValueError("Invalid scheduled time or carrier")
                    slot = "2300-0559" if hour == 23 else f"{hour:02d}00-{hour:02d}59"
                    for carrier, location, period in [
                        (NAMES[code], airport, None),
                        ("TOTAL", airport, None),
                        ("TOTAL", airport, slot),
                        ("TOTAL", airport, "TOTAL"),
                    ] + (
                        [("TOTAL", "ALL30", slot), ("TOTAL", "ALL30", "TOTAL")] if airport in airports else []
                    ):
                        key = (direction, carrier, location, period)
                        a, b, c = grouped.get(key, (0, 0, 0))
                        grouped[key] = (a + n, b + on, c + unknown)
    output = []
    for table, carrier, airport, slot, metric, value in published:
        direction = metric.split("_")[0]
        n, on, unknown = grouped.get((direction, carrier, airport, slot), (0, 0, 0))
        is_count = metric.endswith("count")
        p = int(value) if is_count else value
        computed = n if is_count else str(Fraction(100 * on, n)) if n and not unknown else None
        # Published airport populations and revised editions require independent validation.
        detail = {
            "airport": airport,
            "time": slot,
            "archiveCount": n,
            "knownOnTime": on,
            "unknown": unknown,
            "coverageGap": "Airport population and report revision alignment not independently validated; comparison is provisional.",
        }
        if p is None:
            status = "UNAVAILABLE"
        elif is_count:
            status = "SAT" if n == p else "UNSAT"
        elif n:
            low, high = Fraction(100 * on, n), Fraction(100 * (on + unknown), n)
            target = Fraction(value)
            status = (
                "UNSAT"
                if high < target - Fraction(1, 20) or low > target + Fraction(1, 20)
                else "UNKNOWN"
                if unknown
                else "SAT"
            )
        else:
            status = "UNKNOWN"
        output.append(
            dict(
                carrier=carrier,
                table=table,
                metric=metric,
                published=p,
                computed=computed,
                status=status,
                detail=detail,
            )
        )
    return output
