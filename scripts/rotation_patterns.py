"""Private descriptive inventory of non-Alaska airborne-overlap witnesses.

These screens generate competing explanations, not aircraft identifications or causes.
Archive names indicate local presence only, not completeness or trace coverage.
"""

import json
import os
import re
import sys
from collections import defaultdict
from datetime import UTC, datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from aviation.archive import ROOT
from scripts.rotation_evidence import validate_air
from scripts.rotations import connect


def archive_index(root):
    found = defaultdict(list)
    pattern = re.compile(r"^v(\d{4})\.(\d{2})\.(\d{2})-.*\.tar\.([a-z]+)$")
    for path in sorted(root.rglob("*.tar.*")):
        match = pattern.fullmatch(path.name)
        if match and path.is_file():
            date = "-".join(match.group(i) for i in (1, 2, 3))
            found[date].append(str(path.relative_to(root)))
    return dict(found)


def utc_dates(start, end):
    first = datetime.fromtimestamp(start * 60, UTC).date()
    last = datetime.fromtimestamp(end * 60, UTC).date()
    if last < first:
        raise ValueError("negative interval")
    return [(first + timedelta(days=i)).isoformat() for i in range((last - first).days + 1)]


def dst_context(minute, zone):
    """Describe offset and nearby offset changes without treating them as proof of error."""
    try:
        tz = ZoneInfo(zone)
    except (ZoneInfoNotFoundError, TypeError):
        return {"offset_minutes": None, "transition_within_24h": None}
    instant = datetime.fromtimestamp(minute * 60, UTC)
    offsets = [(instant + timedelta(hours=h)).astimezone(tz).utcoffset() for h in (-24, 0, 24)]
    return {
        "offset_minutes": int(offsets[1].total_seconds() // 60),
        "transition_within_24h": len(set(offsets)) > 1,
    }


def run(work, archive, output):
    work, archive, output = (p.resolve() for p in (work, archive, output))
    if output.exists():
        raise ValueError("output must be a fresh private directory")
    if not archive.is_dir():
        raise ValueError("missing archive directory")
    if output.is_relative_to(ROOT) or output.is_relative_to(work) or output.is_relative_to(archive):
        raise ValueError("private output required")
    validate_air(work)
    output.mkdir(mode=0o700, parents=True)
    archives = archive_index(archive)
    with connect(work) as db:
        db.from_parquet(str(work / "times.parquet")).create_view("times")
        db.from_parquet(str(work / "air_evidence.parquet")).create_view("evidence")
        db.execute("""create temp table cases as
            select e.*,a.tail,a.carrier,a.FlightDate a_date,b.FlightDate b_date,
            a.Origin a_origin,a.Dest a_dest,b.Origin b_origin,b.Dest b_dest,
            a.zone a_zone,b.zone b_zone,a.st a_gate_start,a.fin a_gate_end,
            b.st b_gate_start,b.fin b_gate_end,a.latest a_latest,b.latest b_latest,
            case when a.Origin=b.Origin and a.Dest=b.Dest then 'same_route'
                 when a.Dest=b.Origin then 'a_to_b'
                 when b.Dest=a.Origin then 'b_to_a'
                 when a.Origin=b.Origin then 'same_origin'
                 when a.Dest=b.Dest then 'same_destination'
                 else 'different_endpoints' end endpoint_pattern,
            case when a_start=b_start and a_end=b_end then 'identical'
                 when a_start<=b_start and a_end>=b_end then 'a_contains_b'
                 when b_start<=a_start and b_end>=a_end then 'b_contains_a'
                 else 'partial_overlap' end timing_pattern
            from evidence e join times a on e.a_month=a.period and e.a_row=a.csv_row
            join times b on e.b_month=b.period and e.b_row=b.csv_row
            where a.carrier<>'AS' or b.carrier<>'AS'""")
        count = db.execute("select count(*) from cases").fetchone()[0]
        if (
            count
            != db.execute("select count(*) from evidence").fetchone()[0]
            - db.execute(
                """select count(*) from evidence e join times a on e.a_month=a.period and e.a_row=a.csv_row
            join times b on e.b_month=b.period and e.b_row=b.csv_row
            where a.carrier='AS' and b.carrier='AS'"""
            ).fetchone()[0]
        ):
            raise ValueError("missing or duplicated case joins")
        db.execute("""create temp table flagged as select a_month period,a_row csv_row from cases
            union select b_month,b_row from cases""")
        db.execute("""create temp table controls as select a.period case_period,a.csv_row case_row,
            b.period control_period,b.csv_row control_row,a.tail case_tail,b.tail control_tail,
            a.carrier,a.FlightDate,a.Origin,a.Dest,a.st case_start,b.st control_start
            from flagged f join times a using(period,csv_row)
            join times b on a.carrier=b.carrier and a.FlightDate=b.FlightDate
                and a.Origin=b.Origin and a.Dest=b.Dest
            where b.tail is not null and a.tail<>b.tail and b.st is not null
                and not exists (select 1 from flagged x where x.period=b.period and x.csv_row=b.csv_row)
            qualify row_number() over(partition by a.period,a.csv_row
                order by abs(a.st-b.st),b.period,b.csv_row)=1""")
        db.execute("""create temp table labels as select f.period case_period,f.csv_row case_row,
            a.FlightDate,a.Reporting_Airline,a.Flight_Number_Reporting_Airline,a.Origin,a.Dest,
            a.Tail_Number case_tail,b.period candidate_period,b.csv_row candidate_row,
            b.Tail_Number candidate_tail
            from flagged f join legs a using(period,csv_row)
            join legs b on a.FlightDate=b.FlightDate and a.Reporting_Airline=b.Reporting_Airline
                and a.Flight_Number_Reporting_Airline=b.Flight_Number_Reporting_Airline
                and a.Origin=b.Origin and a.Dest=b.Dest
            where (a.period,a.csv_row)<>(b.period,b.csv_row)""")
        # Nearby registrations are only possible transcription alternatives; neither
        # similarity nor temporal overlap identifies the aircraft actually used.
        db.execute("""create temp table similar_labels as select a.period case_period,a.csv_row case_row,
            a.tail case_tail,b.period candidate_period,b.csv_row candidate_row,b.tail candidate_tail,
            a.carrier,a.FlightDate,a.Origin case_origin,a.Dest case_dest,
            b.Origin candidate_origin,b.Dest candidate_dest,
            a.st case_start,b.st candidate_start,levenshtein(a.tail,b.tail) edit_distance
            from flagged f join times a using(period,csv_row)
            join times b on a.carrier=b.carrier and a.FlightDate=b.FlightDate
                and b.tail<>a.tail and b.st between a.st-720 and a.st+720
            where a.tail is not null and b.tail is not null and levenshtein(a.tail,b.tail)=1""")
        for name in ("cases", "controls", "labels", "similar_labels"):
            db.execute(f"copy (from {name}) to ? (format parquet)", [str(output / f"{name}.parquet")])
        db.execute(
            """copy (select t.*, l.Flight_Number_Reporting_Airline,l.WheelsOff,l.WheelsOn
            from times t join legs l using(period,csv_row) where (t.period,t.csv_row) in
            (select period,csv_row from flagged union select control_period,control_row from controls))
            to ? (format parquet)""",
            [str(output / "legs.parquet")],
        )
        db.execute(
            """copy (select tail,carrier,a_date,count(*) pairs,
            count(distinct (a_month,a_row)) + count(distinct (b_month,b_row)) endpoint_count_upper_bound
            from cases group by 1,2,3) to ? (format parquet)""",
            [str(output / "tail_dates.parquet")],
        )
        db.execute(
            """copy (select carrier,timing_pattern,endpoint_pattern,clocks_agree,
            a_zone,b_zone,count(*) pairs,min(shared_minutes) min_shared_minutes,
            max(shared_minutes) max_shared_minutes from cases group by all)
            to ? (format parquet)""",
            [str(output / "patterns.parquet")],
        )
        rows = db.execute(
            "select a_month,a_row,b_month,b_row,a_start,a_end,b_start,b_end from cases"
        ).fetchall()
        days = defaultdict(list)
        for am, ar, bm, br, ast, aend, bst, bend in rows:
            for day in sorted(set(utc_dates(ast, aend) + utc_dates(bst, bend))):
                days[day].append([am, ar, bm, br])
        dst = []
        for am, ar, bm, br, ast, az, bst, bz in db.execute(
            "select a_month,a_row,b_month,b_row,a_start,a_zone,b_start,b_zone from cases"
        ).fetchall():
            dst.append(
                {
                    "case": [am, ar, bm, br],
                    "a_zone": az,
                    "b_zone": bz,
                    "a": dst_context(ast, az),
                    "b": dst_context(bst, bz),
                }
            )
        (output / "dst_context.json").write_text(json.dumps(dst, indent=2) + "\n")
        day_rows = [
            {"utc_date": date, "pairs": pairs, "archive_parts": archives.get(date, [])}
            for date, pairs in sorted(days.items())
        ]
        (output / "archive_dates.json").write_text(json.dumps(day_rows, indent=2) + "\n")
        summary = {
            "pairs": count,
            "flagged_legs": db.execute("select count(*) from flagged").fetchone()[0],
            "controls": db.execute("select count(*) from controls").fetchone()[0],
            "label_candidates": db.execute("select count(*) from labels").fetchone()[0],
            "similar_label_candidates": db.execute("select count(*) from similar_labels").fetchone()[0],
            "patterns": db.execute(
                "select count(*) from read_parquet(?)", [str(output / "patterns.parquet")]
            ).fetchone()[0],
            "utc_dates": len(days),
            "utc_dates_with_archive_parts": sum(bool(archives.get(d)) for d in days),
            "limitations": [
                "Overlap and clock agreement are inherited from validated evidence, not independent verification.",
                "Airport endpoint and temporal patterns are descriptive; unobserved flights and substitutions remain possible.",
                "Controls are nearest comparison by actual gate start on same carrier, local date and route, excluding all flagged legs; missing controls remain absent.",
                "Same-flight records and similar-tail records are candidates only; neither proves a label error or identifies an aircraft.",
                "Archive file names indicate local parts only, not completeness, integrity, date coverage or aircraft presence.",
                "DST proximity is an offset comparison 24 hours either side of airborne start, not an independent time reconstruction.",
            ],
        }
        (output / "summary.json").write_text(json.dumps(summary, indent=2) + "\n")


if __name__ == "__main__":
    os.umask(0o077)
    run(*(Path(x) for x in sys.argv[1:4]))
