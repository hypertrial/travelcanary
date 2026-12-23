"""Private inventory of historical exception indicators, not event determinations."""

import csv
import hashlib
import json
import os
import sys
from collections import Counter
from pathlib import Path

import duckdb

from scripts.rotation_rules import MONTHS, ROOT


def digest(path):
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def summarize(db, paths):
    db.from_parquet([str(p) for p in paths]).create_view("legs")
    return db.execute("""with classified as (select period,
      case when Cancelled is null or Diverted is null or Cancelled not in (0,1) or Diverted not in (0,1) or (Cancelled=1 and Diverted=1) then 'unknown_status'
      when Cancelled=1 then 'cancelled' when Diverted=1 then 'diverted'
      when ArrDelay is null or ArrDel15 is null or ArrDel15 not in (0,1) then 'unknown_arrival'
      when (ArrDelay>=15) != (ArrDel15=1) then 'arrival_flag_conflict'
      when ArrDelay>=15 then 'late' else 'not_late' end population,
      case when DivAirportLandings is null then 'unknown' when DivAirportLandings=0 then 'no_recorded_landing'
      when DivAirportLandings=9 then 'code_9_review' else 'recorded_landing_review' end marker,
      case when Tail_Number is null or trim(Tail_Number)='' then 'missing'
      when regexp_full_match(upper(trim(Tail_Number)), 'N[1-9][A-Z0-9]{0,4}') then 'eligible_format'
      else 'other_format' end tail,
      case when coalesce(nullif(trim(Div1TailNum),''),nullif(trim(Div2TailNum),'')) is null then 'no_diversion_tail'
      when Tail_Number is null or trim(Tail_Number)='' then 'diversion_tail_main_unknown'
      when (nullif(trim(Div1TailNum),'') is not null and upper(trim(Div1TailNum))<>upper(trim(Tail_Number)))
        or (nullif(trim(Div2TailNum),'') is not null and upper(trim(Div2TailNum))<>upper(trim(Tail_Number))) then 'different_diversion_tail'
      else 'same_diversion_tail' end diversion_tail,
      case when ArrDelay is null or DepDelay is null or ActualElapsedTime is null or CRSElapsedTime is null then 'unknown'
      when ArrDelay=DepDelay+ActualElapsedTime-CRSElapsedTime then 'consistent' else 'mismatch' end delay_clock,
      case when ActualElapsedTime is null or TaxiOut is null or TaxiIn is null or AirTime is null then 'unknown'
      when ActualElapsedTime=TaxiOut+TaxiIn+AirTime then 'consistent' else 'mismatch' end elapsed_clock
      from legs)
      select period,population,marker,tail,diversion_tail,delay_clock,elapsed_clock,count(*) as row_count
      from classified group by all order by all""").fetchall()


def reconcile(rows, rules_path):
    actual = Counter()
    for period, population, marker, *rest in rows:
        actual[(period, population, marker)] += rest[-1]
    with rules_path.open(newline="") as f:
        expected = {
            (r["period"], r["population"], r["exception_screen"]): int(r["rows"]) for r in csv.DictReader(f)
        }
    if dict(actual) != expected:
        raise ValueError("population totals differ from rotation-rules")


def source_comparison(source, audit):
    result = []
    for month in MONTHS:
        projection = json.loads((source / f"{month}.json").read_text())
        original = projection[0][0]["sha256"]
        table = json.loads((audit / "tables" / f"{month}.json").read_text())
        audited = table["inputs"]["sources"]["flights"]["sha256"]
        result.append((month, original, audited, original == audited))
    return result


def write_csv(path, header, rows):
    with path.open("w", newline="") as f:
        w = csv.writer(f)
        w.writerow(header)
        w.writerows(rows)


def run(source, rules, audit, output):
    source, rules, audit, output = (p.resolve() for p in (source, rules, audit, output))
    if (
        output.exists()
        or output.is_relative_to(ROOT)
        or any(output.is_relative_to(p) or p.is_relative_to(output) for p in (source, rules, audit))
    ):
        raise ValueError("output must be a fresh private directory outside the inputs and repository")
    paths = sorted(source.glob("20??-??.parquet"))
    if tuple(p.stem for p in paths) != MONTHS:
        raise ValueError("expected exactly the 36 registered monthly partitions")
    manifest = json.loads((rules / "manifest.json").read_text())
    hashes = {p.name: digest(p) for p in paths}
    if hashes != manifest["inputs_sha256"]:
        raise ValueError("rotation-rules input fingerprints differ")
    comparisons = source_comparison(source, audit)
    output.mkdir(mode=0o700, parents=True)
    with duckdb.connect(
        config={"threads": 2, "memory_limit": "1500MB", "temp_directory": str(output / "spill")}
    ) as db:
        rows = summarize(db, paths)
        histories = db.execute(
            "select period,screen,count(*) from read_parquet(?) group by all order by all",
            [str(source / "pairs.parquet")],
        ).fetchall()
    reconcile(rows, rules / "populations.csv")
    write_csv(
        output / "patterns.csv",
        ("period", "population", "marker", "tail", "diversion_tail", "delay_clock", "elapsed_clock", "rows"),
        rows,
    )
    write_csv(output / "history_screens.csv", ("period", "screen", "rows"), histories)
    write_csv(
        output / "audit_source_comparison.csv",
        ("period", "projection_source_sha256", "audit_source_sha256", "match"),
        comparisons,
    )
    (output / "manifest.json").write_text(
        json.dumps(
            {
                "inputs_sha256": hashes,
                "pairs_sha256": digest(source / "pairs.parquet"),
                "rules_manifest_sha256": digest(rules / "manifest.json"),
                "rules_populations_sha256": digest(rules / "populations.csv"),
                "audit_tables_sha256": {f"{m}.json": digest(audit / "tables" / f"{m}.json") for m in MONTHS},
                "projection_receipts_sha256": {f"{m}.json": digest(source / f"{m}.json") for m in MONTHS},
                "script_sha256": digest(Path(__file__)),
                "duckdb": duckdb.__version__,
                "scope": "Indicators only; event identity, swaps, returns and exception eligibility are unresolved.",
            },
            indent=2,
        )
        + "\n"
    )


if __name__ == "__main__":
    os.umask(0o077)
    if len(sys.argv) != 5:
        raise SystemExit("usage: python -m scripts.rotation_exceptions SOURCE RULES AUDIT OUTPUT")
    run(*(Path(p) for p in sys.argv[1:]))
