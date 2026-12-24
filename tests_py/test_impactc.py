import hashlib

import duckdb

from scripts.impactc import analyze_month


def test_cross_month_overlap_gap_registry_and_frozen_sample():
    db = duckdb.connect()
    db.execute("""create table times(period varchar,csv_row bigint,carrier varchar,tail varchar,
        FlightDate date,Origin varchar,Dest varchar,st bigint,latest bigint,fin bigint,lastfin bigint,
        Cancelled integer,Diverted integer,DivAirportLandings integer)""")
    db.executemany(
        "insert into times values (?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
        [
            ("2024-01", 1, "AA", "N123AA", "2024-01-31", "A", "B", 100, 100, 130, 130, 0, 0, 0),
            ("2024-02", 2, "AA", "N123AA", "2024-02-01", "B", "C", 120, 120, 150, 150, 0, 0, 0),
            ("2024-02", 3, "AA", "N123AA", "2024-02-01", "D", "E", 160, 160, 180, 180, 0, 0, 0),
            ("2024-02", 4, "BB", "N999ZZ", "2024-02-01", "A", "B", None, None, None, None, 0, 0, 0),
            ("2024-02", 5, "AA", "C-ABCD", "2024-02-01", "B", "C", 300, 300, 310, 310, 0, 0, 0),
        ],
    )
    db.execute("create table reg as select 'N123AA' tail,'ACME' manufacturer,'A' model,1 alternate_count")
    ids = range(100, 200)
    match = max(ids, key=lambda i: hashlib.sha256(f"impact-v1|2024-02|{i}".encode()).hexdigest())
    for i in ids:
        tail = f"N{10000 + i}"
        db.execute("insert into reg values (?, 'ACME', 'B', 0)", [tail])
        db.execute(
            "insert into times values (?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
            [
                "2024-02",
                i,
                "AA",
                tail,
                "2024-02-01",
                "B" if i == match else "X",
                "C" if i == match else "Y",
                i * 100,
                i * 100,
                i * 100 + 10,
                i * 100 + 10,
                0,
                0,
                0,
            ],
        )
    db.execute(
        "create table strata(period varchar,carrier varchar,screen varchar,population bigint,overlap_count bigint,location_gaps bigint,registry_alternates bigint,registry_missing bigint)"
    )
    db.execute("""create table samples as select period,csv_row,carrier,tail,FlightDate,Origin,Dest,st,fin,
        cast(null as varchar) prior_dest,cast(null as bigint) prior_end,cast(null as boolean) eligible,
        cast(null as boolean) overlap,cast(null as boolean) location_gap,cast(null as varchar) manufacturer,
        cast(null as varchar) model,cast(null as bigint) alternate_count,cast(null as boolean) registry_missing,cast(null as varchar) screen,
        cast(null as varchar) sample_hash,cast(null as double) inclusion_probability from times limit 0""")
    db.execute(
        "create table controls(period varchar,csv_row bigint,carrier varchar,tail varchar,FlightDate date,Origin varchar,Dest varchar,control_row bigint)"
    )
    analyze_month(db, "2024-02")
    results = db.execute(
        "select csv_row,overlap,location_gap,screen,inclusion_probability from samples where csv_row < 100 order by csv_row"
    ).fetchall()
    assert results == [
        (2, True, False, "overlap", 1.0),
        (3, False, True, "location_gap", 1.0),
        (4, False, False, "registry_missing", 1.0),
        (5, False, False, "unassessed", 1.0),
    ]
    assert db.execute("select sum(population) from strata").fetchone()[0] == 104
    assert db.execute("select control_row from controls where csv_row=2").fetchone()[0] == match
    assert db.execute("select count(*) from samples where csv_row=?", [match]).fetchone()[0] == 0
