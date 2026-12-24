"""Private, linked Alaska evidence editions. No access to sealed outcomes."""

import argparse
import os
import re
import sqlite3
import subprocess
import time
from collections import Counter, defaultdict
from datetime import UTC, datetime
from html import escape
from pathlib import Path

from aviation.archive import ROOT, filehash
from scripts.alaska4_checks import checks
from scripts.alaska4_future import rehearsal
from scripts.alaska4_identity import LOCK_PATHS
from scripts.alaska_identity import adjudicate, unique
from scripts.alaska_proof import certify
from scripts.alaska_study import save, signals, table
from scripts.mainland_release import load, require
from scripts.rotation_alaska import read

BRANCHES = ("boundary", "identity-02", "future-03", "mech4-edition-02", "context", "faa")


def files(base):
    require(base.resolve() == base and base.is_dir(), "unsafe or absent directory")
    result = {}
    for p in base.rglob("*"):
        require(not p.is_symlink(), "linked evidence")
        if p.is_file():
            result[str(p.relative_to(base))] = filehash(p)
    return result


def validate(data):
    v = data / "alaska-v4"
    require(v.resolve() == v and not data.is_relative_to(ROOT), "private data required")
    for name in ("lock.sha256", "inputs-03.json"):
        require((v / name).resolve() == v / name, "linked manifest")
    for folder in BRANCHES:
        require((v / folder).resolve() == v / folder, "unexpected link")
    require(
        filehash(v / "inputs-03.json") == "f7d80a32431df8938d1346c47675bd7d61f749f651aa5b8d24c2e0f5a39a7df8",
        "unexpected private edition",
    )
    require(
        filehash(v / "lock.sha256") == "7e3731398b1be64519b90c1a5258523b2ca34ea3cca52a5dabb93f8c98c8dd02",
        "changed protocol lock",
    )
    pins = load(v / "inputs-03.json")
    actual = {folder: files(v / folder) for folder in BRANCHES}
    require(actual == pins, "branch evidence changed")
    for line, expected in zip((v / "lock.sha256").read_text().splitlines(), LOCK_PATHS, strict=True):
        h, name = line.split("  ", 1)
        require(name == "../travelcanary-data/" + expected, "unexpected source root")
        p = data / name.removeprefix("../travelcanary-data/")
        require(
            p.resolve() == p
            and p.is_relative_to(data)
            and p.relative_to(data).parts[0]
            in {"alaska-v2", "alaska-v3", "alaska-v4", "rotation-prospective", "rotation-prospective-v2"}
            and filehash(p) == h,
            "lock drift",
        )
    b = load(v / "boundary/manifest.json")
    require(
        b["files"] == {k: h for k, h in actual["boundary"].items() if k != "manifest.json"}
        and b["code"] == filehash(ROOT / "scripts/alaska4_boundary.py"),
        "boundary manifest",
    )
    i = load(v / "identity-02/summary.json")
    require(
        i["boundary_sha256"] == actual["boundary"]["screened.csv"]
        and i["lock_sha256"] == filehash(v / "lock.sha256")
        and i["script_sha256"] == filehash(ROOT / "scripts/alaska4_identity.py"),
        "identity version",
    )
    require(
        all(
            actual["identity-02"][k] == h
            for k, h in (i["output_sha256"] | i["carried_artifact_sha256"]).items()
        ),
        "identity receipt",
    )
    f = load(v / "future-03/proof-receipt.json")["sha256"]
    require(
        f["summary"] == actual["future-03"]["summary.json"]
        and rehearsal() == load(v / "future-03/summary.json"),
        "synthetic drift",
    )
    for key, name in [
        ("rehearsal_source", "scripts/alaska4_future.py"),
        ("lean_source", "proofs/alaska/Future.lean"),
        ("z3_source", "proofs/alaska/future_z3.py"),
    ]:
        require(filehash(ROOT / name) == f[key], "proof source drift")
    sources = load(v / "mech4-edition-02/summary.json")["sources"]
    require([r["edition"] for r in sources] == [f"2026-{n:02}" for n in range(1, 11)], "missing edition")
    for r in sources:
        require(
            r["retained_rows"] == r["independent_parser_checked"]
            and filehash(data / "frozen-20261220" / (r["edition"] + ".zip")) == r["sha256"],
            "mechanism input drift",
        )
    return filehash(v / "inputs-03.json")


