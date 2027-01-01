"""Reader for BTS Reporting Carrier On-Time Performance monthly ZIPs. Every value stays source text.

Malformed rows: the member is read in blocks of whole lines. Each block must fully match a strict
one-record-per-line CSV grammar (pyarrow alone tolerates some bad quoting), then pyarrow.csv parses
it with explicit column names, so a wrong field count raises (no invalid_row_handler, empty lines
not ignored; blank lines fail the grammar), and parsed rows must equal the block's line count. A quoted embedded newline is
rejected, which keeps one row = one line.
"""
import hashlib
import html
import io
import re
import sys
import zipfile
from collections import Counter

import pyarrow as pa
import pyarrow.csv as pacsv

# output field -> header name, as listed in each archive's readme.html record layout
FIELDS = {
    "flight_date": "FlightDate",
    "airline": "Reporting_Airline",
    "dot_id": "DOT_ID_Reporting_Airline",
    "tail_number": "Tail_Number",
    "flight_number": "Flight_Number_Reporting_Airline",
    "origin": "Origin",
    "destination": "Dest",
    "sched_dep": "CRSDepTime",
    "actual_dep": "DepTime",
    "sched_arr": "CRSArrTime",
    "actual_arr": "ArrTime",
    "dep_delay": "DepDelay",
    "arr_delay": "ArrDelay",
    "arr_del15": "ArrDel15",
    "cancelled": "Cancelled",
    "cancellation_code": "CancellationCode",
    "diverted": "Diverted",
    "carrier_delay": "CarrierDelay",
    "weather_delay": "WeatherDelay",
    "nas_delay": "NASDelay",
    "security_delay": "SecurityDelay",
    "late_aircraft_delay": "LateAircraftDelay",
}
CAUSES = ("carrier_delay", "weather_delay", "nas_delay", "security_delay", "late_aircraft_delay")
FLAGS = ("arr_del15", "cancelled", "diverted")
ONE, ZERO = "1.00", "0.00"  # the text these files use; any other non-empty flag text raises
COUNTS = ("rows", "del15_one", "del15_zero", "del15_empty", "cancelled", "diverted", "any_cause")

_FIELD = rb'(?:"(?:[^"\r\n]|"")*+"|[^",\r\n]*+)'
_BLOCK = re.compile(rb"(?:" + _FIELD + rb"(?:," + _FIELD + rb")++\r?\n)*+")  # ++: blank lines rejected


def _open(path, sha256):
    f = open(path, "rb")
    got = hashlib.file_digest(f, "sha256").hexdigest()
    if got != sha256:
        f.close()
        raise ValueError(f"SHA-256 mismatch for {path}: {got}")
    f.seek(0)
    return f


def _parse(block, names, include=None):
    return pacsv.read_csv(
        io.BytesIO(block),
        read_options=pacsv.ReadOptions(column_names=names, block_size=len(block) + 1),
        parse_options=pacsv.ParseOptions(ignore_empty_lines=False),
        convert_options=pacsv.ConvertOptions(
            column_types={n: pa.string() for n in names},
            include_columns=include,
            strings_can_be_null=False,
        ),
    )


def _csv_member(z):
    members = [n for n in z.namelist() if n.lower().endswith(".csv")]
    if len(members) != 1:
        raise ValueError(f"expected exactly one CSV member, found {members}")
    return members[0]


def layout(path, sha256):
    """(header names, {dictionary name: description}) for one archive."""
    with _open(path, sha256) as f, zipfile.ZipFile(f) as z:
        docs = [n for n in z.namelist() if n.lower().endswith((".html", ".htm"))]
        if len(docs) != 1:
            raise ValueError(f"expected exactly one dictionary member, found {docs}")
        text = z.read(docs[0]).decode("latin-1")
        with z.open(_csv_member(z)) as m:
            first = m.readline()
    pairs = re.findall(r"<TR><TD>(.*?)</TD><TD>(.*?)</TD></TR>", text, re.I | re.S)
    entries = {}
    for name, desc in pairs:
        name = html.unescape(name).strip()
        if name in entries and name in FIELDS.values():
            raise ValueError(f"dictionary lists {name} twice")
        entries[name] = desc.strip()
    if not _BLOCK.fullmatch(first):
        raise ValueError("malformed header line")
    n = first.count(b",") + 1  # header names hold no commas; if one did, pyarrow would raise
    header = [c[0].as_py() for c in _parse(first, [str(i) for i in range(n)]).columns]
    for want in FIELDS.values():
        if header.count(want) != 1 or want not in entries:
            raise ValueError(f"column {want}: {header.count(want)} in header, in dictionary: {want in entries}")
    return header, entries


