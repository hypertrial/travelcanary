"""Recheck each separated non-Alaska pair using the split tar, decimal points and projected clocks."""

import csv
import hashlib
import json
import os
import sys
from datetime import UTC, datetime
from decimal import Decimal
from pathlib import Path
from zoneinfo import ZoneInfo

import duckdb

from aviation.adsb.archive import folders, parts_for
from aviation.archive import ROOT, filehash
from scripts.rotation_other import PREFIX
from scripts.rotation_replay import check_bts, check_point, members, read_range


def run(patterns, work, archive, raw, evidence, out):
    if out.is_relative_to(ROOT):
        raise ValueError("private output required")
    with (work / "airports.csv").open() as f:
        zones = {r["iata"]: ZoneInfo(r["tz"]) for r in csv.DictReader(f) if r["iata"]}
    details = json.loads((evidence / "details.json").read_bytes())
    with (evidence / "observations.csv").open() as f:
        rows = list(csv.DictReader(f))
    if not rows or sorted(r["case_id"] for r in rows) != sorted(
        k for k, v in details["results"].items() if v == "separated"
    ):
        raise ValueError("pair coverage")
    source_hashes = {}
    with duckdb.connect() as db:
        db.from_parquet(str(patterns / "legs.parquet")).create_view("flagged")
        for obs in rows:
            ma, ra, mb, rb = obs["case_id"].split("_")
            tails = set()
            intervals = []
            for side, period, row in [("a", ma, ra), ("b", mb, rb)]:
                (leg,) = db.execute(
                    """select FlightDate::varchar as FlightDate,Origin,Dest,carrier,tail,
                Flight_Number_Reporting_Airline flight,period,csv_row,(st+TaxiOut)*60 takeoff,(fin-TaxiIn)*60 landing
                from flagged where period=? and csv_row=?""",
                    [period, int(row)],
                ).fetchall()
                record = dict(
                    zip(
                        [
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
                        ],
                        leg,
                        strict=True,
                    )
                )
                record["leg_id"] = f"{period}_{row}"
                tails.add(record["tail"])
                intervals.append(check_bts(db, work, record, zones, record["carrier"]))
                t = obs["time_" + side]
                day = datetime.fromtimestamp(float(t), UTC).strftime("%m%d")
                receipt = raw / day / "receipt.json"
                if filehash(receipt) != details["sources"][day]:
                    raise ValueError("changed source receipt")
                ident = obs["icao_" + side]
                (item,) = [r for r in json.loads(receipt.read_bytes())["selected"] if r["icao"] == ident]
                parts, _ = parts_for(folders(archive, day)[1], day, False)
                offset, size = members(parts, {item["member"]})[item["member"]]
                if size != item["bytes"] or size > 16 * 1024**2:
                    raise ValueError("invalid size")
                data = read_range(parts, offset, size)
                if hashlib.sha256(data).hexdigest() != item["sha256"]:
                    raise ValueError("member mismatch")
                source_hashes[day + "_" + ident] = item["sha256"]
                (hit,) = [
                    x
                    for x in details["records"]
                    if x["leg"]["period"] == period and x["leg"]["csv_row"] == int(row)
                ]
                ((_, reg),) = hit["candidates"]
                check_point(
                    data,
                    ident,
                    reg,
                    record["flight"],
                    t,
                    obs["lat_" + side],
                    obs["lon_" + side],
                    PREFIX[record["carrier"]],
                )
            if len(tails) != 1 or not all(
                a <= Decimal(obs["time_" + side]) <= b for a, b in intervals for side in "ab"
            ):
                raise ValueError("tail or interval")
    out.mkdir(mode=0o700)
    (out / "summary.json").write_text(
        json.dumps(
            dict(
                pairs=len(rows), observations=filehash(evidence / "observations.csv"), members=source_hashes
            ),
            indent=2,
        )
    )


if __name__ == "__main__":
    os.umask(0o077)
    run(*(Path(x).resolve() for x in sys.argv[1:]))
