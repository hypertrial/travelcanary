"""Strict dual-extractor reader for DOT operating carrier delay tables."""

from __future__ import annotations

import re
import subprocess
from fractions import Fraction
from pathlib import Path

FIELDS = (
    "scheduled",
    "on_time",
    "on_time_pct",
    "cancelled",
    "cancelled_pct",
    "diverted",
    "diverted_pct",
    "carrier_delay",
    "carrier_delay_pct",
    "weather",
    "weather_pct",
    "nas",
    "nas_pct",
    "security",
    "security_pct",
    "late_aircraft",
    "late_aircraft_pct",
)
MONTHS = (
    "JANUARY",
    "FEBRUARY",
    "MARCH",
    "APRIL",
    "MAY",
    "JUNE",
    "JULY",
    "AUGUST",
    "SEPTEMBER",
    "OCTOBER",
    "NOVEMBER",
    "DECEMBER",
)


# Reviewed ATCR Table 7A column order. Line breaks may occur between words.
HEADER = (
    r"CARRIER\s*\d*\s+TOTAL\s+RECORDS\s+ON\s+TIME\s+%\s+ON\s+TIME\s+"
    r"CANCELLED\s+%\s+CANCELLED\s+DIVERTED\s+%\s+DIVERTED\s+"
    r"AIR\s+CARRIER\s+DELAY\s+%\s+AIR\s+CARRIER\s+DELAY\s+"
    r"EXTREME\s+WEATHER\s+DELAY\s+%\s+EXTREME\s+WEATHER\s+DELAY\s+"
    r"NATIONAL\s+AVIATION\s+SYSTEM\s+DELAY\s+%\s+NATIONAL\s+AVIATION\s+SYSTEM\s+DELAY\s+"
    r"SECURITY\s+DELAY\s+%\s+SECURITY\s+DELAY\s+"
    r"LATE\s+ARRIVING\s+AIRCRAFT\s+DELAY\s+%\s+LATE\s+ARRIVING\s+AIRCRAFT\s+DELAY"
)


HEADER_COLUMNS = (
    ("TOTAL", "RECORDS"),
    ("ON", "TIME"),
    ("%", "ON", "TIME"),
    ("CANCELLED",),
    ("%", "CANCELLED"),
    ("DIVERTED",),
    ("%", "DIVERTED"),
    ("AIR", "CARRIER", "DELAY"),
    ("%", "AIR", "CARRIER", "DELAY"),
    ("EXTREME", "WEATHER", "DELAY"),
    ("%", "EXTREME", "WEATHER", "DELAY"),
    ("NATIONAL", "AVIATION", "SYSTEM", "DELAY"),
    ("%", "NATIONAL", "AVIATION", "SYSTEM", "DELAY"),
    ("SECURITY", "DELAY"),
    ("%", "SECURITY", "DELAY"),
    ("LATE", "ARRIVING", "AIRCRAFT", "DELAY"),
    ("%", "LATE", "ARRIVING", "AIRCRAFT", "DELAY"),
)


def _positioned_header(lines: list[str], row: str, labels=HEADER_COLUMNS) -> bool:
    # Anchor columns to the first numeric row. Each header word must fall in a
    # single column and each column must match its reviewed label exactly.
    parts = list(re.finditer(r"(?<!\S)[\d,]+(?:\.\d+)?(?!\S)", row))
    if len(parts) != len(labels):
        return False
    anchors = [(part.start() + part.end()) / 2 for part in parts]
    starts = [i for i, line in enumerate(lines) if re.search(r"\bCARRIER\d*\b", line)]
    if not starts:
        return False
    # The first line containing CARRIER may be the table title. Use the final
    # candidate that precedes all headings, and do not accept unknown words.
    for start in reversed(starts):
        columns = [[] for _ in anchors]
        valid = True
        for line in lines[start:]:
            for token in re.finditer(r"%|[A-Za-z]+(?:\d+)?", line):
                word = token.group().upper()
                center = (token.start() + token.end()) / 2
                if center < (anchors[0] + anchors[1]) / 2 and word.startswith("CARRIER"):
                    continue
                index = min(range(len(anchors)), key=lambda i: abs(anchors[i] - center))
                if word not in labels[index]:
                    valid = False
                    break
                columns[index].append(word)
            if not valid:
                break
        if valid and all(tuple(value) == expected for value, expected in zip(columns, labels, strict=True)):
            return True
    return False


