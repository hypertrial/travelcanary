"""First reader for any set of months: the one-month reshaping, with the month of each file from sources.csv.
The computation stays the study's (study.py)."""
import csv
import sys
import tempfile
from collections import defaultdict
from pathlib import Path

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
import study

FILES = {kind: {r["month"]: r for r in study.read_csv(HERE / "readers" / folder / "sources.csv")}
         for kind, folder in (("dot", "dot-pdf"), ("bts", "bts-zip"))}
MONTH_OF = {r["sha256"]: m for files in FILES.values() for m, r in files.items()}
MONTHS = sorted(FILES["bts"])
assert len(MONTHS) == 36 and MONTHS == sorted(FILES["dot"])
NARROW = {"republic-sep": ["2025-09/YX"], "delta": ["2024-04/DL"], "jetblue": ["2025-11/B6"],
          "southwest": ["2026-10/WN"], "southwest-nov": ["2025-11/WN"]}
GAPS = ("gap-zero", "gap-1", "gap-2", "gap-10-37")
month_unit = lambda month, code: f"audit/{month[:4]}/{month}/{code}"


def narrow_units(population, claimed):
    """table3's units are the ones the claimed file names; the others are fixed by the claim."""
    if population == "table3-rows":
        return sorted({r["unit_ref"] for r in claimed if r["claim_id"] == "table3"})
    return [month_unit(*ref.split("/")) for ref in NARROW[population]]


class Reader:
    def __init__(self, months, claimed_path):
        self.months, self.claimed, self._frame = months, claimed_path, None

    def expected_units(self, contract):
        if self._frame is None:
            carriers, days = [], []
            for month in self.months:
                study.MONTH = month
                carriers += [month_unit(month, code) for code, _ in study.dot_rows(study.BASE / FILES["dot"][month]["sha256"])]
                with tempfile.TemporaryDirectory() as folder:
                    db, _ = study.connect(study.BASE / FILES["bts"][month]["sha256"], folder)
                    days += [f"{month_unit(month, c)}/{d}" for c, d in
                             db.execute("SELECT DISTINCT Reporting_Airline, FlightDate FROM raw ORDER BY 1, 2").fetchall()]
                    db.close()
            self._frame = sorted(carriers), sorted(days)
        carriers, days = self._frame
        claimed = study.read_csv(self.claimed)
        pairs = sorted({(r["claim_id"], r["unit_ref"]) for r in claimed if r["claim_id"] in GAPS})
        years = sorted({"audit/" + m[:4] for m in self.months})
        levels = {"carrier-month": carriers, "carrier-day": days, "year": years, "study": ["audit"]}
        for claim in contract["claims"]:
            population = claim["population_id"]
            if population not in GAPS:
                units = levels.get(population) or narrow_units(population, claimed)
                pairs += [(claim["id"], unit) for unit in units]
        return pairs

    def decode(self, raw_path, contract):
        fields = {t["id"]: [f["id"] for f in t["fields"]] for t in contract["tables"]}
        magic = raw_path.open("rb").read(4)
        if magic in (b"%PDF", b"PK\x03\x04"):
            study.MONTH = month = MONTH_OF[study.sha(raw_path)]
        if magic == b"%PDF":
            for code, printed in study.dot_rows(raw_path):
                values = {name: printed[name] for name in fields["dot"]}
                unit = month_unit(month, code)
                yield {"unit_ref": unit, "table": "dot", "ref": code, "values": values}
                row = {"unit": unit, "carrier": code, "month": month, **values}
                for place in [unit, *levels_above(month, contract)]:
                    yield {"unit_ref": place, "table": "dotrows", "ref": f"{month} {code}", "values": row}
        elif magic == b"PK\x03\x04":
            for date, carrier, values in study.flight_rows(raw_path):
                yield {"unit_ref": f"{month_unit(month, carrier)}/{date}", "table": "flight", "ref": values["row"],
                       "values": values}
        else:
            lines = study.read_csv(raw_path)
            if lines and "row" in lines[0]:  # golden and worked-example layout, taken as written
                rows = defaultdict(dict)
                for r in lines:
                    rows[r["unit_ref"], r["table"], r["row"]][r["field"]] = r["value"]
                for (unit, table, row), cells in rows.items():
                    assert set(cells) <= set(fields[table]), (table, sorted(cells))
                    yield {"unit_ref": unit, "table": table, "ref": f"{table} {row}",
                           "values": {name: cells.get(name, "") for name in fields[table]}}
                return
            found = defaultdict(dict)
            for r in lines:
                if r["table"]:  # the draft lists untested numbers with a blank table
                    cells = found[r["unit_ref"], r["table"]]
                    # ROWS.md section 5: stop on a line naming unit, or lines that disagree
                    if r["field"] == "unit" or cells.setdefault(r["field"], r["value"]) != r["value"]:
                        raise ValueError(f"claimed values: {r['unit_ref']} {r['table']}.{r['field']} is unit or disagrees")
            for (unit, table), cells in found.items():
                if table not in fields:
                    continue  # a study or year table that this cut of the contract has no claim for
                if "unit" in fields[table]:
                    cells["unit"] = unit
                assert set(cells) <= set(fields[table]), (table, sorted(cells))
                values = {name: cells.get(name, "") for name in fields[table]}
                ref = f"{table} {unit}"
                yield {"unit_ref": unit, "table": table, "ref": ref, "values": values}
                if table.startswith("day_"):  # again, as a record of its carrier-month
                    yield {"unit_ref": unit.rsplit("/", 1)[0], "table": "days_" + table[4:], "ref": ref, "values": values}
                if table == "implied" and "study_implied" in fields:  # the claimed gap again, as a record of the study
                    yield {"unit_ref": "audit", "table": "study_implied", "ref": ref, "values": {"unit": unit, "gap": values["gap"]}}
                copy = "cms_" + table[3:]
                if table.startswith("cm_") and copy in fields:  # again, as a record of its year and of the study
                    for place in levels_above(unit.split("/")[2], contract):
                        if copy == "cms_zero" and place != "audit":
                            continue  # no year claim uses it
                        yield {"unit_ref": place, "table": copy, "ref": ref, "values": values}


def levels_above(month, contract):
    kinds = {c["population_id"] for c in contract["claims"]}
    return ([f"audit/{month[:4]}"] if "year" in kinds else []) + (["audit"] if "study" in kinds else [])