def reviews(inbox, rows, flights):
    # Only manually curated packets are eligible. No code in the inbox is executed.
    require(inbox.resolve() == inbox, "linked inbox")
    by_leg = defaultdict(list)
    for path in sorted(inbox.glob("*.json")):
        require(path.is_file() and not path.is_symlink() and path.stat().st_size <= 2**20, "invalid packet")
        record = load(path)
        key = record["leg_id"]
        require(
            key in rows and record["blinded"] is True and record["lineage_reviewed"] is True,
            "review attestation missing",
        )
        reviewer = record["reviewer"].strip().casefold()
        require(reviewer and reviewer not in [r[0] for r in by_leg[key]], "duplicate reviewer")
        for field in ("registry", "operation"):
            src = record[field]
            require(
                re.fullmatch("[a-f0-9]{64}", src["sha256"]) and src["path"] == src["sha256"],
                "content-addressed evidence required",
            )
            proof = inbox / src["path"]
            require(proof.is_file() and not proof.is_symlink() and proof.stat().st_size > 0, "invalid source")
        op = record["operation"]
        flight = flights[key]
        require(
            op.get("operating_carrier") == "AS" and op.get("unique_movement") is True,
            "operating carrier or uniqueness unverified",
        )
        for field in ("takeoff", "landing"):
            epoch = op.get(field + "_utc")
            require(type(epoch) is int and abs(epoch - int(flight[field])) <= 180, "operation time conflict")
        require(op["takeoff_utc"] < op["landing_utc"], "time order")
        row = rows[key]
        status, _ = adjudicate(inbox, key, [(row["tracked"], row["icao"])], [], flights[key], [record])
        by_leg[key].append((reviewer, status, record))
    labels = {}
    for key, rs in by_leg.items():
        statuses = {x[1] for x in rs}
        if len(rs) < 2:
            labels[key] = "pending"
        elif (
            len(statuses) > 1
            or len({(r[2]["operation"]["takeoff_utc"], r[2]["operation"]["landing_utc"]) for r in rs}) > 1
        ):
            labels[key] = "disputed"
        else:
            row = rows[key]
            combined, _ = adjudicate(
                inbox, key, [(row["tracked"], row["icao"])], [], flights[key], [r[2] for r in rs]
            )
            labels[key] = combined
    return labels


def dashboard(out, report, groups):
    blocks = []
    for title, rows in groups.items():
        header = "".join(f"<th>{escape(k)}</th>" for k in rows[0])
        body = "".join(
            "<tr>" + "".join(f"<td>{escape(str(x))}</td>" for x in r.values()) + "</tr>" for r in rows
        )
        blocks.append(
            f"<details><summary>{escape(title)} · {len(rows)}</summary><div><table><thead><tr>{header}</tr></thead><tbody>{body}</tbody></table></div></details>"
        )
    (out / "index.html").write_text(
        """<!doctype html><meta charset=utf-8><meta name=viewport content="width=device-width, initial-scale=1"><title>Alaska | Private evidence</title>
<style>body{background:#f4f3ed;color:#153333;font:17px/1.5 system-ui;max-width:1020px;margin:4vh auto;padding:20px}h1{font:2.4em Georgia}p{max-width:79ch}details{background:white;margin:10px 0;padding:14px}summary{cursor:pointer;font-weight:600}div{overflow:auto;max-height:52vh}table{border-collapse:collapse;font:14px monospace}td,th{white-space:nowrap;padding:8px;border-bottom:1px solid #ddd;text-align:left}th{position:sticky;top:0;background:#164846;color:white}input{padding:10px;width:90%;font:inherit}</style>
<small>TRAVELCANARY / PRIVATE RESEARCH / RELEASE WITHHELD</small><h1>Alaska aircraft registrations</h1>"""
        + "".join("<p>" + escape(t) + "</p>" for t in report.split("\n\n"))
        + """<label>Filter evidence<br><input type=search placeholder="Flight key, date, registration or route"></label>"""
        + "".join(blocks)
        + """<script>document.querySelector('input').oninput=e=>{let q=e.target.value.toLowerCase();for(let tr of document.querySelectorAll('tbody tr'))tr.hidden=!tr.textContent.toLowerCase().includes(q)}</script>"""
    )


