"""Optional private, column-limited flight search. Never expose a SQL endpoint to the viewer."""

import json
import os
import shutil
import tempfile
import zipfile
from pathlib import Path

import duckdb

from .archive import months, safe_dir

COLUMNS = {
    "date": "FlightDate",
    "carrier": "Reporting_Airline",
    "flight": "Flight_Number_Reporting_Airline",
    "origin": "Origin",
    "destination": "Dest",
}


def search(store, args):
    months(args.month, 1)
    versions = store.editions(args.month, "flights")
    if not versions:
        raise ValueError("No checked flight archive for this month")
    version = versions[0]
    source = store.original(version["sha"])
    cache = safe_dir(store.cache / "search")
    index = cache / (version["sha"] + ".v1.parquet")
    if index.is_symlink():
        raise ValueError("Unsafe search index")
    with duckdb.connect(
        config={
            "threads": 2,
            "memory_limit": "512MB",
            "autoinstall_known_extensions": False,
            "autoload_known_extensions": False,
        }
    ) as db:
        if not index.exists():
            with zipfile.ZipFile(source) as archive, tempfile.TemporaryDirectory(dir=cache) as tmp:
                (member,) = [i for i in archive.infolist() if i.filename.lower().endswith(".csv")]
                if member.file_size > 3_000_000_000:
                    raise ValueError("Archive too large")
                store.reserve(2 * member.file_size)
                csv = Path(tmp) / "input.csv"
                with archive.open(member) as src, csv.open("wb") as dst:
                    shutil.copyfileobj(src, dst)
                fields = ", ".join([*COLUMNS.values(), "CRSDepTime", "ArrDelay", "Cancelled", "Diverted"])
                table = db.read_csv(
                    str(csv), header=True, all_varchar=True, auto_detect=True, strict_mode=True
                ).project(fields)
                temporary = Path(tmp) / "index.parquet"
                table.write_parquet(str(temporary), compression="zstd")
                expected = sum(r["scheduled"] for r in json.loads(version["normalized"]).values())
                if (
                    db.execute("select count(*) from read_parquet(?)", [str(temporary)]).fetchone()[0]
                    != expected
                ):
                    raise ValueError("Search population mismatch")
                os.replace(temporary, index)
        terms = [(field, getattr(args, key)) for key, field in COLUMNS.items() if getattr(args, key)]
        query = "select * from read_parquet(?) where true " + "".join(f" and {field}=?" for field, _ in terms)
        results = db.execute(
            query
            + " order by FlightDate, CRSDepTime, Reporting_Airline, Flight_Number_Reporting_Airline limit 101",
            [str(index), *[value.upper() for _, value in terms]],
        )
        labels = [column[0] for column in results.description]
        records = results.fetchall()
        print(
            json.dumps(
                {
                    "truncated": len(records) > 100,
                    "source": version["sha"],
                    "records": [dict(zip(labels, row, strict=True)) for row in records[:100]],
                }
            )
        )
