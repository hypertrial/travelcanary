"""Independent second reader, 36-month delay audit. Specification: ../ROWS.md. Usage: second_reader.py job.json"""
import csv
import hashlib
import json
import os
import re
import sys
from decimal import Decimal
from functools import lru_cache

READERS = "/Volumes/Mac SSD/hypertrial/output/bettong41-papers/readers"
VENV = READERS + "/bts-zip/.venv"  # pyarrow; dot-pdf's venv (same Python 3.13) supplies pymupdf

CARRIERS = {
    "ALASKA AIRLINES": "AS", "ALLEGIANT AIR": "G4", "AMERICAN AIRLINES": "AA", "DELTA AIR LINES": "DL",
    "ENDEAVOR AIR": "9E", "ENVOY AIR": "MQ", "FRONTIER AIRLINES": "F9", "HAWAIIAN AIRLINES": "HA",
    "JETBLUE AIRWAYS": "B6", "PSA AIRLINES": "OH", "REPUBLIC AIRWAYS": "YX", "SKYWEST AIRLINES": "OO",
    "SOUTHWEST AIRLINES": "WN", "SPIRIT AIRLINES": "NK", "UNITED AIRLINES": "UA",
}
CODES = set(CARRIERS.values())
MONTHS = "JANUARY FEBRUARY MARCH APRIL MAY JUNE JULY AUGUST SEPTEMBER OCTOBER NOVEMBER DECEMBER".split()

# Table dot field -> dot7a key
DOT = {"scheduled": "total_records", "on_time": "on_time", "cancelled": "cancelled", "diverted": "diverted"}
for field, key in (("carrier_delay", "air_carrier_delay"), ("weather", "extreme_weather_delay"),
                   ("nas", "national_aviation_system_delay"), ("security", "security_delay"),
                   ("late_aircraft", "late_arriving_aircraft_delay")):
    DOT[field] = key
    DOT[field + "_pct"] = "pct_" + key

CAUSES = ("carrierdelay", "weatherdelay", "nasdelay", "securitydelay", "lateaircraftdelay")
# table flight field -> bts.py field
RAW = {"cancelled": "cancelled", "diverted": "diverted", "arr_delay": "arr_delay", "arr_del15": "arr_del15",
       **dict(zip(CAUSES, ("carrier_delay", "weather_delay", "nas_delay", "security_delay", "late_aircraft_delay"))),
       "div_airport_landings": "div_airport_landings"}
FLIGHT_FIELDS = {"row", *RAW, "unattributed_minutes", "ambiguous"}
CASE_HEADER = b"unit_ref,table,row,field,value"  # worked-example files, ROWS.md section 7
NUMBER = re.compile(r"-?(\d+(\.\d*)?|\.\d+)", re.ASCII)

MONTH_CLAIMS = {"counts", "wide", "percentages", "cm-counts", "cm-late", "cm-zero", "rows-match",
                "cancelled-match", "diverted-match", "counts-net-zeros", "dotrows-dot"}
DAY_CLAIMS = {"day-counts", "day-late", "day-late-causes", "day-zero"}
CLAIMED_UNIT_CLAIMS = {"gap-zero", "gap-1", "gap-2", "gap-10-37", "table3"}
STUDY_CLAIMS = {"study-counts", "study-late", "study-zero", "dot-study", "excluded-share", "southwest-gap-sum",
                "subsets"}
CASE_CLAIMS = {
    "case-yx": "audit/2025/2025-09/YX", "case-delta": "audit/2024/2024-04/DL",
    **dict.fromkeys(("case-jetblue", "case-table4", "case-range", "case-substitute"), "audit/2025/2025-11/B6"),
    **dict.fromkeys(("case-southwest", "tolerance-percentage"), "audit/2026/2026-10/WN"),
    **dict.fromkeys(("tolerance-two-flights", "boundary-two-flights"), "audit/2025/2025-11/WN"),
}
DAY_COPY = {"day_counts": "days_counts", "day_late": "days_late", "day_late_causes": "days_late_causes",
            "day_zero": "days_zero"}