def review_signals(ledger):
    return signals([dict(r, day=int(r["day"])) for r in ledger if r["review"] == "confirmed"])


def packet_history(v, pins):
    """Check all completed editions of these inputs, including before a restart."""
    inbox = v / "incoming"
    observed = files(inbox)
    for name in observed:
        require(
            "/" not in name and (name.endswith(".json") or re.fullmatch("[a-f0-9]{64}", name)),
            "unexpected inbox file",
        )
    for edition in v.glob("report-*"):
        require(not edition.is_symlink(), "linked edition")
        manifest = edition / "manifest.json"
        if not manifest.exists():
            continue
        require(not manifest.is_symlink() and manifest.is_file(), "invalid prior manifest")
        prior = load(manifest)
        if prior["inputs"] == pins:
            require(prior["packets"].items() <= observed.items(), "incoming evidence must be append-only")
    return observed


def check_schedule(results):
    require(
        results["days"] == results["fits"] == 29
        and results["first"] == "2026-10-03"
        and results["last"] == "2026-10-31"
        and results["models"] == {"737-890": 2 * results["tails"]},
        "October schedule or model evidence changed",
    )


def run(data, out):
    v = data / "alaska-v4"
    require(
        not out.exists() and out.parent == v and out.name.startswith("report-"),
        "fresh private report required",
    )
    pins = validate(data)
    inbox = v / "incoming"
    require(inbox.resolve() == inbox, "linked packet directory")
    packets = packet_history(v, pins)
    out.mkdir(mode=0o700)
    b = v / "boundary"
    summary = load(b / "summary.json")
    identity = load(v / "identity-02/summary.json")
    rows = unique(read(b / "screened.csv"), "leg_id")
    flights = unique(read(b / "april/flights.csv"), "leg_id")
    labels = reviews(inbox, rows, flights)
    ledger = [dict(**r, review=labels.get(k, "pending")) for k, r in rows.items()]
    table(out / "review.csv", ledger)

    reviewed = load(b / "assignment.json")
    reviewed.update(review_signals(ledger))
    save(out / "reviewed-dates.json", reviewed)
    updated = certify(out / "reviewed-dates.json", out / "reviewed-dates")
    summary["reviewed_date_candidates"] = updated["possible_transition_days"]
    summary["review_scope"] = (
        "Conditional on transcribed evidence and reviewer attestations. Historical reliability cohorts are unchanged."
    )
    dbpath = v / "mech4-edition-02/records.sqlite"
    with sqlite3.connect(dbpath.as_uri() + "?mode=ro&immutable=1", uri=True) as db:
        db.execute("pragma trusted_schema=off")
        results = checks(data, db, out, b)
    check_schedule(results)
    require(load(out / "solver.json")["shared"] == summary["conditional"], "conditional proof disagreement")
    for name in ("Identity4", "Mechanism4"):
        with (out / (name + ".log")).open("x") as f:
            subprocess.run(
                ["lean", str(ROOT / f"proofs/alaska/{name}.lean")],
                stdout=f,
                stderr=subprocess.STDOUT,
                check=True,
            )
    byera = {}
    for era, before in [("before", True), ("after", False)]:
        group = [r for r in ledger if (int(r["day"]) < 22) == before]
        byera[era] = dict(
            n=len(group),
            statuses=Counter(r["review"] for r in group),
            adverse=sum(r["review"] != "confirmed" for r in group),
        )
    summary.update(
        context=results,
        review=byera,
        private_queue=identity["all_pending_legs"],
        release="withheld",
        prospective_synthetic_only=True,
    )
    save(out / "summary.json", summary)
    report = f"""May 1 UTC filled the archive gap for 68 April service records. Of 3,667 April flights, {len(rows):,} passed the tracking screen. The 34 additions include 26 HA agreements and eight other agreements. All 1,610 previous associations were preserved. Thirty matches with only one endpoint and four unresolved records remain outside the screen among those 68.

The shared switch model permits April 22 only given the tracking labels. Using dual-reviewed agreements alone, {len(summary["reviewed_date_candidates"])} possibilities remain including the after-April option when feasible. Separate switches have multiple possible dates for {results["cuts"]["route"]["multiple"]} routes and {results["cuts"]["tracked"]["multiple"]} aircraft. A simultaneous fleet-wide switch is unproven.

The FAA search extracts link 16 adjacent aircraft to {results["observations"]} screened records with {results["mismatches"]} address disagreements. Only {results["spans"]} listed certificate periods span both dates. Cached register entries cannot independently place an aircraft on a flight.

All {results["legs"]} eligible AS-suffix interisland records from April 22 through October fall on October 3–31 between Honolulu and Kahului. Each day has one reported tail and three flights each way. Both October 3 and 4 snapshots list all {results["tails"]} registrations as Boeing 737-890s. This fits Alaska’s announced schedule. It does not confirm individual assignments. Video descriptions remain unverified leads.

The same public value can arise from different processing stages. Original submissions and linked revision histories remain unavailable. Peer controls use shared route and date and may repeat. The 4,107-leg review queue overlaps the tracking sample. Review outcomes on screened flights are {dict(Counter(r["review"] for r in ledger))}. No reliability threshold is certified.

December remains sealed. Prospective results are synthetic only. The original rotation test and schema review are outstanding. No external requests have been sent."""
    (out / "report.md").write_text(report + "\n")
    dashboard(
        out,
        report,
        {
            "Screened flights": ledger,
            "Boundary cases": read(b / "boundary.csv"),
            "Schedule": read(out / "schedule.csv"),
            "Mode S comparisons": read(out / "addresses.csv"),
            "Alternative dates": read(out / "alternatives.csv"),
            "Control comparisons": read(out / "placebos.csv"),
            "Unverified leads": read(out / "leads.csv"),
        },
    )
    require(files(inbox) == packets and validate(data) == pins, "evidence changed during run")
    save(
        out / "manifest.json.tmp",
        dict(
            files=files(out),
            inputs=pins,
            packets=packets,
            code={
                str(p.relative_to(ROOT)): filehash(p)
                for p in [
                    *sorted((ROOT / "scripts").glob("alaska*.py")),
                    *sorted((ROOT / "proofs/alaska").glob("*.lean")),
                    ROOT / "scripts/rotation_alaska.py",
                    ROOT / "scripts/rotation_raw.py",
                    ROOT / "aviation/adsb/reconstruct.py",
                ]
            },
        ),
    )
    (out / "manifest.json.tmp").replace(out / "manifest.json")
    print(out, flush=True)


if __name__ == "__main__":
    os.umask(0o077)
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("data", type=Path)
    parser.add_argument("out", type=Path, nargs="?")
    parser.add_argument("--watch", action="store_true")
    args = parser.parse_args()
    data = args.data.resolve()
    if args.watch:
        if args.out:
            parser.error("--watch selects fresh output names")
        v = data / "alaska-v4"
        validate(data)
        prior = None
        while True:
            observed = files(v / "incoming")
            if prior != observed:
                if prior is not None:
                    require(prior.items() <= observed.items(), "incoming evidence must be append-only")
                out = v / ("report-" + datetime.now(UTC).strftime("%Y%m%dT%H%M%S%f"))
                run(data, out)
                prior = load(out / "manifest.json")["packets"]
            time.sleep(120)
    elif args.out:
        run(data, args.out.resolve())
    else:
        parser.error("provide a fresh private destination or --watch")
