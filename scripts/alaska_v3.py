"""Reproduce the frozen private follow-up. No network access or publication."""

import argparse
import json
import os
import platform
import subprocess
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import duckdb
import z3

from aviation.archive import ROOT, filehash
from scripts import alaska_proof, alaska_v3_flight, alaska_v3_hidden, alaska_v3_mechanism
from scripts.alaska_collect import baseline
from scripts.alaska_identity import unique
from scripts.alaska_study import groups, save
from scripts.alaska_v3_sources import marketing, read, write
from scripts.mainland_release import load, require

LOCK = "6570eb9ccf3a4edf10ac9c7ddb4d09ec5a48f4756b7fe1ff02e22221d8076a73"
RECEIPTS = "8d72b433c2369a0bdf77b474e2f38f986958a380ffcd7fcfd9685e88c10f7d4a"


def check(data):
    v = data / "alaska-v3"
    base = data / "alaska-v2/review-01"
    require(
        filehash(v / "protocol.json") == LOCK and filehash(v / "sources/receipts.json") == RECEIPTS,
        "changed research lock",
    )
    require(
        filehash(base / "manifest.json") == load(v / "protocol.json")["review_sha256"], "changed baseline"
    )
    manifest = load(base / "manifest.json")
    baseline(data)
    for root, kind in [(base, "files"), (ROOT, "code")]:
        for name, h in manifest[kind].items():
            require(filehash(root / name) == h, "changed " + name)
    for item in load(v / "sources/receipts.json")["sources"]:
        if item["asset"]:
            require(filehash(v / "sources" / item["asset"]) == item["sha256"], "source mismatch")
    h = load(base / "april/summary.json")["source"]["sha256"]
    require(
        h == filehash(v / "sources/reporting-recheck.zip") == filehash(data / "frozen-20261220/2026-04.zip"),
        "new reporting edition needs review",
    )
    return base


def audit_groups(data, base, out):
    ids = unique(read(base / "identity/identities.csv"), "leg_id")
    flight = unique(read(out / "flight/rows.csv"), "leg_id")
    dual = {r["leg_id"] for r in read(base / "fixed-2026-04-21/models.csv") if r["both_listed"] == "True"}
    require(flight.keys() == ids.keys() | dual, "flight inventory")
    for key, r in ids.items():
        r["identity_status"] = flight[key]["status"]
    pairs, g = groups(
        ids,
        unique(read(base / "pairs.csv"), "case_id"),
        unique(read(data / "mainland-v1/review/review.csv"), "leg_id"),
    )
    write(out / "pairs.csv", pairs)
    screened = read(base / "screened.csv")

    def days(label):
        return sorted(
            {
                int(r["day"])
                for r in screened
                if r["label"] == label and flight.get(r["leg_id"], {}).get("status") == "confirmed"
            }
        )

    source = out / "assignment.json"
    save(source, dict(groups=g, old_days=days("old"), new_days=days("new")))
    proof = alaska_proof.certify(source, out / "assignment")
    return proof


