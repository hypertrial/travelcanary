"""Private January–October 2026 BTS edition and control inventory."""

import argparse
import csv
import io
import json
import sqlite3
import zipfile
from collections import Counter
from pathlib import Path

import z3

from scripts.alaska_v3_mechanism import cohort, suffix
from scripts.mainland_original import ROOT, digest, num


def check_positional_parser(archive, member, conn, edition):
    """Independently extract source columns by position and reconcile every retained row."""
    expected = iter(
        conn.execute(
            "SELECT leg_id,date,carrier,origin,destination,flight,raw_tail,cancelled,diverted "
            "FROM records WHERE edition=? ORDER BY rowid",
            (edition,),
        )
    )
    with archive.open(member) as binary, io.TextIOWrapper(binary, encoding="utf-8-sig", newline="") as stream:
        reader = csv.reader(stream)
        names = next(reader)
        columns = {
            name: names.index(name)
            for name in (
                "FlightDate",
                "Reporting_Airline",
                "Origin",
                "Dest",
                "OriginState",
                "DestState",
                "Flight_Number_Reporting_Airline",
                "Tail_Number",
                "Cancelled",
                "Diverted",
            )
        }
        checked = 0
        for line, row in enumerate(reader, 2):
            values = {name: row[index] for name, index in columns.items()}
            carrier = values["Reporting_Airline"].strip().upper()
            if carrier != "AS" and "HI" not in (values["OriginState"], values["DestState"]):
                continue
            actual = (
                f"{edition}_{line}",
                values["FlightDate"],
                carrier,
                values["Origin"].strip().upper(),
                values["Dest"].strip().upper(),
                values["Flight_Number_Reporting_Airline"].strip(),
                values["Tail_Number"],
                values["Cancelled"],
                values["Diverted"],
            )
            if next(expected, None) != actual:
                raise ValueError(f"independent parser mismatch: {edition} row {line}")
            checked += 1
    if next(expected, None) is not None:
        raise ValueError("independent parser omitted retained records")
    return checked


def stage_certificate():
    """Exhibit two distinct stage assignments with the same public observation."""
    carrier, processor = z3.Bools("carrier_changed processor_changed")
    witnesses = []
    for first, second in ((True, False), (False, True)):
        solver = z3.Solver()
        solver.add(z3.Or(carrier, processor), carrier == first, processor == second)
        if solver.check() != z3.sat:
            raise ValueError("missing stage witness")
        witnesses.append({"carrier_changed": first, "processor_changed": second, "public_tail": "AS"})
    return {
        "z3_version": z3.get_version_string(),
        "assumption": "input HA; either stage can emit AS",
        "witnesses": witnesses,
        "limitation": "This is an illustrative finite model, not evidence that either stage changed a particular record.",
    }


