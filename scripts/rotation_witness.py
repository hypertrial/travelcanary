"""Find all earlier airborne intervals conflicting with each flagged leg."""

import csv
from datetime import UTC, datetime
from zoneinfo import ZoneInfo


def witnesses(db, work):
    # A prior interval ending after this departure must be in the prefix
    # screened by the running maximum. Retain every qualifying pair.
    db.execute("""create temp table air_pairs as
    with relevant as (select period,csv_row,tail,st,latest,fin,TaxiOut,TaxiIn,AirTime
    from times where Cancelled=0 and Diverted=0 and DivAirportLandings=0
    and st=latest and TaxiOut>=0 and TaxiIn>=0 and AirTime>0
    and ActualElapsedTime=TaxiIn+TaxiOut+AirTime and tail in (select tail from movement))
    select a.period a_month,a.csv_row a_row,b.period b_month,b.csv_row b_row,
    a.st+a.TaxiOut a_start,a.fin-a.TaxiIn a_end,b.st+b.TaxiOut b_start,b.fin-b.TaxiIn b_end
    from movement m join relevant b using(period,csv_row)
    join relevant a on a.tail=b.tail and (a.st,a.period,a.csv_row)<(b.st,b.period,b.csv_row)
    where a.fin-a.TaxiIn>b.st+b.TaxiOut+2 and b.fin-b.TaxiIn>a.st+a.TaxiOut+2""")
    with (work / "airports.csv").open() as f:
        zones = {r["iata"]: ZoneInfo(r["tz"]) for r in csv.DictReader(f) if r["iata"]}
    zones["PBI"] = zones["DJT"]
    db.execute("""create temp table witness_legs as select l.period,l.csv_row,l.Origin,l.Dest,l.WheelsOff,l.WheelsOn,
    t.st+t.TaxiOut off_min,t.fin-t.TaxiIn on_min from legs l join times t using(period,csv_row)
    semi join (select a_month,a_row from air_pairs union select b_month,b_row from air_pairs) v
    on v.a_month=l.period and v.a_row=l.csv_row""")

    def matches(code, clock, minute):
        if code not in zones or clock is None:
            return False
        local = datetime.fromtimestamp(minute * 60, UTC).astimezone(zones[code])
        return (local.hour * 100 + local.minute) == (0 if clock == 2400 else clock)

    checked = [
        (month, row, matches(o, off, u) and matches(d, on, v))
        for month, row, o, d, off, on, u, v in db.execute("from witness_legs").fetchall()
    ]
    db.execute("create temp table verified_clock(m varchar,i bigint,ok boolean)")
    if checked:
        db.executemany("insert into verified_clock values (?,?,?)", checked)
    db.execute("""create temp table air_evidence as select p.*,a.ok and b.ok clocks_agree,
    least(a_end,b_end)-greatest(a_start,b_start) shared_minutes
    from air_pairs p join verified_clock a on a.m=a_month and a.i=a_row
    join verified_clock b on b.m=b_month and b.i=b_row""")
    db.execute("copy air_evidence to ? (format parquet)", [str(work / "air_evidence.parquet")])
    return dict(
        zip(
            ["pairs", "both_wheels_clocks_match", "maximum_shared_minutes"],
            db.execute(
                "select count(*),countif(clocks_agree),max(shared_minutes) filter(clocks_agree) from air_evidence"
            ).fetchone(),
            strict=True,
        )
    )
