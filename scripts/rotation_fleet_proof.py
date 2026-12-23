"""Reconcile cached FAA inquiry fields, annual BTS inventory and paired ADS-B addresses."""

import csv
import json
import os
import re
import subprocess
import sys
from datetime import date, datetime
from pathlib import Path

from aviation.archive import ROOT, filehash
from scripts.rotation_fleet import URL, YEARS, records


def field(text, label, pattern):
    found = set(re.findall(label + r"\s*\|\s*(" + pattern + r")(?=\s|$)", text, re.I))
    if len(found) != 1:
        raise ValueError(f"unresolved inquiry field {label}: {found}")
    return found.pop().upper()


def parse(text, reg, url):
    if not re.fullmatch(
        r"https://registry\.faa\.gov/aircraftinquiry/search/nnumberresult\?nnumbertxt=n?" + reg[1:], url, re.I
    ):
        raise ValueError("unmatched inquiry URL")
    section = (
        text.split("(" + url + ")", 1)[1]
        .split("Aircraft Inquiry (", 1)[0]
        .split("### N-Number Inquiry Results")[-1]
        .split("Registered Owner", 1)[0]
    )
    if not re.search(r"N-Number Entered:\s*N?" + reg[1:] + r"\b", section, re.I):
        raise ValueError("unmatched registration")

    def day(k):
        return datetime.strptime(field(section, k, r"[0-9/]+"), "%m/%d/%Y").date().isoformat()

    return dict(
        serial=field(section, "Serial Number", r"[0-9]+"),
        icao=field(section, r"Mode S Code \(Base 16 / Hex\)", r"[A-F0-9]{6}").lower(),
        model=field(section, "Model", r"7[0-9A-Z-]+"),
        manufacturer=field(section, "Manufacturer Name", "BOEING"),
        issued=day("Certificate Issue Date"),
        expiry=day("Expiration Date"),
    )


def reconcile(annual, reg, entry):
    found = [r for r in annual if r["TAIL_NUMBER"] == reg]
    if not found:
        return None
    if len(found) != 1:
        raise ValueError("duplicate inventory registration")
    row = found[0]
    if (
        row["MANUFACTURER"].upper() not in ("THEBOEINGCOMPANY", "BOEING")
        or row["SERIAL_NUMBER"] != entry["serial"]
        or row["MODEL"].removeprefix("B")[:3] != entry["model"][:3]
    ):
        raise ValueError("inventory disagreement " + reg)
    return row["SERIAL_NUMBER"]


def run(folder, registry, pairs, out):
    if out.is_relative_to(ROOT):
        raise ValueError("private output required")
    inputs = {}

    def load(p):
        inputs[p.name] = filehash(p)
        return json.loads(p.read_bytes())

    indexed = load(registry / "faa-index-comparisons.json")["records"]
    fleet = {}
    for reg, ref in sorted(indexed.items()):
        if not re.fullmatch(r"N[1-9][0-9]{2}(AS|HA)", reg) or ref["search_response"] not in (
            "faa-search-results.json",
            "faa-search-results-remaining.json",
        ):
            raise ValueError("unexpected record")
        path = registry / ref["search_response"]
        search = load(path)
        if inputs[path.name] != ref["sha256"]:
            raise ValueError("changed FAA extract")
        record = parse("\n".join(c["text"] for c in search["content"]), reg, ref["url"])
        if any(record[k] != ref[k] for k in ("serial", "model", "icao", "manufacturer")):
            raise ValueError("cached record discrepancy")
        fleet[reg] = dict(record, url=ref["url"])
    counts = {}
    for year in YEARS:
        path = folder / f"{year}.zip"
        inputs[path.name] = filehash(path)
        annual = records(path.read_bytes(), year)
        for reg, record in fleet.items():
            record[str(year)] = reconcile(annual, reg, record)
        counts[year] = sum(r[str(year)] is not None for r in fleet.values())
    rows = load(pairs / "comparisons.json")
    if (
        len(rows) != load(pairs / "summary.json")["cases"]
        or len(set(r["case_id"] for r in rows)) != len(rows)
        or not rows
    ):
        raise ValueError("incomplete case coverage")
    source = ROOT / "proofs/Fleet.lean"
    body = [source.read_text(), "open Fleet\nset_option maxRecDepth 8192\nset_option maxHeartbeats 4000000"]
    for i in range(0, len(rows), 32):
        chunk = []
        for row in rows[i : i + 32]:
            values = []
            for side in "ab":
                rec = fleet[row["registration_" + side]]
                nums = [
                    int(rec["2024"]),
                    int(rec["serial"]),
                    int(rec["icao"], 16),
                    int(row["observed_icao_" + side], 16),
                    *[
                        date.fromisoformat(x).toordinal()
                        for x in (rec["issued"], row["date_" + side], rec["expiry"])
                    ],
                ]
                if min(nums) <= 0:
                    raise ValueError("invalid proof tuple")
                values.append("⟨" + ",".join(map(str, nums)) + "⟩")
            chunk.append("(" + ",".join(values) + ")")
        body.append(f"def batch{i} : List (Leg × Leg) := [" + ",\n".join(chunk) + "]")
        body.append(f"theorem checked{i} : batch{i}.all test = true := by decide\n#print axioms checked{i}")
    out.mkdir(mode=0o700)
    proof = out / "Identity.lean"
    proof.write_text("\n".join(body) + "\n")
    (lean,) = (ROOT / ".tools/lean").glob("lean-4.35.0-*/bin/lean")
    result = subprocess.run(
        [lean, "-DwarningAsError=true", proof], capture_output=True, text=True, timeout=300
    )
    expected = ["'Fleet.sound' depends on axioms: [propext, Classical.choice, Quot.sound]"] + [
        f"'checked{i}' does not depend on any axioms" for i in range(0, len(rows), 32)
    ]
    if result.returncode or result.stdout.splitlines() != expected:
        raise ValueError((result.stdout + result.stderr)[:500])
    with (out / "fleet.csv").open("w") as f:
        writer = csv.writer(f)
        writer.writerow(["registration", *next(iter(fleet.values()))])
        for reg, r in fleet.items():
            writer.writerow([reg, *r.values()])
    summary = dict(
        cases=len(rows),
        records=len(fleet),
        inventory_matches=counts,
        url=URL,
        inputs=inputs,
        proof=filehash(proof),
        source=filehash(source),
        fleet=filehash(out / "fleet.csv"),
        scope="Numeric agreement with 2024 inventory, distinct serials and addresses, and service dates inside indexed FAA certificate windows. No continuous registration or physical identity assertion.",
    )
    (out / "summary.json").write_text(json.dumps(summary, indent=2))
    print(counts, len(rows))


if __name__ == "__main__":
    os.umask(0o077)
    run(*(Path(x).resolve() for x in sys.argv[1:]))
