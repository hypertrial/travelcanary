"""Check the independent extraction path through BTS marketing data. Both products share lineage."""

import csv
import io
import json
import zipfile
from collections import Counter, defaultdict
from pathlib import Path

from aviation.archive import filehash
from scripts.mainland_release import require

MARKETING = "b1562f00f7eec5bcb3bdd5061eae10b0622c8a895ac3f03fdb832bcf258a28c0"


def read(path):
    with path.open(newline="") as f:
        return list(csv.DictReader(f))


def write(path, rows):
    with path.open("x", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def key(row):
    return (row["date"], row["reporting_carrier"], row["flight"], row["origin"], row["destination"])


def compare(rows, candidates):
    multiplicity = Counter(map(key, rows))
    for r in rows:
        k = key(r)
        matches = candidates.get(k, [])
        if not matches:
            outcome = "missing"
        elif len(matches) != 1 or multiplicity[k] != 1:
            outcome = "ambiguous"
        elif not r["tail"] or not matches[0]["tail"]:
            outcome = "blank"
        elif r["tail"] == matches[0]["tail"]:
            outcome = "same"
        else:
            outcome = "different"
        yield dict(
            leg_id=r["leg_id"],
            cohort=r["cohort"],
            date=r["date"],
            reported=r["tail"],
            result=outcome,
            candidates=json.dumps(matches, sort_keys=True),
        )


def marketing(data: Path, out: Path):
    source = data / "alaska-v3/sources/marketing.zip"
    require(filehash(source) == MARKETING, "changed marketing edition")
    rows = [r for r in read(out / "mechanism/rows.csv") if r["reporting_carrier"] == "AS"]
    wanted = set(map(key, rows))
    index = defaultdict(list)
    with zipfile.ZipFile(source) as archive:
        (member,) = [x for x in archive.infolist() if x.filename.lower().endswith(".csv")]
        require(member.file_size < 1_000_000_000, "unexpected marketing extract")
        with archive.open(member) as f, io.TextIOWrapper(f, encoding="utf-8-sig", newline="") as stream:
            reader = csv.reader(stream)
            columns = [x.strip() for x in next(reader)]
            require(len(columns) == len(set(columns)), "duplicate marketing headers")
            idx = [
                columns.index(k)
                for k in (
                    "FlightDate",
                    "Operating_Airline",
                    "Flight_Number_Operating_Airline",
                    "Origin",
                    "Dest",
                    "Tail_Number",
                    "Marketing_Airline_Network",
                    "Flight_Number_Marketing_Airline",
                )
            ]
            for n, line in enumerate(reader, 2):
                if line[idx[1]] != "AS":
                    continue
                values = [line[i].strip() for i in idx]
                k = tuple(values[:5])
                if k in wanted:
                    index[k].append(dict(row=n, tail=values[5], marketing=values[6], number=values[7]))
    checks = list(compare(rows, index))
    write(out / "marketing.csv", checks)
    return {
        c: dict(Counter(r["result"] for r in checks if r["cohort"] == c))
        for c in sorted({r["cohort"] for r in checks})
    }