def analyze(out):
    """Produce a date-level table and unmatched control ledger from retained records."""
    out = Path(out)
    conn = sqlite3.connect(f"file:{out / 'records.sqlite'}?mode=ro", uri=True)
    query = """SELECT date, carrier, cohort, eligible, class, COUNT(*) AS n
               FROM records GROUP BY 1,2,3,4,5 ORDER BY 1,2,3,4,5"""
    with (out / "daily.csv").open("x", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow(("date", "carrier", "cohort", "eligible", "tail_class", "count"))
        writer.writerows(conn.execute(query))
    query = """SELECT a.leg_id FROM records a WHERE a.carrier='AS'
        AND a.cohort IN ('hawaii_mainland','interisland')
        AND NOT EXISTS (SELECT 1 FROM route_controls c WHERE c.alaska_leg_id=a.leg_id)
        ORDER BY a.leg_id"""
    with (out / "unmatched-controls.csv").open("x", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow(("alaska_leg_id",))
        writer.writerows(conn.execute(query))
    write_counterexamples(conn, out)
    conn.close()


def write_counterexamples(conn, out):
    # These are suffix-pattern exceptions, not independently verified aircraft assignments.
    query = """SELECT leg_id,date,cohort,tail,class,eligible FROM records
        WHERE carrier='AS' AND cohort IN ('hawaii_mainland','interisland')
        AND ((date < '2026-04-22' AND class='HA') OR (date >= '2026-04-22' AND class='AS'))
        ORDER BY date,leg_id"""
    with (Path(out) / "suffix-counterexamples.csv").open("x", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow(("leg_id", "date", "cohort", "tail", "tail_class", "eligible"))
        writer.writerows(conn.execute(query))


def run(data, out):
    data, out = Path(data).resolve(), Path(out).resolve()
    if (
        data.is_relative_to(ROOT)
        or out.is_relative_to(ROOT)
        or out == data
        or data.is_relative_to(out)
        or out.exists()
    ):
        raise ValueError("fresh private output required")
    sources = []
    for month in range(1, 11):
        path = data / "frozen-20261220" / f"2026-{month:02d}.zip"
        meta = json.loads(path.with_suffix(".zip.json").read_text())
        sha = digest(path)
        if sha != meta["sha"]:
            raise ValueError(f"changed source: {path.name}")
        sources.append((path, meta, sha))
    out.mkdir(parents=True, mode=0o700)
    conn = sqlite3.connect(out / "records.sqlite")
    conn.execute(
        "CREATE TABLE records (leg_id TEXT PRIMARY KEY, edition TEXT, date TEXT, carrier TEXT, origin TEXT, destination TEXT, cohort TEXT, flight TEXT, raw_tail TEXT, tail TEXT, class TEXT, cancelled TEXT, diverted TEXT, eligible INTEGER)"
    )
    counts = Counter()
    inventory = []
    for path, meta, sha in sources:
        edition = path.stem
        with zipfile.ZipFile(path) as archive:
            members = [
                x for x in archive.infolist() if x.filename.lower().endswith(".csv") and not x.is_dir()
            ]
            if len(members) != 1:
                raise ValueError("expected one CSV member")
            with (
                archive.open(members[0]) as binary,
                io.TextIOWrapper(binary, encoding="utf-8-sig", newline="") as stream,
            ):
                reader = csv.DictReader(stream)
                required = {
                    "FlightDate",
                    "Reporting_Airline",
                    "Origin",
                    "Dest",
                    "OriginState",
                    "DestState",
                    "Tail_Number",
                    "Flight_Number_Reporting_Airline",
                    "Cancelled",
                    "Diverted",
                }
                if (
                    not reader.fieldnames
                    or len(reader.fieldnames) != len(set(reader.fieldnames))
                    or not required <= set(reader.fieldnames)
                ):
                    raise ValueError("invalid headers")
                total = selected = 0
                for line, row in enumerate(reader, 2):
                    total += 1
                    day = row["FlightDate"]
                    if not day.startswith(edition + "-"):
                        raise ValueError("service date outside source month")
                    carrier, group = row["Reporting_Airline"].strip().upper(), cohort(row)
                    if carrier != "AS" and group not in ("hawaii_mainland", "interisland", "other_hawaii"):
                        continue
                    raw = row["Tail_Number"]
                    tail = raw.strip().upper()
                    eligible = int(num(row["Cancelled"]) == 0 and num(row["Diverted"]) == 0)
                    values = (
                        f"{edition}_{line}",
                        edition,
                        day,
                        carrier,
                        row["Origin"].strip().upper(),
                        row["Dest"].strip().upper(),
                        group,
                        row["Flight_Number_Reporting_Airline"].strip(),
                        raw,
                        tail,
                        suffix(raw),
                        row["Cancelled"],
                        row["Diverted"],
                        eligible,
                    )
                    conn.execute("INSERT INTO records VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)", values)
                    counts[(edition, carrier, group, eligible, values[10])] += 1
                    selected += 1
            checked = check_positional_parser(archive, members[0], conn, edition)
            if checked != selected:
                raise ValueError("independent parser count mismatch")
            inventory.append(
                {
                    "edition": edition,
                    "path": str(path.relative_to(data)),
                    "url": meta["url"],
                    "sha256": sha,
                    "member": members[0].filename,
                    "source_rows": total,
                    "retained_rows": selected,
                    "independent_parser_checked": checked,
                    "metadata": meta,
                }
            )
        conn.commit()
    sql_counts = Counter(
        {
            tuple(r[:5]): r[5]
            for r in conn.execute(
                "SELECT edition,carrier,cohort,eligible,class,COUNT(*) FROM records GROUP BY 1,2,3,4,5"
            )
        }
    )
    if counts != sql_counts:
        raise ValueError("Python and SQL counts disagree")
    conn.execute("CREATE INDEX route_day ON records(date,origin,destination,carrier)")
    # Route-day matching is descriptive, not a flight or aircraft identity match.
    conn.execute(
        'CREATE TABLE route_controls AS SELECT a.leg_id AS alaska_leg_id, p.leg_id AS peer_leg_id FROM records a JOIN records p ON a.date=p.date AND a.origin=p.origin AND a.destination=p.destination WHERE a.carrier="AS" AND a.cohort IN ("hawaii_mainland","interisland") AND p.carrier<>"AS"'
    )
    conn.execute("CREATE INDEX alaska_control ON route_controls(alaska_leg_id)")
    route = dict(
        zip(
            ("alaska_legs", "matched_legs", "pairs"),
            conn.execute(
                'SELECT (SELECT COUNT(*) FROM records WHERE carrier="AS" AND cohort IN ("hawaii_mainland","interisland")), (SELECT COUNT(DISTINCT alaska_leg_id) FROM route_controls), (SELECT COUNT(*) FROM route_controls)'
            ).fetchone(),
            strict=True,
        )
    )
    conn.commit()
    conn.close()
    summary = {
        "sources": inventory,
        "stage_certificate": stage_certificate(),
        "counts": [
            dict(
                zip(
                    ("edition", "carrier", "cohort", "eligible", "tail_class", "count"),
                    (*key, value),
                    strict=True,
                )
            )
            for key, value in sorted(counts.items())
        ],
        "python_sql_count_match": True,
        "route_day_peer_controls": route,
        "stages": {
            "public_export": "observed; source edition per month above",
            "original_submissions": "unavailable",
            "receipts": "unavailable",
            "processing_records": "unavailable",
            "revision_history": "unavailable",
            "attribution": "unknown",
        },
        "limitations": [
            "One public reporting edition per month; no linked filings or receipt acknowledgments.",
            "Route-day peer controls are aggregate matches, not matched aircraft or independently verified flights.",
            "Counts describe reported suffixes, not true aircraft identity; missing and excluded records remain represented.",
            "Source metadata provides URL and hash, not acquisition or publication timestamps. No revision or causal attribution can be established.",
        ],
    }
    prior = data / "alaska-v3/review-05"
    if prior.exists():
        manifest_path = prior / "manifest.json"
        if digest(manifest_path) != "2199e0f4d87c4fc7bc2fcbd138b81b8c4cdd5f26c9d62e72870f144e6564807b":
            raise ValueError("changed prior review manifest")
        manifest = json.loads(manifest_path.read_text())
        receipt = prior / "receipts.json"
        if digest(receipt) != manifest["files"]["receipts.json"]:
            raise ValueError("changed prior source inventory")
        (out / "prior-source-search.json").write_bytes(receipt.read_bytes())
        summary["prior_source_search"] = {
            "path": "alaska-v3/review-05/receipts.json",
            "sha256": digest(receipt),
            "manifest_sha256": digest(manifest_path),
            "interpretation": "April marketing data shares BTS lineage; repeat reporting download had identical bytes, not a second revision. Earlier source requests and failures remain recorded.",
        }
    summary["directives"] = [
        {
            "url": "https://www.bts.gov/sites/bts.dot.gov/files/2025-11/Technical%20Directive%20No%2040%20On-Time%202026.pdf",
            "issue_date": "2025-11-17",
            "effective_date": "2026-01-01",
            "observation": "BTS describes electronic filing of scheduled flight performance data. This directive does not establish a particular flight's original tail or any later processing change.",
            "source": "BTS Technical Reporting Directive 40, pages 1 and 2",
        }
    ]
    (out / "summary.json").write_text(json.dumps(summary, indent=2, sort_keys=True) + "\n")
    (out / "requests-unsent.txt").write_text(
        "UNSENT DRAFT — BTS/DOT records request\n\nFor the retained January–October 2026 Alaska Airlines mainland–Hawaii and interisland reporting records, please provide original submissions, receipt acknowledgments, field definitions, revision histories and publication dates, including all editions and carrier-identifying keys. Please identify transformations and contractors between submission and public export, and describe access and redaction requirements. A narrower flight list can be supplied separately after authorization.\n\nDo not send without explicit owner approval.\n"
    )
    analyze(out)
    return summary


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("data", type=Path)
    p.add_argument("out", type=Path)
    a = p.parse_args()
    run(a.data, a.out)


if __name__ == "__main__":
    main()
