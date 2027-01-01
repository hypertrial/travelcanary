"""Reader for Table 7A of the US DOT Air Travel Consumer Report (PyMuPDF only).

Cells are returned as printed text. Anything unexpected raises ValueError.
"""
import csv
import hashlib
import re
import sys
from pathlib import Path

import pymupdf

# (key, accepted printed headers). Header text is compared with spaces removed.
CAUSES = [
    ("air_carrier_delay", "AIR CARRIER DELAY", "% AIR CARRIER DELAY"),
    ("extreme_weather_delay", "EXTREME WEATHER DELAY", "% EXTREME WEATHER DELAY"),
    ("national_aviation_system_delay", "NATIONAL AVIATION SYSTEM DELAY", "% NATIONAL AVIATION SYSTEM DELAY"),
    ("security_delay", "SECURITY DELAY", "% SECURITY DELAY"),
    ("late_arriving_aircraft_delay", "LATE ARRIVING AIRCRAFT DELAY", "% LATE ARRIVING AIRCRAFT DELAY"),
]
HEADERS = [
    # June 2026 prints other labels on the first two columns, in the same positions.
    ("carrier", ["CARRIER", "FLIGHT OPERATIONS SCHEDULED"]),
    ("total_records", ["TOTAL RECORDS", "FLIGHT OPERATIONS SCHEDULED"]),
    ("on_time", ["ON TIME"]),
    ("pct_on_time", ["% ON TIME"]),
    ("cancelled", ["CANCELLED"]),
    ("pct_cancelled", ["% CANCELLED"]),
    ("diverted", ["DIVERTED"]),
    ("pct_diverted", ["% DIVERTED"]),
]
for key, count, pct in CAUSES:
    HEADERS += [(key, [count]), ("pct_" + key, [pct])]
COLUMNS = [k for k, _ in HEADERS[1:]]

TITLE = re.compile(r"TABLE 7A\.\s+CAUSES OF DELAY")
VALUE = re.compile(r"-+|\d[\d,]*(\.\d+)?%?\*?")


def _page(path, sha256):
    data = Path(path).read_bytes()
    got = hashlib.sha256(data).hexdigest()
    if got != sha256:
        raise ValueError(f"SHA-256 mismatch for {path}: expected {sha256}, got {got}")
    doc = pymupdf.open(stream=data, filetype="pdf")
    hits = [p for p in doc for _ in TITLE.finditer(p.get_text())]
    if len(hits) != 1:
        raise ValueError(f"{path}: Table 7A title found {len(hits)} times, pages {[p.number + 1 for p in hits]}")
    return hits[0]


def _lines(page):
    """Words clustered into visual lines, top to bottom, left to right."""
    lines = []
    for w in sorted(page.get_text("words"), key=lambda w: w[1] + w[3]):
        mid = (w[1] + w[3]) / 2
        if lines and mid - lines[-1][0] < 3:
            lines[-1][1].append(w)
        else:
            lines.append((mid, [w]))
    return [sorted(ws, key=lambda w: w[0]) for _, ws in lines]


def _locate(page):
    """Return (lines, title index, first data line index, total line index, where)."""
    lines = _lines(page)
    text = [" ".join(w[4] for w in ln) for ln in lines]
    where = f"page {page.number + 1}"
    title = [i for i, t in enumerate(text) if TITLE.match(t)]
    if len(title) != 1:
        raise ValueError(f"{where}: title line not found exactly once")
    t = title[0]
    where = f"{text[t + 1]}, page {page.number + 1}"
    first = next((i for i in range(t + 2, len(lines))
                  if len(lines[i]) > len(COLUMNS) and VALUE.fullmatch(lines[i][-1][4])), None)
    totals = [i for i, s in enumerate(text) if s.startswith("TOTAL ") and i > t and re.search(r"\d$", s)]
    if first is None or len(totals) != 1 or totals[0] <= first:
        raise ValueError(f"{where}: cannot delimit table rows (total rows: {len(totals)})")
    return lines, t, first, totals[0], where


