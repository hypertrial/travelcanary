"""Independent CSV projection and ordered comparison with stored flight legs."""

import csv
import io
import sys
import zipfile
from operator import itemgetter
from pathlib import Path
from tempfile import TemporaryDirectory

import duckdb

from aviation.archive import filehash
from aviation.audit_sources import inventory, original
from scripts.rotation_inputs import NUM, TEXT


def check(root, work):
    names = ["FlightDate", *TEXT, *NUM]
    with duckdb.connect(config={"threads": 2}) as db:
        for month, pair in inventory(root).items():
            part = work / f"{month}.parquet"
            marker = work / f"{month}.checked"
            if not part.with_suffix(".json").exists():
                continue
            if marker.exists() and marker.read_text().strip() == filehash(part):
                continue
            with TemporaryDirectory(dir=work) as tmp, zipfile.ZipFile(original(root, pair["flights"])) as z:
                (member,) = [x for x in z.namelist() if x.lower().endswith(".csv")]
                path = Path(tmp) / "source.csv"
                with z.open(member) as f, path.open("w", newline="") as out:
                    reader = csv.reader(io.TextIOWrapper(f, newline="", encoding="utf-8-sig"), strict=True)
                    header = next(reader)
                    get = itemgetter(*(header.index(k) for k in names))
                    writer = csv.writer(out)
                    writer.writerow(names)
                    writer.writerows(map(get, reader))
                mismatch = " or ".join(f"a.{k} is distinct from b.{k}" for k in names)
                if db.execute(
                    f"""select count(*) from read_csv(?,header=true,all_varchar=true,parallel=false)
                with ordinality a full join read_parquet(?) b on a.ordinality+1=b.csv_row
                where a.ordinality is null or b.csv_row is null or {mismatch}""",
                    [str(path), str(part)],
                ).fetchone()[0]:
                    raise ValueError(month)
                marker.write_text(filehash(part))
                print(month, flush=True)


if __name__ == "__main__":
    check(*map(Path, sys.argv[1:]))