def reconcile(out):
    hidden = unique(read(out / "hidden/rows.csv"), "leg_id")
    tracks = unique(read(out / "hidden/tracking-evidence.csv"), "leg_id")
    require(tracks.keys() == hidden.keys(), "tracking keys")
    market = unique(read(out / "marketing.csv"), "leg_id")
    raw = unique(read(out / "mechanism/rows.csv"), "leg_id")
    april = {k for k, r in hidden.items() if r["date"].startswith("2026-04")}
    require(
        april
        == {k for k, r in raw.items() if r["reporting_carrier"] == "AS" and r["cohort"] == "hawaii_mainland"},
        "raw keys",
    )
    checks = []
    for k, r in hidden.items():
        t = tracks[k]
        require(t["reported"] == r["reported"] and t["date"] == r["date"], "tracking disagreement")
        if k in april:
            require(
                raw[k]["tail"] == r["reported"]
                and raw[k]["date"] == r["date"]
                and not raw[k]["normalized_differences"],
                "source disagreement",
            )
        flags = []
        for snapshot in ("fixed21", "fixed22"):
            flags.append(
                r[snapshot + "_direct"] in {"other", "missing"} and r[snapshot + "_alternate"] == "listed"
            )
        require(flags[0] == (r["fixed21_restored"] == "True"), "restoration mismatch")
        accepted = t["review_screen"] == "accepted"
        predicted = r["reported"][:-2] + "HA" if flags[0] else r["reported"]
        checks.append(
            dict(
                leg_id=k,
                day=r["date"],
                reported=r["reported"],
                observed=t["associated_registration"],
                direct=r["fixed21_direct"],
                alternate=r["fixed21_alternate"],
                flag=flags[0],
                sensitivity=flags[1],
                dual=r["dual"] == "True",
                accepted=accepted,
                agrees=accepted and t["associated_registration"] == predicted,
                market=market[k]["result"] if k in april else "outside",
            )
        )
    write(out / "checks.csv", checks)
    with duckdb.connect() as db:
        for name, path in [
            ("h", "hidden/rows.csv"),
            ("t", "hidden/tracking-evidence.csv"),
            ("m", "marketing.csv"),
            ("f", "flight/rows.csv"),
            ("r", "mechanism/rows.csv"),
        ]:
            db.read_csv(str(out / path), all_varchar=True).create_view(name)
        sql = db.execute("""select h.date<'2026-04-22',count(*),count(h.reported),
        countif(fixed21_direct in ('missing','other') and fixed21_alternate='listed'),
        countif(fixed22_direct in ('missing','other') and fixed22_alternate='listed'),
        countif(fixed21_direct='listed' and fixed21_alternate='listed'),
        countif(t.review_screen='accepted'),
        countif(t.review_screen='accepted' and t.associated_registration=if(h.fixed21_restored='True',left(h.reported,length(h.reported)-2)||'HA',h.reported)),
        countif(t.review_screen='accepted' and h.dual='True'),
        countif(t.review_screen='accepted' and h.fixed21_restored='True')
        from h join t using(leg_id) group by 1 order by 1 desc""").fetchall()
        require(len(sql) == 2, "periods")
        periods = {}
        for early, *counts in sql:
            rs = [r for r in checks if (r["day"] < "2026-04-22") == early]
            expect = [
                len(rs),
                sum(bool(hidden[r["leg_id"]]["reported"]) for r in rs),
                *[sum(r[k] for r in rs) for k in ["flag", "sensitivity", "dual", "accepted", "agrees"]],
                sum(r["dual"] and r["accepted"] for r in rs),
                sum(r["flag"] and r["accepted"] for r in rs),
            ]
            require(expect == counts, "SQL disagrees with Python")
            periods["before" if early else "after"] = dict(
                zip(
                    "total nonblank flags sensitivity dual accepted agrees dual_accepted flags_accepted".split(),
                    counts,
                    strict=True,
                )
            )
        sql_market = dict(db.execute("select result,count(*) from m group by 1").fetchall())
        require(sql_market == dict(Counter(r["result"] for r in market.values())), "marketing totals")
        confirmed, wrong, unknown = db.execute(
            """select countif(f.status='confirmed'),countif(f.status='wrong'), countif(f.status is null or f.status not in ('confirmed','wrong')) from h left join f using(leg_id) where h.dual='True' and h.exclusion='eligible'"""
        ).fetchone()
        early_ha = db.execute(
            """select leg_id from r where reporting_carrier='AS' and cohort='interisland' and date<'2026-04-22' and tail_class='HA' order by leg_id"""
        ).fetchall()
        islands = db.execute(
            """select date<'2026-04-22', count(*),countif(tail_class='HA'),countif(tail_class='AS') from r where reporting_carrier='AS' and cohort='interisland' and cast(cancelled as double)=0 and cast(diverted as double)=0 group by 1 order by 1 desc"""
        ).fetchall()
    return dict(
        periods=periods,
        marketing=sql_market,
        dual_eligible=dict(confirmed=confirmed, wrong=wrong, unknown=unknown),
        early_interisland_ha=[raw[k] for (k,) in early_ha],
        islands=islands,
    )


