"""Recheck airport definitions and published all-carrier totals against a frozen candidate."""

import argparse
import json
import shutil
import subprocess
import tempfile
import zipfile
from fractions import Fraction
from pathlib import Path

import duckdb

from aviation.archive import canonical, filehash
from aviation.audit import replay
from aviation.audit_sources import WINDOW, inventory, original
from aviation.flights import NAMES


def airport_counts(archive):
    with tempfile.TemporaryDirectory() as tmp, zipfile.ZipFile(archive) as z:
        path = Path(tmp) / "source.csv"
        (member,) = [x for x in z.infolist() if x.filename.lower().endswith(".csv")]
        if member.file_size > 3_000_000_000:
            raise ValueError("Oversized source")
        with z.open(member) as src, path.open("wb") as dst:
            shutil.copyfileobj(src, dst)
        with duckdb.connect(
            config={"threads": 1, "temp_directory": str(Path(tmp) / "spill"), "memory_limit": "512MB"}
        ) as db:
            rows = db.execute(
                """SELECT Reporting_Airline,count(distinct Origin),count(distinct Dest),count(*)
                FROM read_csv(?,all_varchar=true,strict_mode=true)
                GROUP BY GROUPING SETS ((Reporting_Airline),())""",
                [str(path)],
            ).fetchall()
            return {
                NAMES[code] if code else "TOTAL": dict(origins=o, destinations=d, scheduled=n)
                for code, o, d, n in rows
            }


def find_total(page, table):
    candidates = []
    for line in page.splitlines():
        words = line.upper().replace(",", "").split()
        if words[:3] == ["TOTAL", "AIRPORTS", "SERVED"]:
            candidates.append(words[3:])
        elif table == "6A" and words[:1] == ["TOTAL"] and len(words) == 5:
            candidates.append(words[1:])
    if len(candidates) != 1 or len(candidates[0]) != (2 if table == "1A" else 4):
        return None
    return candidates[0]


def check_month(pdf, result, counts):
    rows = []
    groups = result["groups"]
    if sum(g["scheduled"] for g in groups.values()) != counts["TOTAL"]["scheduled"]:
        raise ValueError("Total population differs")
    if set(groups) | {"TOTAL"} != set(counts) or any(
        row["scheduled"] != counts[name]["scheduled"] for name, row in groups.items()
    ):
        raise ValueError("Carrier populations differ")
    pages = subprocess.check_output(["pdftotext", "-layout", str(pdf), "-"], timeout=60).decode().split("\f")
    for cell in result["cells"]:
        if cell["metric"] == "airports":
            name = cell["carrier"]
            rows.append(
                dict(
                    table=cell["table"],
                    carrier=name,
                    metric="airports",
                    published=cell["published"],
                    origins=counts[name]["origins"],
                    destinations=counts[name]["destinations"],
                    union=cell["computed"],
                )
            )
    for table, key in (("1A", "on_time"), ("6A", "cancelled")):
        locations = {x["detail"].get("page") for x in result["cells"] if x["table"] == table}
        page = next(iter(locations)) if len(locations) == 1 else None
        values = find_total(pages[page - 1], table) if type(page) is int and 1 <= page <= len(pages) else None
        if not values:
            rows.append(dict(table=table, carrier="TOTAL", metric="unavailable", page=page))
            continue
        airports = int(values[0])
        total = counts["TOTAL"]
        rows.append(
            dict(
                table=table,
                carrier="TOTAL",
                page=page,
                metric="airports",
                published=airports,
                origins=total["origins"],
                destinations=total["destinations"],
            )
        )
        n = total["scheduled"]
        k = sum(x[key] for x in groups.values())
        unknown = sum(x["unknown"] for x in groups.values())
        if table == "6A":
            for metric, observed, actual in (("scheduled", values[1], n), ("cancelled", values[2], k)):
                upper = actual + (unknown if metric == "cancelled" else 0)
                rows.append(
                    dict(
                        table=table,
                        carrier="TOTAL",
                        page=page,
                        metric=metric,
                        published=int(observed),
                        computed=actual if upper == actual else None,
                        bounds=[actual, upper],
                        status="UNSAT"
                        if not actual <= int(observed) <= upper
                        else "UNKNOWN"
                        if upper != actual
                        else "SAT",
                    )
                )
        low, high = Fraction(100 * k, n), Fraction(100 * (k + unknown), n)
        published = Fraction(values[-1])
        status = (
            "UNSAT"
            if published + Fraction(1, 20) < low or published - Fraction(1, 20) > high
            else "UNKNOWN"
            if unknown
            else "SAT"
        )
        rows.append(
            dict(
                table=table,
                carrier="TOTAL",
                page=page,
                metric=key + "_pct",
                published=values[-1],
                bounds=[str(low), str(high)],
                status=status,
            )
        )
    return rows


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("recovery", type=Path)
    parser.add_argument("edition", type=Path)
    args = parser.parse_args()
    version = filehash(Path(__file__))
    replay(args.edition)
    sources = inventory(args.recovery)
    output = {}
    for month in WINDOW:
        result = json.loads((args.edition / f"{month}.json").read_bytes())
        if result["sources"] != sources[month]:
            raise ValueError("Edition mismatch")
        pdf = original(args.recovery, sources[month]["report"])
        archive = original(args.recovery, sources[month]["flights"])
        output[month] = check_month(pdf, result, airport_counts(archive))
    if version != filehash(Path(__file__)):
        raise ValueError("Script changed during comparison")
    print(
        canonical(
            dict(edition=args.edition.name, script=filehash(Path(__file__)), observations=output)
        ).decode()
    )


if __name__ == "__main__":
    main()
