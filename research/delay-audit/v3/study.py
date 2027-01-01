"""The study's first-edition computation, imported read-only: recount.py's own SQL, aviation.reports and NAMES."""
import ast
import csv
import hashlib
import os
import sys
import tempfile
import zipfile
from pathlib import Path

sys.dont_write_bytecode = True
# the first-edition evidence folder (private) and the study's data directory (source files in private/originals)
EV = Path(os.environ["DELAY_AUDIT_EVIDENCE"])
sys.path.insert(0, str(EV))
sys.path.insert(0, str(EV / "extractor"))

import duckdb  # noqa: E402
import recount  # noqa: E402
from aviation import flights, reports  # noqa: E402

MONTH = "2025-11"
BASE = Path(os.environ["TRAVELCANARY_DATA"]) / "private/originals"
ZIP = None  # set per month by the caller
CODE = {name: code for code, name in flights.NAMES.items()}


def _sql():
    """The assignments of recount.main that make its query, executed as written."""
    tree = ast.parse((EV / "recount.py").read_text())
    main = next(n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == "main")
    wanted = ("casts", "complete", "missing", "total", "zero", "allocations", "query")
    found = {}
    for node in ast.walk(main):
        if isinstance(node, ast.Assign) and isinstance(node.targets[0], ast.Name) and node.targets[0].id in wanted:
            found[node.targets[0].id] = node
    names = {"CAUSES": recount.CAUSES, "FIELDS": recount.FIELDS, "month": MONTH}
    for name in wanted:
        exec(compile(ast.Module([found[name]], []), "recount.py", "exec"), names)
    return names


def connect(archive, folder):
    """A database with recount.py's views over one archive, plus the data row number n."""
    sql = _sql()
    with zipfile.ZipFile(archive) as z:
        [member] = [i for i in z.infolist() if i.filename.lower().endswith(".csv")]
        path = Path(z.extract(member, folder))
    db = duckdb.connect()
    db.execute("SET threads=4")
    db.execute("CREATE TEMP TABLE raw AS SELECT row_number() OVER () AS n, * FROM read_csv('"
               + str(path).replace("'", "''") + "', header=true, all_varchar=true, null_padding=false)")
    db.execute(f"CREATE TEMP VIEW parsed AS SELECT n, FlightDate, Reporting_Airline AS carrier, {sql['casts']} FROM raw")
    return db, sql


def day_rows(folder):
    """recount.py's carrier-month query, grouped by flight date as well. No other change."""
    db, sql = connect(ZIP, folder)
    query = sql["query"]
    for old, new in (("AS month, carrier,", "AS month, FlightDate, carrier,"),
                     ("GROUP BY carrier ORDER BY carrier", "GROUP BY FlightDate, carrier ORDER BY FlightDate, carrier")):
        assert query.count(old) == 1, old
        query = query.replace(old, new)
    cur = db.execute(query)
    names = [d[0] for d in cur.description]
    return [dict(zip(names, row)) for row in cur.fetchall()]


RAW = {"cancelled": "Cancelled", "diverted": "Diverted", "arr_delay": "ArrDelay", "arr_del15": "ArrDel15",
       **{c.lower(): c for c in recount.CAUSES}, "div_airport_landings": "DivAirportLandings"}


def flight_rows(archive):
    """(date, carrier, {contract field: text}) per flight: source text, flags from recount.py's classified CTE."""
    with tempfile.TemporaryDirectory() as folder:
        db, sql = connect(archive, folder)
        cte = sql["query"][:sql["query"].index("SELECT '")]
        cells = ", ".join(f'coalesce(raw."{source}", \'\')' for source in RAW.values())
        cur = db.execute(
            f"{cte} SELECT raw.FlightDate, raw.Reporting_Airline, c.n, c.ambiguous,"
            f" CASE WHEN c.late AND c.complete THEN c.ArrDelay - c.cause_sum ELSE 0 END, {cells}"
            " FROM classified c JOIN raw USING (n) ORDER BY c.n")
        while batch := cur.fetchmany(20000):
            for date, carrier, n, ambiguous, unattributed, *values in batch:
                yield date, carrier, {"row": str(n), **dict(zip(RAW, values)),
                                      "unattributed_minutes": f"{unattributed:.2f}", "ambiguous": str(int(ambiguous))}


def dot_rows(pdf):
    """(carrier code, {contract field: text}) per carrier, from the first-edition PDF extractor."""
    return [(CODE[r["carrier"]], {k: str(r[k]) for k in reports.FIELDS}) for r in reports.parse(pdf, MONTH)]


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def read_csv(path):
    with open(path, newline="") as handle:
        return list(csv.DictReader(handle))
