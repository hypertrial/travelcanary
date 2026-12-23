"""Reconcile each normalized interval with its checked suffix envelope."""

import csv
import json
import os
import re
import sys
from collections import defaultdict
from pathlib import Path

import duckdb

from aviation.archive import ROOT, filehash
from scripts.rotation_evidence import validate_air

AIRPORTS = set("HNL OGG KOA LIH ITO JHM MKK LNY".split())


def mapping(rows, checked):
    index = -1
    previous = None
    for start, end, period, row, changed in sorted(rows):
        if changed or previous is not False:
            index += 1
        if index >= len(checked):
            raise ValueError("missing envelope")
        a, b, marker = checked[index]
        if a > start or b < end or marker != changed:
            raise ValueError("interval outside envelope")
        yield period, row, start, end, changed, index
        previous = changed
    if index + 1 != len(checked):
        raise ValueError("unused envelope")


def run(work, scenario, out):
    if out.is_relative_to(ROOT):
        raise ValueError("private output required")
    validate_air(work)
    proof = scenario / "Scenario.lean"
    receipt = json.loads((scenario / "receipt.json").read_bytes())
    if filehash(proof) != receipt["proof"]:
        raise ValueError("scenario digest")
    blocks = re.findall(r"def leg\d+ : List Interval := \[(.*?)\]", proof.read_text(), re.S)
    groups = defaultdict(list)
    with duckdb.connect() as db:
        db.from_parquet(str(work / "times.parquet")).create_view("timed")
        rows = db.execute("""select tail,carrier,Origin,Dest,FlightDate::varchar,st+TaxiOut,fin-TaxiIn,period,csv_row
        from timed where regexp_full_match(tail,'N[1-9][A-Z0-9]{0,2}(AS|HA)') and
        Cancelled=0 and Diverted=0 and DivAirportLandings=0 and st=latest and TaxiOut>=0 and TaxiIn>=0
        and AirTime>0 and ActualElapsedTime=AirTime+TaxiIn+TaxiOut""")
        while batch := rows.fetchmany(10000):
            for tail, carrier, o, d, date, start, end, period, row in batch:
                change = (
                    carrier == "AS"
                    and o in AIRPORTS
                    and d in AIRPORTS
                    and o != d
                    and "2026-01-01" <= date < "2026-04-22"
                    and tail.endswith("AS")
                )
                groups[tail[:-2] + "HA" if change else tail].append((start, end, period, row, change))
    affected = sorted(k for k, v in groups.items() if any(r[-1] for r in v))
    out.mkdir(mode=0o700)
    n = changed = 0
    with (out / "mapping.csv").open("w") as f:
        writer = csv.writer(f)
        writer.writerow(["registration", "group", "period", "row", "start", "end", "changed", "index"])
        for i, (tail, block) in enumerate(zip(affected, blocks, strict=True)):
            envelopes = [
                (int(a), int(b), c == "true") for a, b, c in re.findall(r"⟨(\d+),(\d+),(true|false)⟩", block)
            ]
            for row in mapping(groups[tail], envelopes):
                writer.writerow([tail, i, *row])
                n += 1
                changed += row[-2]
    if (
        n != receipt["rows"]
        or changed != json.loads((scenario / "summary.json").read_bytes())["eligible_relabelled"]
    ):
        raise ValueError("coverage")
    summary = dict(
        rows=n,
        changed=changed,
        groups=len(affected),
        mapping=filehash(out / "mapping.csv"),
        proof=filehash(proof),
        theorem=filehash(ROOT / "proofs/Envelopes.lean"),
    )
    (out / "summary.json").write_text(json.dumps(summary, indent=2))
    print(summary)


if __name__ == "__main__":
    os.umask(0o077)
    run(*(Path(x).resolve() for x in sys.argv[1:]))