def certify(out, s):
    model = ROOT / "proofs/alaska/Followup.lean"
    lines = [model.read_text()]
    bounds = s["dual_eligible"]
    a, b, c = [bounds[k] for k in ("confirmed", "wrong", "unknown")]
    require(all(type(x) is int and x >= 0 for x in (a, b, c)), "invalid counts")
    missing = z3.Int("errors_among_unknown")
    actual = b + missing
    solver = z3.Solver()
    solver.add(missing >= 0, missing <= c)
    for n in [b, b + c]:
        require(solver.check(actual == n) == z3.sat, "endpoint infeasible")
    require(solver.check(z3.Or(actual < b, actual > b + c)) == z3.unsat, "invalid bounds")
    lines.append(f"theorem bounds_total : {a} + {b} + {c} = {a + b + c} := by decide")
    lines.append(
        f"theorem dual_range (u : Nat) (h : u ≤ {c}) : {b} ≤ {b} + u ∧ {b} + u ≤ {b + c} := Followup.census {b} {c} u h"
    )
    for period, p in s["periods"].items():
        accepted = p["accepted"]
        hits = p["agrees"]
        lines.append(
            f"theorem {period}_screen : {p['flags']} + {p['dual']} ≤ {p['nonblank']} ∧ {p['nonblank']} ≤ {p['total']} ∧ {hits} ≤ {accepted} ∧ {p['flags_accepted']} + {p['dual_accepted']} ≤ {accepted} := by decide"
        )
    if (out / "checks.csv").exists():
        # The following identity is a retrospective check on this pinned study only.
        retained = [r for r in read(out / "checks.csv") if r["accepted"] == "True"]
        require(
            len(retained) == 1298 and all(r["agrees"] == "True" for r in retained),
            "tracking rule counterexample",
        )
        lines.extend(
            [
                "set_option maxRecDepth 8192",
                "set_option maxHeartbeats 5000000",
                "def tailMatch (reported observed : Nat) (direct alt : Bool) : Bool := (if !direct && alt && reported % 65536 == 16723 then reported / 65536 * 65536 + 18497 else reported) == observed",
            ]
        )

        # Encode the complete ASCII strings as big-endian integers. AS=0x4153, HA=0x4841.
        def code(value):
            require(value.isascii() and value.isalnum() and value.startswith("N"), "invalid aircraft key")
            return int.from_bytes(value.encode("ascii"), "big")

        failures = []
        for i in range(0, len(retained), 50):
            chunk = retained[i : i + 50]
            expressions = []
            for row in chunk:
                origin = code(row["reported"])
                observed = code(row["observed"])
                direct = row["direct"] == "listed"
                alt = row["alternate"] == "listed"
                expressions.append(f"tailMatch {origin} {observed} {str(direct).lower()} {str(alt).lower()}")
                failures.append(
                    z3.If(not direct and alt and origin % 65536 == 16723, origin - 16723 + 18497, origin)
                    != observed
                )
            lines.append(
                f"theorem agree_{i} : ([{','.join(expressions)}] : List Bool).count true = {len(chunk)} := by decide"
            )
        require(z3.Solver().check(z3.Or(*failures)) == z3.unsat, "Z3 registration disagreement")
    # Two genuinely different stage assignments can yield identical public outputs.
    x, y = z3.Bools("carrier_changed processor_changed")
    sol = z3.Solver()
    sol.add(z3.Xor(x, y))
    require(sol.check(x) == sol.check(y) == z3.sat, "stage ambiguity")
    source = out / "Followup.lean"
    source.write_text("\n".join(lines) + "\n")
    target = {
        ("Darwin", "arm64"): "darwin_aarch64",
        ("Linux", "x86_64"): "linux",
        ("Linux", "aarch64"): "linux_aarch64",
    }[(platform.system(), platform.machine())]
    lean = ROOT / f".tools/lean/lean-4.35.0-{target}/bin/lean"
    result = subprocess.run(
        [lean, "-DwarningAsError=true", source], capture_output=True, text=True, timeout=180
    )
    log = result.stdout + result.stderr
    (out / "lean.log").write_text(log)
    require(result.returncode == 0 and "sorry" not in log, "Lean rejected")
    return dict(
        model=filehash(model),
        lean=filehash(source),
        z3=z3.get_version_string(),
        stage_witnesses=["carrier only", "processor only"],
        possible_dual_errors=[b, b + c],
    )


def run(data, out, adjudications=None):
    data, out = data.resolve(), out.resolve()
    require(
        not data.is_relative_to(ROOT) and not out.is_relative_to(ROOT) and not out.exists(),
        "fresh private output required",
    )
    base = check(data)
    out.mkdir(mode=0o700, parents=True)
    with ThreadPoolExecutor(max_workers=3) as pool:
        jobs = [
            pool.submit(alaska_v3_flight.run, data, out / "flight", adjudications),
            pool.submit(alaska_v3_hidden.run, data, out / "hidden"),
            pool.submit(alaska_v3_mechanism.run, data, out / "mechanism"),
        ]
        flights, hidden, mechanism = [job.result() for job in jobs]
    frozen = {p.relative_to(out).as_posix(): filehash(p) for p in sorted(out.rglob("*")) if p.is_file()}
    save(out / "branch-lock.json", frozen)
    cross = marketing(data, out)
    proof = audit_groups(data, base, out)
    s = reconcile(out)
    s.update(
        marketing_by_group=cross,
        flight_status=flights["status_counts"],
        groups=proof["groups"],
        independent_dates=proof["possible_transition_days"],
        release="withheld",
        registry_coverage=dict(Counter(r["daily_status"] for r in read(out / "hidden/rows.csv"))),
    )
    require(
        sum(p["total"] for p in s["periods"].values()) == hidden["frame_rows"]
        and mechanism["baseline"]["matched"] == 3667,
        "frame drift",
    )
    s["certificate"] = certify(out, s)
    for rel in ["protocol.json", "sources/receipts.json"]:
        (out / Path(rel).name).write_bytes((data / "alaska-v3" / rel).read_bytes())
    check(data)
    require(all(filehash(out / f) == h for f, h in frozen.items()), "branch changed during integration")
    save(out / "summary.json", s)
    from scripts.alaska_v3_report import render

    render(out, s)
    save(
        out / "manifest.json",
        dict(
            protocol=LOCK,
            receipts=RECEIPTS,
            code={p.name: filehash(p) for p in sorted((ROOT / "scripts").glob("alaska_v3*.py"))},
            files={p.relative_to(out).as_posix(): filehash(p) for p in sorted(out.rglob("*")) if p.is_file()},
        ),
    )
    return s


if __name__ == "__main__":
    os.umask(0o077)
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("data", type=Path)
    parser.add_argument("out", type=Path)
    parser.add_argument("--adjudications", type=Path)
    print(json.dumps(run(**vars(parser.parse_args())), indent=2))
