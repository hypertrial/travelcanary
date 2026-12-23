"""Replay private position witnesses against original split tar members and BTS projections."""

import csv
import gzip
import hashlib
import io
import json
import os
import re
import sys
import tarfile
from bisect import bisect_right
from collections import defaultdict
from datetime import UTC, datetime, time, timedelta
from decimal import Decimal
from pathlib import Path
from zoneinfo import ZoneInfo

import duckdb

from aviation.adsb.archive import folders, parts_for, read_range
from aviation.adsb.source import address
from aviation.audit_sources import WINDOW


class SplitFile(io.RawIOBase):
    def __init__(self, parts):
        self.parts, self.pos = parts, 0
        self.offsets = [0]
        for part in parts:
            self.offsets.append(self.offsets[-1] + part.stat().st_size)
        self.size = self.offsets[-1]
        self.files = [p.open("rb") for p in parts]

    def readable(self):
        return True

    def seekable(self):
        return True

    def tell(self):
        return self.pos

    def seek(self, offset, whence=0):
        self.pos = (0 if whence == 0 else self.pos if whence == 1 else self.size) + offset
        if self.pos < 0:
            raise ValueError("negative seek")
        return self.pos

    def read(self, size=-1):
        size = min(self.size - self.pos, size if size >= 0 else self.size - self.pos)
        if size <= 0:
            return b""
        chunks = []
        while size:
            index = bisect_right(self.offsets, self.pos) - 1
            amount = min(size, self.offsets[index + 1] - self.pos)
            f = self.files[index]
            f.seek(self.pos - self.offsets[index])
            chunk = f.read(amount)
            if len(chunk) != amount:
                raise ValueError("truncated archive")
            chunks.append(chunk)
            self.pos += amount
            size -= amount
        return b"".join(chunks)

    def close(self):
        for f in self.files:
            f.close()
        super().close()


def members(parts, wanted):
    found = {}
    with SplitFile(parts) as stream, tarfile.open(fileobj=stream, mode="r:") as tar:
        for member in tar:
            if member.name in wanted:
                if member.name in found or not member.isfile():
                    raise ValueError("duplicate or invalid member")
                found[member.name] = (member.offset_data, member.size)
    if set(found) != set(wanted):
        raise ValueError("missing archive member")
    return found


def check_bts(db, work, record, zones, carrier="AS"):
    period, row = record["period"], int(record["csv_row"])
    if period not in WINDOW:
        raise ValueError("bad period")
    result = db.execute(
        "select * from read_parquet(?) where period=? and csv_row=?",
        [str(work / (period + ".parquet")), period, row],
    )
    names = [c[0] for c in result.description]
    rows = result.fetchall()
    if len(rows) != 1:
        raise ValueError("BTS row not unique")
    b = dict(zip(names, rows[0], strict=True))
    for key, source in [
        ("FlightDate", "FlightDate"),
        ("Origin", "Origin"),
        ("Dest", "Dest"),
        ("tail", "Tail_Number"),
        ("flight", "Flight_Number_Reporting_Airline"),
    ]:
        if str(b[source]) != record[key]:
            raise ValueError("BTS " + key + " mismatch")
    if record["leg_id"] != f"{period}_{row}" or b["Reporting_Airline"] != carrier:
        raise ValueError("BTS identity")
    if any(b[k] != 0 for k in ("Cancelled", "Diverted", "DivAirportLandings")):
        raise ValueError("BTS status")
    if (
        min(b["TaxiOut"], b["TaxiIn"]) < 0
        or b["AirTime"] <= 0
        or b["ActualElapsedTime"] != b["TaxiOut"] + b["AirTime"] + b["TaxiIn"]
    ):
        raise ValueError("BTS durations")
    start, end = int(record["takeoff"]), int(record["landing"])
    if end - start != b["AirTime"] * 60:
        raise ValueError("BTS airborne interval")

    def local(seconds, airport):
        return datetime.fromtimestamp(seconds, UTC).astimezone(zones[airport])

    def clock(dt):
        return dt.hour * 100 + dt.minute

    dep = local(start - b["TaxiOut"] * 60, b["Origin"])
    arr = local(end + b["TaxiIn"] * 60, b["Dest"])
    for dt, column in [
        (dep, "DepTime"),
        (arr, "ArrTime"),
        (local(start, b["Origin"]), "WheelsOff"),
        (local(end, b["Dest"]), "WheelsOn"),
    ]:
        if clock(dt) != (0 if b[column] == 2400 else b[column]):
            raise ValueError("BTS clock " + column)
    scheduled_clock = b["CRSDepTime"]
    delay = b["DepDelay"]
    if (
        scheduled_clock is None
        or delay is None
        or not 0 <= scheduled_clock <= 2400
        or scheduled_clock % 100 >= 60
    ):
        raise ValueError("BTS scheduled departure")
    scheduled_local = datetime.combine(b["FlightDate"], time()) + timedelta(
        hours=scheduled_clock // 100, minutes=scheduled_clock % 100
    )
    expected_departure = start - b["TaxiOut"] * 60
    possible = set()
    for fold in (0, 1):
        scheduled = scheduled_local.replace(tzinfo=zones[b["Origin"]], fold=fold)
        utc = scheduled.astimezone(UTC)
        if utc.astimezone(zones[b["Origin"]]).replace(tzinfo=None) == scheduled_local:
            possible.add(int(utc.timestamp()) + delay * 60)
    if expected_departure not in possible:
        raise ValueError("BTS scheduled departure and delay")
    return start, end