def _read_table(text: str, month: str) -> list[dict]:
    if not re.fullmatch(r"20\d\d-(0[1-9]|1[0-2])", month) or month >= "2027-01":
        raise ValueError("unsupported flight month or reporting policy")
    expected = f"{MONTHS[int(month[-2:]) - 1]} {month[:4]}"
    pages = [
        (i, p)
        for i, p in enumerate(text.split("\f"), 1)
        if re.search(r"TABLE\s+7A\.", p, re.IGNORECASE)
        and "CAUSES OF DELAY" in p.upper()
        and expected in p.upper()
    ]
    if len(pages) != 1:
        raise ValueError("expected exactly one dated table 7A")
    page_number, page = pages[0]
    if "REPORTING OPERATING CARRIER" not in page.upper():
        raise ValueError("unexpected table population")
    row_pattern = re.compile(r"\s*[A-Z][A-Z .\-]+?(?:\d)?\s+(?:[\d,]+(?:\.\d+)?\s+){16}[\d,]+(?:\.\d+)?\s*")
    lines = page.splitlines()
    first_row = next((i for i, line in enumerate(lines) if row_pattern.fullmatch(line)), None)
    if first_row is None:
        raise ValueError("unrecognized or reordered table 7A headers")
    header_lines = lines[:first_row]
    if not re.search(HEADER, "\n".join(header_lines), re.IGNORECASE) and not _positioned_header(
        header_lines, lines[first_row]
    ):
        raise ValueError("unrecognized or reordered table 7A headers")
    rows = []
    for line in lines[first_row:]:
        match = re.fullmatch(
            r"\s*([A-Z][A-Z .\-]+?)(?:\d)?\s+((?:[\d,]+(?:\.\d+)?\s+){16}[\d,]+(?:\.\d+)?)\s*", line
        )
        if not match:
            continue
        name = match.group(1).strip()
        values = match.group(2).replace(",", "").split()
        try:
            row = {
                key: (
                    f"{int(value.split('.')[0])}.{value.split('.')[1]}"
                    if key.endswith("_pct") and re.fullmatch(r"\d+\.\d{2}", value)
                    else int(value)
                    if not key.endswith("_pct") and value.isdigit()
                    else (_ for _ in ()).throw(ValueError())
                )
                for key, value in zip(FIELDS, values, strict=True)
            }
        except ValueError as exc:
            raise ValueError("unrecognized 7A numeric format") from exc
        row["page"] = page_number
        row["month"] = month
        row["carrier"] = name
        rows.append(row)
    total = [r for r in rows if r["carrier"] == "TOTAL"]
    carriers = [r for r in rows if r["carrier"] != "TOTAL"]
    if len(total) != 1 or len(carriers) < 5 or len({r["carrier"] for r in carriers}) != len(carriers):
        raise ValueError("incomplete or duplicate carrier rows")
    for key in ("scheduled", "on_time", "cancelled", "diverted"):
        if sum(r[key] for r in carriers) != total[0][key]:
            raise ValueError("carrier totals do not reconcile")
    return carriers


