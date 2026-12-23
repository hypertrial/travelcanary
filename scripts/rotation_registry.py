"""Compare associated aircraft with explicitly dated FAA registry snapshots."""

import argparse
import csv
import hashlib
import io
import json
import os
import zipfile
from collections import Counter
from datetime import date
from pathlib import Path

from aviation.archive import ROOT


def digest(path):
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def rows(path):
    with path.open(newline="", encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))


def archive_rows(archive, name, required):
    names = [n for n in archive.namelist() if Path(n).name.upper() == name]
    if len(names) != 1:
        raise ValueError(f"expected exactly one {name} in snapshot")
    with archive.open(names[0]) as raw:
        with io.TextIOWrapper(raw, encoding="latin-1", newline="") as f:
            reader = csv.DictReader(f, skipinitialspace=True)
            if not reader.fieldnames:
                raise ValueError(f"empty {name}")
            reader.fieldnames = [n.strip().upper() for n in reader.fieldnames]
            if not required <= set(reader.fieldnames):
                raise ValueError(f"{name} missing columns: {sorted(required - set(reader.fieldnames))}")
            for row in reader:
                yield {k: (v or "").strip() for k, v in row.items() if k is not None}


def load_snapshot(path, registrations):
    with zipfile.ZipFile(path) as archive:
        master = {}
        for row in archive_rows(
            archive, "MASTER.TXT", {"N-NUMBER", "SERIAL NUMBER", "MFR MDL CODE", "MODE S CODE HEX"}
        ):
            reg = "N" + row["N-NUMBER"].upper()
            if reg in registrations:
                if reg in master:
                    raise ValueError(f"duplicate registration {reg}")
                master[reg] = row
        codes = {r["MFR MDL CODE"] for r in master.values() if r["MFR MDL CODE"]}
        models = {}
        for row in archive_rows(archive, "ACFTREF.TXT", {"CODE", "MFR", "MODEL"}):
            if row["CODE"] in codes:
                if row["CODE"] in models:
                    raise ValueError(f"duplicate aircraft model code {row['CODE']}")
                models[row["CODE"]] = row
    result = {}
    for reg, row in master.items():
        model = models.get(row["MFR MDL CODE"], {})
        result[reg] = {
            "serial": row["SERIAL NUMBER"],
            "manufacturer": model.get("MFR", ""),
            "model": model.get("MODEL", ""),
            "icao": row["MODE S CODE HEX"].lower(),
        }
    return result


def compare(a, b):
    if not a or not b:
        return "missing_record"
    if not all(a.get(k) and b.get(k) for k in ("serial", "manufacturer", "model", "icao")):
        return "incomplete_record"
    return (
        "same_serial"
        if (a["manufacturer"], a["serial"]) == (b["manufacturer"], b["serial"])
        else "distinct_serial"
    )


def run(evidence, match, out, snapshots):
    if out.resolve().is_relative_to(ROOT):
        raise ValueError("private output required")
    sources = json.loads((evidence / "sources.json").read_text())
    for name in ("cases.csv", "legs.csv"):
        if digest(match / name) != sources["inputs"][name]:
            raise ValueError(f"input digest mismatch: {name}")
    for name in ("associations.json", "witnesses.json"):
        if digest(evidence / name) != sources["outputs"][name]:
            raise ValueError(f"evidence digest mismatch: {name}")
    legs = {r["leg_id"]: r for r in rows(match / "legs.csv")}
    hits = json.loads((evidence / "associations.json").read_text())
    witnessed = {w["case"]["case_id"] for w in json.loads((evidence / "witnesses.json").read_text())}
    cases = []
    for case in rows(match / "cases.csv"):
        a, b = (hits[case[k]] for k in ("leg_a", "leg_b"))
        if case["clocks_agree"] != "true" or {a["status"], b["status"]} != {"same", "suffix"}:
            continue
        if not a.get("icao") or not b.get("icao") or a["icao"] == b["icao"]:
            continue
        la, lb = (legs[case[k]] for k in ("leg_a", "leg_b"))
        cases.append(
            {
                "case_id": case["case_id"],
                "date_a": la["FlightDate"],
                "date_b": lb["FlightDate"],
                "registration_a": a["registration"].upper(),
                "registration_b": b["registration"].upper(),
                "observed_icao_a": a["icao"].lower(),
                "observed_icao_b": b["icao"].lower(),
                "position_witness": case["case_id"] in witnessed,
            }
        )
    registrations = {c[f"registration_{side}"] for c in cases for side in ("a", "b")}
    parsed = []
    for day, path, url in snapshots:
        date.fromisoformat(day)
        parsed.append(
            (day, load_snapshot(path, registrations), {"date": day, "url": url, "sha256": digest(path)})
        )
    if len({s[0] for s in parsed}) != len(parsed):
        raise ValueError("duplicate snapshot date")
    results = []
    for case in cases:
        for day, records, _ in parsed or [(None, {}, None)]:
            a, b = (records.get(case[f"registration_{side}"]) for side in ("a", "b"))
            results.append(
                {
                    **case,
                    "snapshot_date": day,
                    "record_a": a,
                    "record_b": b,
                    "serial_comparison": compare(a, b),
                    "icao_a_matches": a["icao"] == case["observed_icao_a"] if a and a["icao"] else None,
                    "icao_b_matches": b["icao"] == case["observed_icao_b"] if b and b["icao"] else None,
                }
            )
    summary = {
        "cases": len(cases),
        "registrations": len(registrations),
        "position_witnesses": sum(c["position_witness"] for c in cases),
        "snapshots": [x[2] for x in parsed],
        "comparisons": dict(Counter(r["serial_comparison"] for r in results)),
        "limitation": "Snapshots describe their stated dates, not the dates of the flights.",
    }
    out.mkdir(parents=True, mode=0o700, exist_ok=False)
    (out / "comparisons.json").write_text(json.dumps(results, indent=2) + "\n")
    (out / "summary.json").write_text(json.dumps(summary, indent=2) + "\n")
    return summary


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--evidence", required=True, type=Path)
    parser.add_argument("--match", required=True, type=Path)
    parser.add_argument("--out", required=True, type=Path)
    parser.add_argument(
        "--snapshot", nargs=3, action="append", metavar=("DATE", "ZIP", "SOURCE_URL"), default=[]
    )
    args = parser.parse_args()
    print(
        json.dumps(
            run(args.evidence, args.match, args.out, [(d, Path(p), u) for d, p, u in args.snapshot]), indent=2
        )
    )


if __name__ == "__main__":
    os.umask(0o077)
    main()
