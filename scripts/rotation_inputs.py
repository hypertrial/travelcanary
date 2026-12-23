"""Rebuild private BTS leg partitions from pinned recovery files."""

import json
import shutil
import sys
import zipfile
from pathlib import Path
from tempfile import TemporaryDirectory

import duckdb

from aviation.archive import filehash
from aviation.audit_sources import inventory, original, save

TEXT = "Reporting_Airline Tail_Number Flight_Number_Reporting_Airline Origin Dest CancellationCode Div1Airport Div1TailNum Div2Airport Div2TailNum".split()
NUM = """OriginAirportID DestAirportID CRSDepTime DepTime DepDelay DepDel15 TaxiOut WheelsOff WheelsOn TaxiIn CRSArrTime ArrTime ArrDelay ArrDel15 Cancelled Diverted CRSElapsedTime ActualElapsedTime AirTime Distance CarrierDelay WeatherDelay NASDelay SecurityDelay LateAircraftDelay FirstDepTime TotalAddGTime LongestAddGTime DivAirportLandings DivReachedDest DivActualElapsedTime DivArrDelay Div1WheelsOn Div1WheelsOff Div2WheelsOn Div2WheelsOff DayOfWeek""".split()


def extract(root, out):
    manifest = inventory(root)
    with duckdb.connect(config={"threads": 2}) as db:
        for month, pair in manifest.items():
            src = pair["flights"]
            target = out / f"{month}.parquet"
            stamp = target.with_suffix(".json")
            inputs = [src, filehash(Path(__file__)), duckdb.__version__]
            if stamp.exists():
                if json.loads(stamp.read_bytes()) != [inputs, filehash(target)]:
                    raise ValueError("Changed inputs or partition")
                continue
            with TemporaryDirectory(dir=out) as tmp, zipfile.ZipFile(original(root, src)) as z:
                (member,) = [x for x in z.infolist() if x.filename.lower().endswith(".csv")]
                if member.file_size > 3000000000:
                    raise ValueError("oversized CSV")
                path = Path(tmp) / "source.csv"
                with z.open(member) as f, path.open("wb") as w:
                    shutil.copyfileobj(f, w)
                fields = ",".join(
                    [
                        *TEXT,
                        *[
                            f"case when regexp_full_match({k}, '-?[0-9]+([.]0+)?') or {k} is null then {k}::int else error('invalid {k}') end as {k}"
                            for k in NUM
                        ],
                    ]
                )
                db.execute(
                    f"""copy (select $1 as period, ordinality+1 as csv_row, FlightDate::date FlightDate,{fields}
                from read_csv($2,all_varchar=true,strict_mode=true,parallel=false) with ordinality) to $3 (format parquet)""",
                    [month, str(path), str(target)],
                )
                n, bad = db.execute(
                    "select count(*), countif(strftime(FlightDate,'%Y-%m') is distinct from period) from read_parquet(?)",
                    [str(target)],
                ).fetchone()
                if not n or bad:
                    raise ValueError(month)
                save(stamp, [inputs, filehash(target)])
                print(month, n, flush=True)


if __name__ == "__main__":
    extract(*map(Path, sys.argv[1:]))