def _read_reliability(text: str, month: str, table: str) -> dict[str, dict]:
    expected = f"{MONTHS[int(month[-2:]) - 1]} {month[:4]}"
    pages = [
        (i, p)
        for i, p in enumerate(text.split("\f"), 1)
        if re.search(r"TABLE\s+" + table + r"\.", p, re.IGNORECASE)
        and "REPORTING OPERATING CARRIER" in p.upper()
        and expected in p.upper()
    ]
    if len(pages) != 1:
        raise ValueError(f"expected exactly one dated operating carrier table {table}")
    page, body = pages[0]
    pattern = (
        r"\s*([A-Z][A-Z .\-]+?)(?:\d)?\s+([\d,]+)\s+([\d,]+)\s+([\d,]+)\s+(\d+\.\d)\s+(\d+)\s*"
        if table == "6A"
        else r"\s*([A-Z][A-Z .\-]+?)(?:\d)?\s+([\d,]+)\s+(\d+\.\d)\s+(\d+)\s*"
    )
    labels = (
        ["NUMBER OF AIRPORTS REPORTED", "PERCENT OF ON-TIME ARRIVALS", "RANK"]
        if table == "1A"
        else [
            "NUMBER OF AIRPORTS REPORTED",
            "FLIGHT OPERATIONS SCHEDULED",
            "FLIGHT OPERATIONS CANCELLED",
            "PERCENT OF OPERATIONS CANCELLED",
            "RANK",
        ]
    )
    lines = body.splitlines()
    first = next((i for i, line in enumerate(lines) if re.fullmatch(pattern, line)), None)
    if first is None:
        raise ValueError(f"missing rows in table {table}")
    header = [re.sub(r"AT ALL US AIRPORTS", "                  ", line.upper()) for line in lines[:first]]
    flat = " ".join(" ".join(header).split())
    ordered = re.search(r"\bCARRIER\d* " + " ".join(labels) + r"$", flat)
    columns = [tuple(label.replace("-", " ").split()) for label in labels]
    if not ordered and not _positioned_header(header, lines[first], columns):
        raise ValueError(f"unrecognized table {table} headers")
    rows = {}
    for line in lines[first:]:
        match = re.fullmatch(pattern, line)
        if not match:
            continue
        name = match.group(1).strip()
        if name in rows:
            raise ValueError("duplicate carrier in reliability table")
        parts = match.groups()[1:]
        if table == "1A":
            rows[name] = {"on_time_pct": parts[1], "on_time_rank": int(parts[2]), "on_time_page": page}
        else:
            rows[name] = {
                "scheduled": int(parts[1].replace(",", "")),
                "cancelled": int(parts[2].replace(",", "")),
                "cancelled_pct": parts[3],
                "cancelled_rank": int(parts[4]),
                "cancelled_page": page,
            }
    if len(rows) < 5:
        raise ValueError(f"incomplete table {table}")
    return rows


def _read_all(text: str, month: str) -> list[dict]:
    rows = _read_table(text, month)
    tables = {}
    for table in ("1A", "6A"):
        try:
            tables[table] = _read_reliability(text, month, table)
        except ValueError:
            tables[table] = None
    names = {r["carrier"] for r in rows}
    for row in rows:
        name = row["carrier"]
        reliability = {}
        for table, label in (("1A", "on_time"), ("6A", "cancelled")):
            entries = tables[table]
            if entries is None:
                status = "UNAVAILABLE"
            elif set(entries) != names or name not in entries:
                status = "UNKNOWN"
            elif table == "6A" and (
                entries[name]["scheduled"] != row["scheduled"]
                or entries[name]["cancelled"] != row["cancelled"]
            ):
                status = "UNKNOWN"
                reliability.update(entries[name])
            else:
                status = "AVAILABLE"
                reliability.update(entries[name])
            reliability[label + "_source_status"] = status
        row["reliability"] = reliability
    if any(row["reliability"]["cancelled_source_status"] == "UNKNOWN" for row in rows):
        for row in rows:
            row["reliability"]["cancelled_source_status"] = "UNKNOWN"
    for row in rows:
        reliability = row["reliability"]
        total = row["scheduled"]
        for label, count, direction in (("on_time", row["on_time"], -1), ("cancelled", row["cancelled"], 1)):
            if total <= 0 or reliability[label + "_source_status"] != "AVAILABLE":
                reliability[label + "_percent_check"] = "UNKNOWN"
                reliability[label + "_rank_check"] = "UNKNOWN"
                continue
            rate = Fraction(count, total)
            displayed = Fraction(reliability[label + "_pct"])
            reliability[label + "_percent_check"] = (
                "PASS" if abs(100 * rate - displayed) <= Fraction(1, 20) else "FAIL"
            )
            rank = reliability[label + "_rank"]
            ahead = 0
            tied = 0
            for other in rows:
                if other["scheduled"] <= 0:
                    continue
                other_rate = Fraction(
                    other[label] if label == "on_time" else other["cancelled"], other["scheduled"]
                )
                if direction * other_rate < direction * rate:
                    ahead += 1
                elif other_rate == rate:
                    tied += 1
            reliability[label + "_rank_check"] = "PASS" if ahead + 1 <= rank <= ahead + tied else "FAIL"
    return rows


