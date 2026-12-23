"""Conservative UTC bounds and conditional aircraft history screens."""

import csv
from datetime import UTC, datetime, timedelta
from zoneinfo import ZoneInfo

from aviation.archive import filehash

AIRPORTS = "023864ede0b7242459020303cda77631c5f6132b39925cede1915d0cf05b97c4"


def offsets(local, zone):
    instants = {local.replace(tzinfo=zone, fold=f).astimezone(UTC) for f in (0, 1)}
    return sorted(
        int((t.replace(tzinfo=None) - local).total_seconds() / 60)
        for t in instants
        if t.astimezone(zone).replace(tzinfo=None) == local
    )


def clocks(db, out):
    path = out / "airports.csv"
    if filehash(path) != AIRPORTS:
        raise ValueError("airport edition")
    with path.open() as f:
        airports = {r["iata"]: r for r in csv.DictReader(f) if r["iata"]}
    airports["PBI"] = airports["DJT"]
    codes = db.execute("select distinct Origin from legs union select distinct Dest from legs").fetchall()
    db.execute("create temp table airports(code varchar primary key,zone varchar,lat double,lon double)")
    db.executemany(
        "insert into airports values (?,?,?,?)",
        [(c, airports[c]["tz"], airports[c]["lat"], airports[c]["lon"]) for (c,) in codes if c in airports],
    )
    start, end = db.execute("select min(FlightDate),max(FlightDate) from legs").fetchone()
    with (out / "zones.csv").open("w") as f:
        w = csv.writer(f)
        w.writerow(["zone", "day", "hr", "lo", "hi"])
        for name in sorted({airports[c]["tz"] for (c,) in codes if c in airports}):
            zone = ZoneInfo(name)
            for i in range((end - start).days + 2):
                day = start + timedelta(days=i)
                for h in range(24):
                    values = offsets(datetime(day.year, day.month, day.day, h), zone)
                    if values:
                        w.writerow([name, day, h, min(values), max(values)])
    db.execute("create temp table zones as from read_csv(?)", [str(out / "zones.csv")])
    db.execute("""create temp table times as
    with base as (select period,csv_row,upper(trim(Tail_Number)) tail,Origin,Dest,
    Reporting_Airline carrier,FlightDate,CRSDepTime,ArrDelay,DepDelay,ActualElapsedTime,CRSElapsedTime,
    TaxiOut,TaxiIn,AirTime,DivAirportLandings,Cancelled,Diverted,LateAircraftDelay,
    epoch(FlightDate)::bigint//60+CRSDepTime//100*60+CRSDepTime%100 local_min,
    a.zone, a.lat olat,a.lon olon,b.lat dlat,b.lon dlon
    from legs left join airports a on Origin=a.code left join airports b on Dest=b.code)
    select base.*,local_min+lo sched,local_min+lo+DepDelay st,local_min+hi+DepDelay latest,
    local_min+lo+DepDelay+ActualElapsedTime fin,local_min+hi+DepDelay+ActualElapsedTime lastfin
    from base left join zones z on base.zone=z.zone and
    FlightDate+(CRSDepTime=2400)::int=z.day and case when CRSDepTime between 0 and 2400 and CRSDepTime%100<60 then (CRSDepTime//100)%24 end=z.hr
    """)
    db.execute("copy times to ? (format parquet)", [str(out / "times.parquet")])


def histories(db, out):
    db.execute("""create temp table links as
    select period,csv_row,tail,carrier,Origin,st,latest,fin,sched,LateAircraftDelay,TaxiOut,olat,olon,DivAirportLandings,lag(csv_row) over w prev_row,lag(period) over w prev_period,
    lag(Dest) over w prev_dest,lag(ArrDelay) over w p, lag(fin) over w x,lag(lastfin) over w xmax,
    lag(sched+CRSElapsedTime) over w prev_sched_arr, lag(dlat) over w plat,lag(dlon) over w plon,
    lag(DivAirportLandings) over w prev_landings, lag(TaxiIn) over w prev_taxi,
    max(struct_pack(stop_min:=fin,source_month:=period,source_row:=csv_row)) over (partition by tail order by st,period,csv_row rows between unbounded preceding and 1 preceding) witness
    from times where regexp_full_match(tail,'N[1-9][A-Z0-9]{0,4}') and Cancelled=0 and Diverted=0
    and st is not null and ActualElapsedTime>0
    window w as (partition by tail order by st,period,csv_row)""")
    db.execute("""create temp table pairs as
    select period,csv_row,prev_period,prev_row,tail,carrier,Origin,prev_dest,
    st,latest,fin,x,xmax,witness.stop_min prior_max,witness.source_month trigger_period,witness.source_row trigger_row,witness.stop_min-latest trigger_overlap, p, sched-prev_sched_arr g,LateAircraftDelay r,
    case when LateAircraftDelay>0 and p is not null and prev_sched_arr is not null then greatest(0,sched-prev_sched_arr-p+LateAircraftDelay) end min_turn,
    x-latest overlap_minutes, x-prev_taxi-latest-TaxiOut air_overlap,
    case when plat is not null and olat is not null then 12742*asin(sqrt(least(1.0,pow(sin(radians(olat-plat)/2),2)+cos(radians(plat))*cos(radians(olat))*pow(sin(radians(olon-plon)/2),2)))) end km,
    case when prev_row is null then 'boundary'
    when st<>latest or x<>xmax then 'clock'
    when DivAirportLandings is distinct from 0 or prev_landings is distinct from 0 then 'special'
    when witness.stop_min>st+1 then 'overlap'
    when Origin<>prev_dest then 'gap'
    when p is null or prev_sched_arr is null then 'missing'
    when LateAircraftDelay>greatest(0,p) then 'above_previous'
    when LateAircraftDelay>0 then 'within_cap'
    else 'no_positive_claim' end screen
    from links""")
    db.execute("copy pairs to ? (format parquet)", [str(out / "pairs.parquet")])
    db.execute(
        """copy (select * from pairs where prior_max>latest+1 or
    (screen='gap' and km>20+25*greatest(0,latest-x+1))) to ? (format parquet)""",
        [str(out / "movement.parquet")],
    )