CM_COPY = {"cm_counts": "cms_counts", "cm_late": "cms_late", "cm_zero": "cms_zero"}


def dumps(value):
    return json.dumps(value, separators=(",", ":"))


def dot_text(field, printed):
    """Printed cell -> row text. The comma grouping is checked so that a stray footnote digit cannot pass."""
    if field.endswith("_pct"):
        match = re.fullmatch(r"(\d*\.\d\d)%?\**", printed, re.ASCII)
        if match:
            return ("0" if match[1].startswith(".") else "") + match[1]
    else:
        match = re.fullmatch(r"(\d{1,3}(,\d{3})+|\d+)\**", printed, re.ASCII)
        if match:
            return match[1].replace(",", "")
    raise ValueError(f"DOT {field}: unexpected cell {printed!r}")


@lru_cache(maxsize=1 << 16)
def number(text):
    if text == "":
        return None
    if not NUMBER.fullmatch(text):
        raise ValueError(f"not a number: {text!r}")
    return Decimal(text)


def derive(raw):
    """(unattributed_minutes, ambiguous) from the raw texts, ROWS.md section 4."""
    c, d, a, f = (number(raw[k]) for k in ("cancelled", "diverted", "arr_delay", "arr_del15"))
    causes = [number(raw[k]) for k in CAUSES]
    flown = c == 0 and d == 0
    ambiguous = (c not in (0, 1) or d not in (0, 1) or (c == 1 and d == 1)
                 or (flown and (a is None or f not in (0, 1) or (a >= 15) != (f == 1))))
    minutes = Decimal(0)
    if flown and a is not None and a >= 15 and f == 1 and all(k is not None and k >= 0 for k in causes):
        minutes = a - sum(causes)
    return f"{minutes:.2f}" if minutes else "0.00", "1" if ambiguous else "0"


def claimed_rows(lines, fields):
    """{(unit_ref, table): row} from claimed-values lines; empty or unlisted tables are skipped."""
    groups = {}
    for line in lines:
        unit, table, field, value = line["unit_ref"], line["table"], line["field"], line["value"]
        if table not in fields:  # "" (notes) is never a table
            continue
        if field not in fields[table] or field == "unit" or value is None:
            raise ValueError(f"claimed values: unexpected line {unit} {table}.{field}")
        if groups.setdefault((unit, table), {}).setdefault(field, value) != value:
            raise ValueError(f"claimed values disagree: {unit} {table} {field}")
    return {(unit, table): {f: unit if f == "unit" else group.get(f, "") for f in fields[table]}
            for (unit, table), group in groups.items()}


def case_rows(lines, fields):
    """{(unit_ref, table): [row, ...]} from one case file: one row per (unit_ref, table, row), nothing derived."""
    groups = {}
    for line in lines:
        unit, table, field = line["unit_ref"], line["table"], line["field"]
        if table not in fields:
            continue
        if field not in fields[table] or line["value"] is None:
            raise ValueError(f"case file: unexpected line {unit} {table}.{field}")
        group = groups.setdefault((unit, table, line["row"]), {})
        if group.setdefault(field, line["value"]) != line["value"]:
            raise ValueError(f"case file values disagree: {unit} {table} {line['row']} {field}")
    rows = {}
    for (unit, table, _), group in groups.items():
        rows.setdefault((unit, table), []).append({f: group.get(f, "") for f in fields[table]})
    return rows


def read_csv(path, columns):
    with open(path, encoding="utf-8", newline="") as f:
        reader = csv.DictReader(f, strict=True)
        if not set(columns) <= set(reader.fieldnames or ()):
            raise ValueError(f"{path}: unexpected CSV header {reader.fieldnames}")
        return list(reader)