def check_point(data, ident, registration, flight, timestamp, lat, lon, prefix="ASA"):
    trace = json.loads(gzip.decompress(data), parse_float=Decimal)
    if (
        trace["icao"] != ident
        or trace.get("r", "").strip().upper() != registration
        or address(registration) != ident
    ):
        raise ValueError("trace aircraft identity")
    target = (Decimal(timestamp), Decimal(lat), Decimal(lon))
    for p in trace["trace"]:
        if len(p) <= 9 or p[1] is None or p[2] is None:
            continue
        actual = (
            Decimal(str(trace["timestamp"])) + Decimal(str(p[0])),
            Decimal(str(p[1])),
            Decimal(str(p[2])),
        )
        call = (p[8] or {}).get("flight", "").strip()
        call = re.sub(r"^([A-Z]{3})0+(?=[0-9])", r"\1", call)
        if (
            actual == target
            and p[3] not in ("ground", None)
            and p[9] == "adsb_icao"
            and call == prefix + str(int(flight))
        ):
            return
    raise ValueError("position/callsign not found in original member")


def run(evidence, raw, adsb, extra, work, out):
    if out.exists() or out.resolve().is_relative_to(Path(__file__).resolve().parents[1]):
        raise ValueError("private output required")
    observation_bytes = (evidence / "observations.csv").read_bytes()
    witness_bytes = (evidence / "witnesses.json").read_bytes()
    observations = list(csv.DictReader(io.StringIO(observation_bytes.decode("utf-8"), newline="")))
    witnesses = json.loads(witness_bytes)
    bycase = {w["case"]["case_id"]: w for w in witnesses}
    if (
        not observations
        or len(bycase) != len(witnesses)
        or len(observations) != len(bycase)
        or {r["case_id"] for r in observations} != set(bycase)
    ):
        raise ValueError("witness coverage mismatch")
    with (work / "airports.csv").open() as f:
        zones = {r["iata"]: ZoneInfo(r["tz"]) for r in csv.DictReader(f) if r["iata"]}
    zones["PBI"] = zones["DJT"]
    needed = defaultdict(dict)
    for row in observations:
        witness = bycase[row["case_id"]]
        for label in ("first", "second"):
            hit = witness[label]
            for day, sha in hit["sources"].items():
                old = needed[day].setdefault(hit["icao"], sha)
                if old != sha:
                    raise ValueError("conflicting source hashes")
    traces = {}
    for day, wanted in sorted(needed.items()):
        receipt = json.loads((raw / day / "receipt.json").read_text())
        _, folder = folders(extra if (extra / "2026-03-10" / day / "release.json").is_file() else adsb, day)
        parts, meta = parts_for(folder, day, False)
        if receipt["day"] != day or receipt["source_parts"] != {
            a["name"]: a["digest"] for a in meta["assets"]
        }:
            raise ValueError("release receipt mismatch")
        selected = [x for x in receipt["selected"] if x["icao"] in wanted]
        if len(selected) != len(wanted) or {x["icao"] for x in selected} != set(wanted):
            raise ValueError("receipt coverage")
        offsets = members(parts, {x["member"] for x in selected})
        for item in selected:
            offset, size = offsets[item["member"]]
            if size != item["bytes"] or item["sha256"] != wanted[item["icao"]]:
                raise ValueError("receipt member mismatch")
            data = read_range(parts, offset, size)
            if hashlib.sha256(data).hexdigest() != item["sha256"]:
                raise ValueError("archive member hash mismatch")
            traces[day, item["icao"]] = data
        print(day, len(selected), flush=True)
    with duckdb.connect() as db:
        for row in observations:
            w = bycase[row["case_id"]]
            records = [w["first_record"], w["second_record"]]
            if (
                w["case"]["leg_a"] != records[0]["leg_id"]
                or w["case"]["leg_b"] != records[1]["leg_id"]
                or w["case"]["clocks_agree"] != "true"
            ):
                raise ValueError("case identity")
            intervals = [check_bts(db, work, r, zones) for r in records]
            if records[0]["tail"] != records[1]["tail"]:
                raise ValueError("BTS tails differ")
            lo, hi = max(x[0] for x in intervals), min(x[1] for x in intervals)
            if hi <= lo or int(w["case"]["shared_minutes"]) * 60 != hi - lo:
                raise ValueError("overlap mismatch")
            for side, label, record in zip(("a", "b"), ("first", "second"), records, strict=True):
                hit = w[label]
                if row["icao_" + side] != hit["icao"] or not lo <= Decimal(row["time_" + side]) <= hi:
                    raise ValueError("address or time mismatch")
                found = False
                for day in hit["sources"]:
                    try:
                        check_point(
                            traces[day, hit["icao"]],
                            hit["icao"],
                            hit["registration"],
                            record["flight"],
                            row["time_" + side],
                            row["lat_" + side],
                            row["lon_" + side],
                        )
                    except ValueError as exc:
                        if str(exc) != "position/callsign not found in original member":
                            raise
                    else:
                        found = True
                if not found:
                    raise ValueError("observation missing")
            if (
                row["icao_a"] == row["icao_b"]
                or abs(Decimal(row["time_a"]) - Decimal(row["time_b"])) > 60
                or abs(Decimal(row["lat_a"]) - Decimal(row["lat_b"])) <= 2
            ):
                raise ValueError("pair separation mismatch")
    out.mkdir(mode=0o700, parents=True, exist_ok=False)
    summary = {
        "pairs": len(observations),
        "archive_days": len(needed),
        "archive_members": len(traces),
        "status": "passed",
        "input_sha256": {
            "observations.csv": hashlib.sha256(observation_bytes).hexdigest(),
            "witnesses.json": hashlib.sha256(witness_bytes).hexdigest(),
        },
        "limitation": "Part digests compared with release receipts; whole split files not rehashed. BTS projections checked, not original BTS CSV.",
    }
    (out / "summary.json").write_text(json.dumps(summary, indent=2) + "\n")
    print(summary)


if __name__ == "__main__":
    os.umask(0o077)
    if len(sys.argv) != 7:
        raise SystemExit("usage: rotation_replay.py evidence raw adsb extra work private-output")
    run(*(Path(x).resolve() for x in sys.argv[1:]))
