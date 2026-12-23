"""Describe the retrospective April 2026 reporting transition; keep results private."""

import csv
import io
import json
import os
import sys
import zipfile
from collections import Counter
from pathlib import Path

from aviation.archive import ROOT, filehash
from scripts.rotations import connect

ISLANDS = frozenset(("HNL", "OGG", "KOA", "LIH", "ITO", "JHM", "MKK", "LNY"))


def suffix(tail):
    if not tail:
        return "missing"
    if tail.endswith("AS"):
        return "AS"
    if tail.endswith("HA"):
        return "HA"
    return "other"


def scope(origin, dest):
    a, b = origin in ISLANDS, dest in ISLANDS
    return "interisland" if a and b and origin != dest else "one_island" if a != b else "other"


def source_counts(path):
    counts = Counter()
    with zipfile.ZipFile(path) as archive:
        members = [x for x in archive.infolist() if x.filename.lower().endswith(".csv") and not x.is_dir()]
        if len(members) != 1:
            raise ValueError("expected one source CSV")
        with (
            archive.open(members[0]) as raw,
            io.TextIOWrapper(raw, encoding="utf-8-sig", newline="") as stream,
        ):
            for row in csv.DictReader(stream):
                if row["FlightDate"] in ("2026-04-21", "2026-04-22"):
                    counts[
                        (
                            row["FlightDate"],
                            row["Reporting_Airline"],
                            row["Origin"],
                            row["Dest"],
                            suffix(row["Tail_Number"]),
                        )
                    ] += 1
    return counts


def run(work, recovery, out):
    if out.resolve().is_relative_to(ROOT.resolve()):
        raise ValueError("private output required")
    out.mkdir(mode=0o700, parents=True, exist_ok=False)
    metadata = json.loads((work / "2026-04.json").read_bytes())
    source_hash = metadata[0][0]["sha256"]
    source = recovery / "restored-worker/originals" / source_hash
    if filehash(source) != source_hash:
        raise ValueError("original BTS ZIP hash mismatch")
    with connect(work) as db:
        rows = db.execute("""select FlightDate::varchar, Reporting_Airline, Origin, Dest,
            case when Tail_Number is null or Tail_Number='' then 'missing'
                 when ends_with(Tail_Number,'AS') then 'AS'
                 when ends_with(Tail_Number,'HA') then 'HA' else 'other' end as suffix,
            count(*) from legs where FlightDate between '2026-01-01' and '2026-10-31'
            group by 1,2,3,4,5 order by 1,2,3,4,5""").fetchall()
        numbers = db.execute("""select FlightDate::varchar, Reporting_Airline, Origin, Dest,
            Flight_Number_Reporting_Airline, count(*) from legs
            where FlightDate in ('2026-04-21','2026-04-22') and Reporting_Airline in ('AS','HA')
            group by 1,2,3,4,5 order by 1,2,3,4,5""").fetchall()
    expected = Counter({tuple(row[:5]): row[5] for row in rows if row[0] in ("2026-04-21", "2026-04-22")})
    actual = source_counts(source)
    if actual != expected:
        raise ValueError(
            f"April source reconciliation failed: {sum((actual - expected).values())} extra, {sum((expected - actual).values())} missing"
        )
    with (out / "daily_routes.csv").open("w", newline="") as f:
        w = csv.writer(f)
        w.writerow(("date", "carrier", "origin", "destination", "scope", "suffix", "records"))
        w.writerows((d, c, o, t, scope(o, t), s, n) for d, c, o, t, s, n in rows)
    with (out / "flight_numbers.csv").open("w", newline="") as f:
        w = csv.writer(f)
        w.writerow(("date", "carrier", "origin", "destination", "flight_number", "records"))
        w.writerows(numbers)
    (out / "manifest.json").write_text(
        json.dumps(
            {
                "period": "2026-01 through 2026-10",
                "population": "all reported records including cancellations and diversions",
                "original_april_zip_sha256": source_hash,
                "source_reconciliation_dates": ["2026-04-21", "2026-04-22"],
                "source_rows_checked": sum(actual.values()),
                "code_sha256": filehash(Path(__file__)),
            },
            indent=2,
        )
        + "\n"
    )
    print("source rows reconciled:", sum(actual.values()), "route groups:", len(rows))


if __name__ == "__main__":
    os.umask(0o077)
    if len(sys.argv) != 4:
        raise SystemExit("usage: rotation_cutover WORK RECOVERY PRIVATE_OUTPUT")
    run(*(Path(x).resolve() for x in sys.argv[1:]))
