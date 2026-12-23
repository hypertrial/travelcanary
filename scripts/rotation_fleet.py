"""Cross-check aircraft addresses and manufacturer serials with annual DOT B-43 files."""

import argparse
import csv
import http.cookiejar
import io
import os
import re
import urllib.parse
import urllib.request
import zipfile
from pathlib import Path

from aviation.archive import ROOT

URL = "https://www.transtats.bts.gov/DL_SelectFields.aspx?gnoyr_VQ=GEH&QO_fu146_anzr=Nv4+Pn44vr4+Sv0n0pvny"
YEARS = (2023, 2024, 2025)


def acquire(year, path):
    if year not in YEARS or path.exists() or path.resolve().is_relative_to(ROOT):
        raise ValueError("use a new private file for a supported year")
    client = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))
    with client.open(URL, timeout=60) as response:
        form = response.read(2_000_000).decode()
    params = dict(re.findall('<input type="hidden" name="(__[A-Z]+)" id="[^"]+" value="([^"]+)"', form))
    params.update(dict(cboGeography="All", cboYear=str(year), cboPeriod="All", btnDownload="Download"))
    params.update({k: "on" for k in re.findall(r'type="checkbox" name="([A-Z_0-9]+)" checked', form)})
    req = urllib.request.Request(URL, urllib.parse.urlencode(params).encode(), headers={"Referer": URL})
    with client.open(req, timeout=90) as response:
        data = response.read(30_000_001)
    if len(data) > 30_000_000 or not data.startswith(b"PK"):
        raise ValueError("invalid inventory response")
    records(data, year)
    with path.open("xb") as f:
        f.write(data)


def records(data, year):
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        (member,) = archive.infolist()
        if member.filename != "T_F41SCHEDULE_B43.csv" or member.file_size > 50_000_000:
            raise ValueError("invalid inventory archive")
        with archive.open(member) as f:
            rows = list(csv.DictReader(io.TextIOWrapper(f, encoding="utf-8-sig", newline="")))
    if not rows or any(row["YEAR"] != str(year) for row in rows):
        raise ValueError("unexpected reporting year")
    return rows


if __name__ == "__main__":
    os.umask(0o077)
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    parser.add_argument("--fetch", type=int, choices=YEARS, nargs="+")
    args = parser.parse_args()
    for year in args.fetch or []:
        acquire(year, args.folder / f"{year}.zip")