def flights(path, sha256, block_size=16 << 20):
    """Yield pyarrow RecordBatches of the FIELDS (strings) plus 'line', the 1-based member line."""
    header, _ = layout(path, sha256)
    names = [str(i) for i in range(len(header))]
    include = [str(header.index(h)) for h in FIELDS.values()]
    with _open(path, sha256) as f, zipfile.ZipFile(f) as z, z.open(_csv_member(z)) as m:
        m.readline()
        line, rest = 2, b""
        while True:
            chunk = m.read(block_size)
            data = rest + chunk
            if chunk:
                cut = data.rfind(b"\n") + 1
                block, rest = data[:cut], data[cut:]
            else:
                block, rest = data, b""
                if block and not block.endswith(b"\n"):
                    block += b"\n"  # last record without a newline
            if block:
                end = _BLOCK.match(block).end()
                if end != len(block):
                    bad = line + block.count(b"\n", 0, end)
                    raise ValueError(f"bad quoting or line ending at line {bad}")
                count = block.count(b"\n")
                table = _parse(block, names, include)
                if table.num_rows != count:
                    raise ValueError(f"{table.num_rows} rows from {count} lines starting at line {line}")
                columns = [c.combine_chunks() for c in table.columns]
                columns.append(pa.array(range(line, line + count), pa.int64()))
                yield pa.RecordBatch.from_arrays(columns, names=[*FIELDS, "line"])
                line += count
            if not chunk:
                return


def summary(path, sha256):
    """{'rows': [carrier-day dicts], 'forms': {field: sorted text forms, integer part of delays shown as 9}}."""
    days = {}
    seen = {k: set() for k in (*FLAGS, "dep_delay", "arr_delay", *CAUSES, "cancellation_code")}
    for batch in flights(path, sha256):
        cols = {k: batch.column(k) for k in batch.schema.names}
        for k in seen:
            seen[k].update(cols[k].unique().to_pylist())
        for k in FLAGS:
            bad = set(cols[k].unique().to_pylist()) - {ONE, ZERO, ""}
            if bad:
                raise ValueError(f"unexpected {k} text: {sorted(bad)}")
        values = [cols[k].to_pylist() for k in ("flight_date", "airline", *FLAGS, *CAUSES)]
        for date, airline, del15, cancelled, diverted, *causes in zip(*values):
            c = days.get((date, airline))
            if c is None:
                c = days[date, airline] = Counter()
            c["rows"] += 1
            c["del15_one" if del15 == ONE else "del15_zero" if del15 == ZERO else "del15_empty"] += 1
            c["cancelled"] += cancelled == ONE
            c["diverted"] += diverted == ONE
            c["any_cause"] += any(causes)
    forms = {}
    for k, v in seen.items():
        literal = k in FLAGS or k == "cancellation_code"
        forms[k] = sorted(v if literal else {re.sub(r"^(-?)\d+", r"\g<1>9", x) for x in v})
    rows = [{"flight_date": d, "airline": a, **{n: c[n] for n in COUNTS}} for (d, a), c in sorted(days.items())]
    return {"rows": rows, "forms": forms}


def _sources(path):
    # sources.csv is our own plain list (no quoting); not BTS data
    with open(path, encoding="utf-8") as f:
        lines = f.read().splitlines()
    if lines[0] != "month,sha256,path,bytes":
        raise ValueError("unexpected sources header")
    return [line.split(",") for line in lines[1:]]


def main(sources, out):
    base = None
    out_lines = [",".join(("month", "flight_date", "airline", *COUNTS))]
    total, carriers, forms, largest = 0, set(), {}, None
    for month, sha, path, _size in _sources(sources):
        header, entries = layout(path, sha)
        needed = {h: entries[h] for h in FIELDS.values()}
        if base is None:
            base = (header, entries, needed)
        if needed != base[2]:
            raise ValueError(f"{month}: dictionary entries for needed fields differ")
        for label, a, b in (("header", header, base[0]), ("dictionary", entries, base[1])):
            if a != b:
                print(f"{month}: {label} differs from first month (needed fields unaffected)")
        result = summary(path, sha)
        rows = result["rows"]
        for k, v in result["forms"].items():
            forms.setdefault(k, set()).update(v)
        for r in rows:
            if not r["flight_date"].startswith(month + "-"):
                raise ValueError(f"{month}: unexpected flight date {r['flight_date']!r}")
            out_lines.append(",".join([month, r["flight_date"], r["airline"], *(str(r[n]) for n in COUNTS)]))
            if largest is None or r["rows"] > largest["rows"]:
                largest = r
        n = sum(r["rows"] for r in rows)
        total += n
        carriers |= {r["airline"] for r in rows}
        print(f"{month}: rows={n} carriers={len({r['airline'] for r in rows})} carrier_days={len(rows)}", flush=True)
    with open(out, "w", encoding="utf-8", newline="") as f:
        f.write("\n".join(out_lines) + "\n")
    print(f"total rows={total} carriers={len(carriers)} {sorted(carriers)} carrier_days={len(out_lines) - 1}")
    print(f"largest carrier-day: {largest}")
    print("forms:", {k: sorted(v) for k, v in forms.items()})


if __name__ == "__main__":
    main(*sys.argv[1:])
