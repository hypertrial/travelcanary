"""Private coverage screen using the earlier, selectively indexed ADS-B traces."""

import csv
import gzip
import hashlib
import json
import re
from datetime import UTC, datetime, timedelta
from pathlib import Path

from aviation.adsb.archive import folders


def run(db, out):
    out = Path(out)
    root = out.parent / "adsb"
    # Pair by carrier, departure airport, calendar year and month. Row ordering makes
    # selection reproducible and prevents reusing a control within a stratum.
    db.execute(
        """create or replace temp table tracking_population as
        with cases as (
          select t.*, row_number() over (partition by t.carrier,t.Origin,year(t.FlightDate),month(t.FlightDate)
            order by t.period,t.csv_row) rn
          from times t join read_parquet(?) m using (period,csv_row)
        ), controls as (
          select t.*, row_number() over (partition by t.carrier,t.Origin,year(t.FlightDate),month(t.FlightDate)
            order by t.period,t.csv_row) rn
          from times t where t.Cancelled=0 and t.Diverted=0 and t.st is not null and t.fin>t.st
            and t.carrier is not null and t.Origin is not null and t.FlightDate is not null
            and not exists (select 1 from read_parquet(?) m where m.period=t.period and m.csv_row=t.csv_row)
        )
        select 'conflict' cohort,c.period,c.csv_row,c.tail,c.st,c.latest,c.fin,c.lastfin,
          c.period case_period,c.csv_row case_row from cases c
        union all
        select 'control',t.period,t.csv_row,t.tail,t.st,t.latest,t.fin,t.lastfin,c.period,c.csv_row
        from cases c join controls t on c.carrier=t.carrier and c.Origin=t.Origin
          and year(c.FlightDate)=year(t.FlightDate) and month(c.FlightDate)=month(t.FlightDate) and c.rn=t.rn
    """,
        [str(out / "movement.parquet")] * 2,
    )
    population = db.execute(
        "select * from tracking_population order by case_period,case_row,cohort"
    ).fetchall()
    names = [c[0] for c in db.description]
    cache = {}

    def entries(day):
        if day not in cache:
            # This edition covers 2026 only. Alternate releases are independent,
            # partially overlapping snapshots, not additional observation time.
            found = []
            if day.year == 2026:
                key = day.strftime("%m%d")
                paths = [folders(root, key)[0], root / "2026-03-10" / "alternate" / key]
                for folder in dict.fromkeys(paths):
                    path = folder / "matches.csv"
                    if path.is_file():
                        with path.open(newline="") as f:
                            found.extend((folder, r) for r in csv.DictReader(f))
            cache[day] = found
        return cache[day]

    rows = []
    for values in population:
        r = dict(zip(names, values, strict=True))
        start, end = r["st"], r["lastfin"]
        status, count = "invalid_interval", 0
        if start is not None and end is not None and end >= start:
            first = datetime.fromtimestamp(start * 60, UTC).date()
            last = datetime.fromtimestamp(end * 60, UTC).date()
            if (last - first).days > 7:
                status = "interval_too_long"
            else:
                status = "no_indexed_observations"
                seen = set()
                for i in range((last - first).days + 1):
                    for folder, match in entries(first + timedelta(days=i)):
                        if match["registration"].upper().strip() != (r["tail"] or ""):
                            continue
                        ident = match["icao"]
                        # Identifiers are checked before using them as file names.
                        if not re.fullmatch(r"~?[a-f0-9]{6}", ident):
                            raise ValueError("Invalid indexed aircraft identifier")
                        raw = (folder / (ident + ".json.gz")).read_bytes()
                        if hashlib.sha256(raw).hexdigest() != match["sha256"]:
                            raise ValueError("Indexed trace digest mismatch")
                        trace = json.loads(gzip.decompress(raw))
                        if trace["icao"] != ident or trace.get("r", "").upper().strip() != r["tail"]:
                            raise ValueError("Indexed trace identity mismatch")
                        for point in trace["trace"]:
                            timestamp = trace["timestamp"] + point[0]
                            if (
                                start * 60 <= timestamp <= end * 60
                                and len(point) > 3
                                and point[1] is not None
                                and point[2] is not None
                            ):
                                seen.add((timestamp, point[1], point[2]))
                count = len(seen)
                if count:
                    status = "indexed_observations"
        rows.append((*values, status, count))
    path = out / "tracking_coverage.csv"
    with path.open("w", newline="") as f:
        writer = csv.writer(f)
        writer.writerow([*names, "coverage", "position_observations"])
        writer.writerows(rows)
    cases = sum(r[0] == "conflict" for r in population)
    controls = len(population) - cases
    return {
        "conflicts": cases,
        "matched_controls": controls,
        "unmatched_conflicts": cases - controls,
        "indexed_observations": sum(r[-2] == "indexed_observations" for r in rows),
        "limits": "Selective earlier-study indexes; missing observations are unknown, not absence of tracking. "
        "Registration matches and positions do not establish flight identity or resolve a conflict. "
        "Copied traces are hash checked against the local index, not independently against archives. "
        "Controls match carrier, origin, year and month; selection is deterministic, not random.",
    }