def _independent_7a(text: str, month: str) -> list[dict]:
    """Independently map Poppler's rows to the reviewed 7A column order."""
    date = f"{MONTHS[int(month[-2:]) - 1]} {month[:4]}"
    pages = [
        (i, page)
        for i, page in enumerate(text.split("\f"), 1)
        if re.search(r"TABLE\s+7A\.", page, re.I)
        and "CAUSES OF DELAY" in page.upper()
        and date in page.upper()
    ]
    if len(pages) != 1 or "REPORTING OPERATING CARRIER" not in pages[0][1].upper():
        raise ValueError("independent 7A page unavailable")
    page_number, page = pages[0]
    keys = (
        "scheduled",
        "on_time",
        "on_time_pct",
        "cancelled",
        "cancelled_pct",
        "diverted",
        "diverted_pct",
        "carrier_delay",
        "carrier_delay_pct",
        "weather",
        "weather_pct",
        "nas",
        "nas_pct",
        "security",
        "security_pct",
        "late_aircraft",
        "late_aircraft_pct",
    )
    rows = []
    for line in page.splitlines():
        tokens = line.split()
        if len(tokens) < 18:
            continue
        values = tokens[-17:]
        if not all(re.fullmatch(r"[0-9,]+(?:\.[0-9]+)?", value) for value in values):
            continue
        name = " ".join(tokens[:-17])
        name = re.sub(r"[0-9]+$", "", name).strip()
        if not re.fullmatch(r"[A-Z][A-Z .-]+", name):
            continue
        row = {"carrier": name, "month": month, "page": page_number}
        for key, value in zip(keys, values, strict=True):
            value = value.replace(",", "")
            if key.endswith("_pct"):
                if not re.fullmatch(r"[0-9]+\.[0-9]{2}", value):
                    raise ValueError("independent 7A percentage format")
                row[key] = str(int(value.split(".")[0])) + "." + value.split(".")[1]
            else:
                if not value.isdigit():
                    raise ValueError("independent 7A count format")
                row[key] = int(value)
        if name != "TOTAL":
            rows.append(row)
    if len(rows) < 5 or len({r["carrier"] for r in rows}) != len(rows):
        raise ValueError("independent 7A rows incomplete")
    return rows


def parse(path: Path, month: str) -> list[dict]:
    if path.stat().st_size > 50_000_000 or path.read_bytes()[:5] != b"%PDF-":
        raise ValueError("invalid or oversized PDF")
    import pdfplumber

    with pdfplumber.open(path) as document:
        if len(document.pages) > 200:
            raise ValueError("too many PDF pages")
        first = "\f".join(page.extract_text() or "" for page in document.pages)
        pages = first.split("\f")
        for index, text in enumerate(pages):
            for table in ("1A", "6A"):
                if f"TABLE {table}." in text.upper() and "REPORTING OPERATING CARRIER" in text.upper():
                    try:
                        _read_reliability(text, month, table)
                    except ValueError as exc:
                        if "headers" in str(exc):
                            pages[index] = document.pages[index].extract_text(layout=True, x_density=4) or ""
        first = "\f".join(pages)
        try:
            a = _read_all(first, month)
        except ValueError as exc:
            if "headers" not in str(exc):
                raise
            # Plain text collapses the spaces between multi-line labels. Restore
            # physical x positions on the candidate pages before checking order.
            pages = first.split("\f")
            for index, text in enumerate(pages):
                if "CAUSES OF DELAY" in text.upper():
                    pages[index] = document.pages[index].extract_text(layout=True, x_density=4) or ""
            a = _read_all("\f".join(pages), month)
    result = subprocess.run(
        ["pdftotext", "-layout", str(path), "-"], capture_output=True, check=True, timeout=45
    )
    second = result.stdout.decode("utf-8", "strict")
    independent = _independent_7a(second, month)
    if [{k: v for k, v in r.items() if k != "reliability"} for r in a] != independent:
        raise ValueError("Independent 7A field extractors disagree")
    b = _read_all(second, month)
    if [{k: v for k, v in r.items() if k != "reliability"} for r in a] != [
        {k: v for k, v in r.items() if k != "reliability"} for r in b
    ]:
        raise ValueError("PDF extractors disagree on table 7A")
    for left, right in zip(a, b, strict=True):
        for label in ("on_time", "cancelled"):
            fields = [
                k for k in set(left["reliability"]) | set(right["reliability"]) if k.startswith(label + "_")
            ]
            if any(left["reliability"].get(k) != right["reliability"].get(k) for k in fields):
                for key in fields:
                    left["reliability"].pop(key, None)
                left["reliability"].update(
                    {
                        label + "_source_status": "UNKNOWN",
                        label + "_percent_check": "UNKNOWN",
                        label + "_rank_check": "UNKNOWN",
                    }
                )
    return a