def read(path, sha256):
    page = _page(path, sha256)
    lines, title, first, total, where = _locate(page)
    n = len(COLUMNS)
    body = lines[first:total + 1]
    for ln in body:
        if len(ln) <= n or not all(VALUE.fullmatch(w[4]) for w in ln[-n:]) \
                or any(VALUE.fullmatch(w[4]) for w in ln[:-n]):
            raise ValueError(f"{where}: wrong cell count in row {' '.join(w[4] for w in ln)!r}")

    # Columns must be disjoint vertical strips; a blank, merged or shifted cell breaks this.
    cols = [[w for ln in body for w in ln[:-n]]] + [[ln[i - n] for ln in body] for i in range(n)]
    edges = [max(w[2] for w in c) for c in cols]
    for i in range(n):
        if edges[i] >= min(w[0] for w in cols[i + 1]):
            raise ValueError(f"{where}: columns {i} and {i + 1} overlap")

    # Assign header words to the strips and check every printed label.
    header = [[] for _ in HEADERS]
    for ln in lines[title + 2:first]:
        for w in ln:
            header[sum((w[0] + w[2]) / 2 > e + 3 for e in edges[:-1])].append(w[4])
    for (key, accepted), words in zip(HEADERS, header):
        printed = "".join(words)
        if key == "carrier":
            printed = re.sub(r"[*1]", "", printed)  # footnote marker on the label
        elif key == "total_records":
            printed = printed.rstrip("1")
        if printed not in [a.replace(" ", "") for a in accepted]:
            raise ValueError(f"{where}: unexpected header for {key}: {' '.join(words)!r}")

    rows = []
    for number, ln in enumerate(body, 1):
        name = " ".join(w[4] for w in ln[:-n])
        rows.append({"carrier": name, "page": page.number + 1, "row": number,
                     "kind": "total" if name == "TOTAL" else "carrier",
                     **{k: w[4] for k, w in zip(COLUMNS, ln[-n:])}})
    if [r["kind"] for r in rows] != ["carrier"] * (len(rows) - 1) + ["total"]:
        raise ValueError(f"{where}: total row is not the single last row")
    return rows


def read_notes(path, sha256):
    page = _page(path, sha256)
    lines, title, _, total, _ = _locate(page)
    below = pymupdf.Rect(0, max(w[3] for w in lines[total]), page.rect.width, page.rect.height)
    return {"page": page.number + 1,
            "title": " ".join(w[4] for w in lines[title]),
            "month": " ".join(w[4] for w in lines[title + 1]),
            "footnotes": page.get_text("text", clip=below).strip()}


def check(rows):
    """List internal inconsistencies. Never changes the rows."""
    def num(s):
        s = s.rstrip("*%").replace(",", "")
        return None if set(s) <= {"-"} else float(s)

    out = []
    counts = [k for k in COLUMNS if not k.startswith("pct_")]
    causes = [c[0] for c in CAUSES]
    carriers, total = rows[:-1], rows[-1]
    for r in rows:
        v = {k: num(r[k]) for k in COLUMNS}
        if None in v.values():
            out.append(f"{r['carrier']}: non-numeric cell, not checked")
            continue
        # Outcomes should partition total records. Cause counts are printed rounded
        # (5 cells, +/-0.5 each), so only a gap above 2.5 is flagged.
        gap = sum(v[k] for k in counts[1:]) - v["total_records"]
        if abs(gap) > 2.5 and r["kind"] == "carrier":
            out.append(f"{r['carrier']}: outcomes minus total_records = {gap:+.0f}")
        elif r["kind"] == "total" and abs(gap) > 0.5 * len(causes) * len(carriers):
            out.append(f"TOTAL: outcomes minus total_records = {gap:+.0f}")
        for k in counts[1:]:
            exact = 100 * v[k] / v["total_records"]
            slack = 0.0051 + (50 / v["total_records"] if k in causes else 0)
            if abs(exact - v["pct_" + k]) > slack:
                out.append(f"{r['carrier']}: pct_{k} printed {r['pct_' + k]}, counts give {exact:.3f}")
    for k in counts:
        cells = [num(r[k]) for r in carriers]
        if None in cells or num(total[k]) is None:
            continue
        slack = 0.5 * (len(carriers) + 1) if k in causes else 0
        gap = num(total[k]) - sum(cells)
        if abs(gap) > slack:
            out.append(f"TOTAL: {k} printed {total[k]}, carriers sum to {sum(cells):.0f}")
    return out


def main(sources, out):
    flags, all_rows = [], []
    with open(sources, newline="") as f:
        for s in csv.DictReader(f):
            try:
                rows = read(s["path"], s["sha256"])
                printed = read_notes(s["path"], s["sha256"])["month"]
            except ValueError as e:
                raise ValueError(f"{s['month']}: {e}") from e
            year, month = s["month"].split("-")
            names = "JANUARY FEBRUARY MARCH APRIL MAY JUNE JULY AUGUST SEPTEMBER OCTOBER NOVEMBER DECEMBER".split()
            if printed != f"{names[int(month) - 1]} {year}":
                raise ValueError(f"{s['month']}: table is headed {printed!r}")
            print(f"{s['month']}: {len(rows)} rows (page {rows[0]['page']})")
            all_rows += [{"month": s["month"], "sha256": s["sha256"], **r} for r in rows]
            flags += [f"{s['month']} {m}" for m in check(rows)]
    with open(out, "w", newline="") as f:
        w = csv.DictWriter(f, ["month", "sha256", "page", "row", "kind", "carrier", *COLUMNS])
        w.writeheader()
        w.writerows(all_rows)
    print(f"{len(all_rows)} rows written to {out}")
    print(f"{len(flags)} consistency flags")
    for m in flags:
        print("  " + m)


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit("usage: python dot7a.py sources.csv out.csv")
    main(*sys.argv[1:])
