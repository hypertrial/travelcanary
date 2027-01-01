"""Hand-built job for own runs. Usage: python3 -B build_job.py <dir> [YYYY-MM ...]   (no month = all 36)"""
import csv
import hashlib
import json
import sys
from pathlib import Path

import second_reader as reader

ROOT = Path(reader.READERS).parent
CLAIMED = ROOT / "delay-audit-v3/full/claimed-values.csv"
COUNTS = "unit rows ambiguous_outcome cancelled diverted"
LATE = "unit late_arrivals late_code_9"
CAUSE = "unit late_missing_any_cause late_cause_conserving"
ZERO = "unit late_five_zero late_five_zero_code_9 five_zero_arrival_delay_minutes"
CM_LATE = LATE + " late_missing_any_cause late_cause_conserving wn_window_late other_window_late f9_missing oo_code9"
CM_ZERO = ZERO + " wn_window_zero other_window_zero sep_oct_2025_zero wn_zero oo_zero_code9"
DOT = " ".join(reader.DOT)
TABLES = {
    "dot": DOT, "dotrows": DOT + " unit carrier month",
    "flight": "row cancelled diverted arr_delay arr_del15 carrierdelay weatherdelay nasdelay securitydelay "
              "lateaircraftdelay div_airport_landings unattributed_minutes ambiguous",
    "day_counts": COUNTS, "days_counts": COUNTS, "cm_counts": COUNTS, "cms_counts": COUNTS,
    "day_late": LATE, "days_late": LATE, "day_late_causes": CAUSE, "days_late_causes": CAUSE,
    "day_zero": ZERO, "days_zero": ZERO, "cm_late": CM_LATE, "cms_late": CM_LATE,
    "cm_zero": CM_ZERO, "cms_zero": CM_ZERO, "implied": "late cause_sum gap", "study_implied": "unit gap",
    "case": "late cause_sum gap zeros gap_less_z ambiguous scheduled on_time cancelled diverted bts_rows "
            "bts_late rows_diff late_diff late_pct pct_sum pct_upper pct_centre shortfall carrier_delay weather nas "
            "security late_aircraft carrier_delay_pct weather_pct nas_pct security_pct late_aircraft_pct range_low "
            "range_high substitute new_gap",
    "period": "carrier_months rows dot_late late_arrivals",
    "study_counts": "rows ambiguous_outcome",
    "study_late": "late_arrivals late_code_9 late_missing_any_cause late_cause_conserving",
    "study_zero": "late_five_zero late_five_zero_code_9 five_zero_arrival_delay_minutes",
    "dot_total": "rows scheduled on_time cancelled diverted late cause_sum gap",
    "share": "excluded_rows excluded_pct", "wn_gaps": "gap_sum",
    "subsets": "wn_window_late other_window_late f9_missing oo_code9 wn_window_zero other_window_zero "
               "sep_oct_2025_zero wn_zero oo_zero_code9",
}


def source(name, path):
    with open(path, "rb") as f:
        return {"id": name, "path": str(path), "sha256": hashlib.file_digest(f, "sha256").hexdigest()}


def main(directory, months):
    directory = Path(directory).resolve()
    directory.mkdir(parents=True, exist_ok=True)
    maps = {}
    for name, sub in (("dot", "dot-pdf"), ("bts", "bts-zip")):
        with open(f"{reader.READERS}/{sub}/sources.csv", newline="") as f:
            maps[name] = {x["month"]: x for x in csv.DictReader(f)}
    full = not months
    months = months or sorted(maps["dot"])
    sources = [{"id": k, "path": maps[k][m]["path"], "sha256": maps[k][m]["sha256"]} for m in months for k in maps]
    with open(CLAIMED, encoding="utf-8", newline="") as f:
        header, *lines = f.readlines()  # no field of this file holds a newline
    claimed = CLAIMED
    if not full:
        claimed = directory / "claimed-values.csv"
        lines = [x for x, r in zip(lines, csv.reader(lines)) if r[1].split("/")[2:3] and r[1].split("/")[2] in months]
        claimed.write_text(header + "".join(lines), encoding="utf-8")
    sources.append(source("claimed", claimed))
    rows = list(csv.DictReader([header, *lines]))
    claims = sorted(reader.DAY_CLAIMS | reader.MONTH_CLAIMS)
    claims += sorted({r["claim_id"] for r in rows} & reader.CLAIMED_UNIT_CLAIMS)
    claims += sorted(c for c, unit in reader.CASE_CLAIMS.items() if unit.split("/")[2] in months)
    if full:
        claims += ["period", *sorted(reader.STUDY_CLAIMS)]
    job = {"sources": sources,
           "tables": [{"id": t, "fields": [{"id": x} for x in fs.split()]} for t, fs in TABLES.items()],
           "claims": [{"id": c} for c in claims], "verdicts": False, "output": str(directory / "output.jsonl")}
    (directory / "job.json").write_text(json.dumps(job, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2:])