def sort_sources(sources):
    """{kind: [source]} by first bytes, after checking every SHA-256."""
    kinds = {"dot": [], "bts": [], "claimed": [], "case": []}
    for s in sources:
        with open(s["path"], "rb") as f:
            head = f.readline(64)
            f.seek(0)
            if hashlib.file_digest(f, "sha256").hexdigest() != s["sha256"]:
                raise ValueError(f"SHA-256 mismatch for source {s['id']}")
        kind = ("case" if head.rstrip(b"\r\n") == CASE_HEADER else "dot" if head.startswith(b"%PDF")
                else "bts" if head.startswith(b"PK\x03\x04") else "claimed")
        kinds[kind].append(s)
    return kinds


def main(job_path):
    with open(job_path, encoding="utf-8") as f:
        job = json.load(f)
    fields = {t["id"]: [x["id"] for x in t["fields"]] for t in job["tables"]}
    claims = [c["id"] for c in job["claims"]]
    years_wanted = "period" in claims
    study_wanted = bool(STUDY_CLAIMS.intersection(claims))
    sources = sort_sources(job["sources"])

    with open(job["output"], "w", encoding="utf-8") as out:
        def emit(unit, table, sha, rows):
            if table not in fields:
                return
            if any(set(r) != set(fields[table]) for r in rows):
                raise ValueError(f"{table}: fields differ from job.json")
            for i in range(0, len(rows), 1000):
                out.write(dumps({"rows": [unit, table, sha, rows[i:i + 1000]]}) + "\n")

        def write_pairs(claim, units):
            for i in range(0, len(units), 1000):
                out.write(dumps({"pairs": [claim, units[i:i + 1000]]}) + "\n")

        if sources["case"]:
            if sources["dot"] or sources["bts"] or sources["claimed"]:
                raise ValueError("case files mixed with other sources")
            units = {}
            for source in sources["case"]:
                lines = read_csv(source["path"], CASE_HEADER.decode().split(","))
                units.update(dict.fromkeys(x["unit_ref"] for x in lines))
                for (unit, table), rows in case_rows(lines, fields).items():
                    emit(unit, table, source["sha256"], rows)
            for claim in claims:
                write_pairs(claim, list(units))
            return

        if len(sources["claimed"]) != 1:
            raise ValueError(f"expected one claimed-values file, got {len(sources['claimed'])}")

        import bts
        import dot7a

        # DOT
        dot_months, carrier_months = set(), []
        for pdf in sources["dot"]:
            printed = dot7a.read_notes(pdf["path"], pdf["sha256"])["month"]
            match = re.fullmatch(r"([A-Z]+) (\d{4})", printed)
            if not match or match[1] not in MONTHS:
                raise ValueError(f"Table 7A month line {printed!r}")
            month = f"{match[2]}-{MONTHS.index(match[1]) + 1:02d}"
            if month in dot_months:
                raise ValueError(f"two PDFs of {month}")
            dot_months.add(month)
            seen = set()
            for row in dot7a.read(pdf["path"], pdf["sha256"]):
                if row["kind"] == "total":
                    continue
                name = re.sub(r"[\s\d*]+$", "", row["carrier"])
                if name not in CARRIERS or name in seen:
                    raise ValueError(f"{month}: unknown or repeated carrier {row['carrier']!r}")
                seen.add(name)
                carrier = CARRIERS[name]
                unit = f"audit/{month[:4]}/{month}/{carrier}"
                carrier_months.append(unit)
                values = {field: dot_text(field, row[key]) for field, key in DOT.items()}
                emit(unit, "dot", pdf["sha256"], [values])
                record = {**values, "unit": unit, "carrier": carrier, "month": month}
                for target in (unit, *([f"audit/{month[:4]}"] if years_wanted else ()),
                               *(["audit"] if study_wanted else ())):
                    emit(target, "dotrows", pdf["sha256"], [record])

        # BTS: one extra column requested from the unchanged reader
        bts.FIELDS["div_airport_landings"] = "DivAirportLandings"
        names = ("line", "flight_date", "airline", *RAW.values())
        flights_wanted = "flight" in fields
        if flights_wanted and set(fields["flight"]) != FLIGHT_FIELDS:
            raise ValueError("flight: fields differ from job.json")
        bts_months, days = set(), set()
        for zipped in sources["bts"]:
            month, pending = None, {}  # pending: unit -> serialised rows, at most 1000 each, one ZIP at a time

            def flush(unit):
                out.write(f'{{"rows":[{dumps(unit)},"flight",{dumps(zipped["sha256"])},'
                          f'[{",".join(pending.pop(unit))}]]}}\n')

            for batch in bts.flights(zipped["path"], zipped["sha256"]):
                for line, date, airline, *values in zip(*(batch.column(n).to_pylist() for n in names)):
                    if not re.fullmatch(r"\d{4}-\d\d-\d\d", date, re.ASCII) or airline not in CODES:
                        raise ValueError(f"line {line}: unexpected date or carrier {date!r} {airline!r}")
                    if month is None:
                        month = date[:7]
                        if month in bts_months:
                            raise ValueError(f"two ZIPs of {month}")
                        bts_months.add(month)
                    if date[:7] != month:
                        raise ValueError(f"line {line}: {date} in the ZIP of {month}")
                    row = dict(zip(RAW, values))
                    row["unattributed_minutes"], row["ambiguous"] = derive(row)
                    row["row"] = str(line - 1)
                    unit = f"audit/{month[:4]}/{month}/{airline}/{date}"
                    days.add(unit)
                    if flights_wanted:
                        held = pending.setdefault(unit, [])
                        held.append(dumps(row))
                        if len(held) == 1000:
                            flush(unit)
            if month is None:
                raise ValueError("a ZIP without records has no month")
            for unit in list(pending):
                flush(unit)
        if dot_months != bts_months:
            raise ValueError(f"months with only a PDF or only a ZIP: {sorted(dot_months ^ bts_months)}")

        # claimed values, copied
        claimed = sources["claimed"][0]
        lines = read_csv(claimed["path"], ("claim_id", "unit_ref", "table", "field", "value"))
        grouped = {}
        for (unit, table), row in claimed_rows(lines, fields).items():
            grouped.setdefault((unit, table), []).append(row)
            if table in DAY_COPY:
                grouped.setdefault((unit.rsplit("/", 1)[0], DAY_COPY[table]), []).append(row)
            if table in CM_COPY:
                if years_wanted and table != "cm_zero":  # no year claim reads cm_zero
                    grouped.setdefault((unit.rsplit("/", 2)[0], CM_COPY[table]), []).append(row)
                if study_wanted:
                    grouped.setdefault(("audit", CM_COPY[table]), []).append(row)
            if table == "implied" and study_wanted:
                grouped.setdefault(("audit", "study_implied"), []).append({"unit": unit, "gap": row["gap"]})
        for (unit, table), rows in grouped.items():
            emit(unit, table, claimed["sha256"], rows)

        # pairs
        for claim in claims:
            if claim in DAY_CLAIMS:
                units = sorted(days)
            elif claim in MONTH_CLAIMS:
                units = carrier_months
            elif claim in CLAIMED_UNIT_CLAIMS:
                units = list(dict.fromkeys(x["unit_ref"] for x in lines if x["claim_id"] == claim and x["table"]))
            elif claim == "period":
                units = [f"audit/{year}" for year in sorted({m[:4] for m in dot_months})]
            elif claim in STUDY_CLAIMS:
                units = ["audit"]
            elif claim in CASE_CLAIMS:
                units = [CASE_CLAIMS[claim]]
            else:
                raise ValueError(f"unknown claim {claim!r}")
            write_pairs(claim, units)


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit("usage: python3 second_reader.py job.json")
    if os.path.realpath(sys.prefix) != os.path.realpath(VENV):
        os.execv(VENV + "/bin/python", [VENV + "/bin/python", "-B", os.path.abspath(__file__), sys.argv[1]])
    sys.dont_write_bytecode = True
    sys.path += [READERS + "/bts-zip", READERS + "/dot-pdf",
                 READERS + "/dot-pdf/.venv/lib/python3.13/site-packages"]
    main(sys.argv[1])
