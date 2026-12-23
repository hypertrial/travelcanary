"""Replay historical separated observations against BTS projections and original archives."""

import csv
import gzip
import hashlib
import json
import os
import re
import sys
from decimal import Decimal
from pathlib import Path
from zoneinfo import ZoneInfo

import duckdb

from aviation.archive import ROOT, filehash
from scripts.rotation_historical import DAYS, PREFIX, parts, selection
from scripts.rotation_other_match import match
from scripts.rotation_replay import check_bts, check_point, members, read_range
from scripts.rotation_tracking_proof import FIELDS, read_rows


def run(patterns, work, archive, evidence, out):
    out = out.resolve()
    if out.exists() or out.is_relative_to(ROOT.resolve()) or out.is_relative_to(work.resolve()):
        raise ValueError("fresh private output required")
    details = json.loads((evidence / "details.json").read_bytes())
    observation_path = evidence / "observations.csv"
    with observation_path.open(newline="") as f:
        reader = csv.DictReader(f)
        if reader.fieldnames != list(FIELDS):
            raise ValueError("observation columns")
        rows = list(reader)
    ids = [r["case_id"] for r in rows]
    separated = {k for k, v in details["results"].items() if v == "separated"}
    if len(set(ids)) != len(ids) or set(ids) != separated:
        raise ValueError("pair coverage")
    if rows:
        read_rows(observation_path)
        if not (evidence / "Positions.lean").is_file():
            raise ValueError("missing certificate")
    elif (evidence / "Positions.lean").exists():
        raise ValueError("unexpected certificate")
    with (work / "airports.csv").open() as f:
        zones = {r["iata"]: ZoneInfo(r["tz"]) for r in csv.DictReader(f) if r["iata"]}
    if "DJT" in zones:
        zones["PBI"] = zones["DJT"]
    records = {}
    for hit in details["records"]:
        leg = hit["leg"]
        key = (leg["period"], leg["csv_row"])
        if key in records:
            raise ValueError("duplicate leg record")
        records[key] = hit
    selected_legs = selection(patterns) if rows else {}
    # Verify each original archive and receipt once, and seek only requested members.
    source_data = {}
    if rows:
        for day in DAYS:
            paths, receipt = parts(archive, day)
            saved = details["sources"][day]
            if receipt != {k: saved[k] for k in ("metadata_sha256", "parts")}:
                raise ValueError("archive receipt mismatch")
            selected = saved["selected_members"]
            names = [item["member"] for item in selected]
            idents = [item["icao"] for item in selected]
            if len(set(names)) != len(names) or len(set(idents)) != len(idents):
                raise ValueError("duplicate selected member")
            wanted = {r["icao_" + side] for r in rows for side in "ab"}
            chosen = [item for item in selected if item["icao"] in wanted]
            offsets = members(paths, {item["member"] for item in chosen}) if chosen else {}
            for item in chosen:
                offset, size = offsets[item["member"]]
                if size > 16 * 1024**2:
                    raise ValueError("invalid member size")
                data = read_range(paths, offset, size)
                if hashlib.sha256(data).hexdigest() != item["sha256"]:
                    raise ValueError("archive member mismatch")
                source_data[day, item["icao"]] = data
    with duckdb.connect() as db:
        db.from_parquet(str(patterns / "legs.parquet")).create_view("flagged")
        for row in rows:
            m = re.fullmatch(r"(\d{4}-\d{2})_(\d+)_(\d{4}-\d{2})_(\d+)", row["case_id"])
            if not m:
                raise ValueError("invalid case id")
            ma, ra, mb, rb = m.groups()
            cases = db.execute(
                """select a_start,b_start,a_end,b_end,clocks_agree from read_parquet(?)
                   where a_month=? and a_row=? and b_month=? and b_row=?""",
                [str(patterns / "cases.parquet"), ma, int(ra), mb, int(rb)],
            ).fetchall()
            if len(cases) != 1 or cases[0][4] is not True:
                raise ValueError("case identity or clocks")
            case = cases[0]
            intervals, tails = [], []
            for side, period, number in (("a", ma, ra), ("b", mb, rb)):
                result = db.execute(
                    """select FlightDate::varchar,Origin,Dest,carrier,tail,
                    Flight_Number_Reporting_Airline,period,csv_row,(st+TaxiOut)*60,(fin-TaxiIn)*60
                    from flagged where period=? and csv_row=?""",
                    [period, int(number)],
                ).fetchall()
                if len(result) != 1:
                    raise ValueError("leg identity")
                record = dict(
                    zip(
                        (
                            "FlightDate",
                            "Origin",
                            "Dest",
                            "carrier",
                            "tail",
                            "flight",
                            "period",
                            "csv_row",
                            "takeoff",
                            "landing",
                        ),
                        result[0],
                        strict=True,
                    )
                )
                record["leg_id"] = f"{period}_{number}"
                if record["carrier"] not in PREFIX:
                    raise ValueError("carrier")
                hit = records[(period, int(number))]
                leg = hit["leg"]
                eligible_days = {day for day, legs in selected_legs.items() if leg in legs}
                if not eligible_days:
                    raise ValueError("leg selection mismatch")
                if (
                    any(
                        leg[k] != record[k]
                        for k in ("period", "csv_row", "tail", "carrier", "flight", "Origin", "Dest")
                    )
                    or leg["takeoff"] != record["takeoff"]
                    or leg["landing"] != record["landing"]
                ):
                    raise ValueError("leg record mismatch")
                candidates = hit["candidates"]
                if (
                    len(candidates) != 1
                    or candidates[0][0] != row["icao_" + side]
                    or hit["status"] not in ("same", "different")
                ):
                    raise ValueError("candidate mismatch")
                ident, registration = candidates[0]
                intervals.append(check_bts(db, work, record, zones, record["carrier"]))
                tails.append(record["tail"])
                found = False
                for day in DAYS:
                    data = source_data.get((day, ident))
                    if data is None or day not in eligible_days:
                        continue
                    try:
                        check_point(
                            data,
                            ident,
                            registration,
                            record["flight"],
                            row["time_" + side],
                            row["lat_" + side],
                            row["lon_" + side],
                            PREFIX[record["carrier"]],
                        )
                    except ValueError as exc:
                        if str(exc) != "position/callsign not found in original member":
                            raise
                        continue
                    trace = json.loads(gzip.decompress(data))
                    points = []
                    for p in trace["trace"]:
                        if p[1] is not None and p[2] is not None:
                            call = re.sub(
                                r"^([A-Z]{3})0+(?=[0-9])", r"\1", ((p[8] or {}).get("flight") or "").strip()
                            )
                            points.append((trace["timestamp"] + p[0], p[1], p[2], p[3], call, p[9]))
                    if match(leg, points) is None:
                        raise ValueError("trace does not match leg")
                    found = True
                if not found:
                    raise ValueError("observation missing from selected members")
            lo, hi = max(x[0] for x in intervals), min(x[1] for x in intervals)
            if (
                tails[0] != tails[1]
                or hi <= lo
                or lo != max(case[0], case[1]) * 60
                or hi != min(case[2], case[3]) * 60
                or intervals != [(case[0] * 60, case[2] * 60), (case[1] * 60, case[3] * 60)]
                or not all(lo <= Decimal(row["time_" + side]) <= hi for side in "ab")
                or row["icao_a"] == row["icao_b"]
                or abs(Decimal(row["time_a"]) - Decimal(row["time_b"])) > 60
                or abs(Decimal(row["lat_a"]) - Decimal(row["lat_b"])) <= 2
            ):
                raise ValueError("pair interval or separation")
    out.mkdir(mode=0o700, parents=True)
    summary = {
        "status": "passed" if rows else "inconclusive",
        "pairs": len(rows),
        "observations_sha256": filehash(observation_path),
        "limitation": "Checks BTS projections, not original BTS CSV; selected candidate uniqueness is not independently rescanned. A Lean source file is required but its compilation is not repeated.",
    }
    (out / "summary.json").write_text(json.dumps(summary, indent=2) + "\n")
    return summary


if __name__ == "__main__":
    os.umask(0o077)
    if len(sys.argv) != 6:
        raise SystemExit("usage: rotation_historical_replay PATTERNS WORK ARCHIVE EVIDENCE OUTPUT")
    print(run(*(Path(x).resolve() for x in sys.argv[1:])))
