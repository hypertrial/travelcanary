"""Regenerate the files that are not in Git, and cut the contract to one month for run.py.
usage: make.py claimed | tolerance  [OUTPUT_FOLDER]"""
import csv
import json
import os
import shutil
import sys
import tempfile
from pathlib import Path

from lab import FILES, HERE, MONTHS, month_unit, narrow_units, study

FAMILIES = {"counts": ["rows", "ambiguous_outcome", "cancelled", "diverted"],
            "late": ["late_arrivals", "late_code_9"],
            "late_causes": ["late_missing_any_cause", "late_cause_conserving"],
            "zero": ["late_five_zero", "late_five_zero_code_9", "five_zero_arrival_delay_minutes"]}
COLUMNS = ["claim_id", "unit_ref", "table", "field", "value", "source"]
CLAIMED_SHA256 = "616e86b997a07e8caa760b925fbf330b76785db7ffec9371446623dd0c4dd2d3"
SOURCE = "derived: study's first-edition recount.py query grouped by FlightDate"


def write_csv(path, rows):
    with path.open("w", newline="") as handle:
        writer = csv.DictWriter(handle, COLUMNS, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def claimed(out):
    """The published rows (DELAY_AUDIT_PUBLISHED), plus per-day rows from the study's recount; nothing reconciled here."""
    rows = study.read_csv(os.environ["DELAY_AUDIT_PUBLISHED"])
    days_total = 0
    for month in MONTHS:
        study.MONTH, study.ZIP = month, study.BASE / FILES["bts"][month]["sha256"]
        assert study.sha(study.ZIP) == FILES["bts"][month]["sha256"]
        with tempfile.TemporaryDirectory() as folder:
            days = study.day_rows(folder)
        days_total += len(days)
        for d in days:
            unit = f"{month_unit(month, d['carrier'])}/{d['FlightDate']}"
            for family, columns in FAMILIES.items():
                rows += [dict(zip(COLUMNS, (f"day-{family.replace('_', '-')}", unit, f"day_{family}", c, str(d[c]), SOURCE)))
                         for c in columns]
        print(month, len(days), "carrier-days", flush=True)
    write_csv(out / "claimed-values.csv", rows)
    assert study.sha(out / "claimed-values.csv") == CLAIMED_SHA256, "claimed-values.csv differs from the recorded one"
    print(days_total, "carrier-days", len(rows), "rows")


def tolerance(out):
    """The percentages allowance of each Table 7A carrier row, in flights (scheduled / 4000)."""
    sys.path.append(str(HERE / "readers/dot-pdf"))
    import dot7a

    with (out / "percentages-tolerance.csv").open("w", newline="") as handle:
        writer = csv.writer(handle, lineterminator="\n")
        writer.writerow(["month", "carrier_as_printed", "scheduled", "total_allowance_flights_plus_minus"])
        for month in MONTHS:
            sha = FILES["dot"][month]["sha256"]
            for row in dot7a.read(str(study.BASE / sha), sha):
                if row["kind"] == "carrier":
                    scheduled = int(row["total_records"].replace(",", "").rstrip("*"))
                    writer.writerow([month, row["carrier"], scheduled, f"{scheduled / 4000:.2f}"])


def cut(contract, claim_ids):
    """The contract with these claims only, and the tables and populations they use."""
    contract = json.loads(json.dumps(contract))
    contract["claims"] = [c for c in contract["claims"] if c["id"] in claim_ids]
    used = {ref.split(".")[0] for c in contract["claims"] for r in c["readings"] for ref in r["uses"]}
    used |= {t for c in contract["claims"] for t in c.get("expect", {})}
    contract["tables"] = [t for t in contract["tables"] if t["id"] in used]
    contract["populations"] = [p for p in contract["populations"] if p["id"] in {c["population_id"] for c in contract["claims"]}]
    contract["regression"]["expected"] = {c: u for c, u in contract["regression"]["expected"].items() if c in claim_ids}
    return contract


def folder(path, contract, rows):
    from check_examples import reviewed_sources
    sources = reviewed_sources()
    (path / "documents").mkdir(parents=True, exist_ok=True)
    with (path / "data-sources.json").open("xb") as target:
        target.write(sources)
    for name in ("documents/manual.md", "documents/manual.txt", "cases/golden.csv"):
        (path / name).parent.mkdir(exist_ok=True)
        source = HERE / name
        if source != path / name:
            shutil.copyfile(source, path / name)
    write_csv(path / "claimed-values.csv", rows)
    (path / "contract.json").write_text(json.dumps(contract, indent=1) + "\n")


def month_cut(full, rows, month):
    """Day and carrier-month claims that have a unit in this month; year and study claims need all 36 months."""
    rows = [r for r in rows if r["unit_ref"].startswith(f"audit/{month[:4]}/{month}/")
            and r["table"].startswith(("cm_", "day_", "implied", "case"))]
    ids = []
    for c in full["claims"]:
        population = c["population_id"]
        if population in ("year", "study"):
            continue
        if population.startswith("gap-") and not any(r["claim_id"] == c["id"] for r in rows):
            continue
        if population not in ("carrier-month", "carrier-day") and not population.startswith("gap-"):
            if not any(u.split("/")[2] == month for u in narrow_units(population, rows)):
                continue
        ids.append(c["id"])
    subset = cut(full, ids)
    subset["example"] = {"none_because": "Exploratory month cut. The full example covers claims omitted here."}
    return subset, rows


if __name__ == "__main__":
    if json.loads((HERE / "contract.json").read_text())["investigation"] == "delay-audit-36m-retrospective":
        raise SystemExit("Use the private record procedure after a verified freeze.")
    folder_ = Path(sys.argv[2]) if sys.argv[2:] else HERE
    {"claimed": claimed, "tolerance": tolerance}[sys.argv[1]](folder_)
