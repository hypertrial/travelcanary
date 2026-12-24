"""A retrospective manufacturer screen, based on the full BTS frame, without tracking selection."""

import csv
import json
import platform
import sqlite3
import subprocess
from collections import Counter
from contextlib import closing

from aviation.archive import ROOT, filehash
from scripts.alaska_registry import get_record, releases, snapshot_metadata, verified
from scripts.mainland_release import require


def bucket(record):
    if not record or not record.get("manufacturer"):
        return "missing"
    return "listed" if record["manufacturer"] in {"AIRBUS", "BOEING"} else "other"


def compare(db, row):
    reg = row["tail"]
    alt = reg[:-2] + "HA" if reg.endswith("AS") else ""
    direct = get_record(db, reg)
    swap = get_record(db, alt) if alt else None
    first, second = bucket(direct) if reg else "blank", bucket(swap)
    return dict(
        leg_id=row["leg_id"],
        date=row["FlightDate"],
        reported=reg,
        alternative=alt,
        direct=first,
        manufacturer=(direct or {}).get("manufacturer"),
        model=(direct or {}).get("model"),
        alternate=second if alt else "",
        alt_manufacturer=(swap or {}).get("manufacturer"),
        alt_model=(swap or {}).get("model"),
        restored=first != "listed" and second == "listed",
        control=bool(alt) and first == "listed",
        both_listed=first == second == "listed",
    )


def sql_check(db, rows):
    # Independent set join for all distinct reported and transformed identifiers.
    lookup = {
        n: (m or "")
        for n, m in db.execute(
            "select m.n_number,a.mfr from master m left join acftref a on a.code=m.mfr_mdl_code"
        )
    }
    for r in rows:
        for field, maker in [("reported", "manufacturer"), ("alternative", "alt_manufacturer")]:
            if r[field]:
                require(lookup.get(r[field][1:], "") == (r[maker] or ""), "manufacturer disagreement")


def run(data, flights, out, fixed=None):
    out.mkdir(exist_ok=True)
    sources = data / "alaska-v2/sources"
    editions = releases(sources)
    totals = []
    cached = {}
    evidence = []
    pins = {}
    for date in sorted({r["FlightDate"] for r in flights}):
        snapshot = fixed or date
        path = sources / f"aircraft-{snapshot}.db"
        if not path.exists():
            continue
        release = editions[snapshot]
        require(not path.is_symlink() and verified(path, release), "registry digest")
        with closing(sqlite3.connect(path.as_uri() + "?mode=ro&immutable=1", uri=True)) as db:
            metadata = snapshot_metadata(db, snapshot)
            master_rows = db.execute("select count(*) from master").fetchone()[0]
            pins[date] = {
                **release,
                "updated": metadata["last_updated"],
                "master_rows": master_rows,
                "excluded_small_extract": master_rows < 250000,
            }
            if master_rows < 250000:
                continue
            if fixed and not cached:
                fixed_rows = [compare(db, r) for r in flights]
                sql_check(db, fixed_rows)
                cached = {r["leg_id"]: r for r in fixed_rows}
            rows = [
                cached[r["leg_id"]] if fixed else compare(db, r) for r in flights if r["FlightDate"] == date
            ]
            if not fixed:
                sql_check(db, rows)
        evidence.extend(rows)
        c = Counter(r["direct"] for r in rows)
        totals.append(
            dict(
                date=date,
                records=len(rows),
                listed=c["listed"],
                other=c["other"],
                missing=c["missing"],
                blank=c["blank"],
                restored=sum(r["restored"] for r in rows),
                controls=sum(r["control"] for r in rows),
                both_listed=sum(r["both_listed"] for r in rows),
                distinct_restored=len({r["reported"] for r in rows if r["restored"]}),
            )
        )
    require(evidence, "no dated registry evidence")
    with (out / "models.csv").open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(evidence[0]))
        w.writeheader()
        w.writerows(evidence)
    (out / "model-sources.json").write_text(json.dumps(pins, indent=2, sort_keys=True))
    certify(evidence, totals, out)
    return totals


def certify(rows, totals, out):
    # Recount each day in the Lean kernel from encoded classifications.
    lines = [
        "import Lean",
        "set_option maxRecDepth 8192",
        "set_option maxHeartbeats 4000000",
        "def hits (xs : List Nat) (n : Nat) : Nat := (xs.filter (· == n)).length",
    ]
    for t in totals:
        key = "d" + t["date"][-2:]
        # 0 = listed, 1/2 = other or missing, 3/4 = other or missing with listed alternative, 5 = blank
        codes = [
            {"listed": 0, "other": 1, "missing": 2, "blank": 5}[r["direct"]] + 2 * int(r["restored"])
            for r in rows
            if r["date"] == t["date"]
        ]
        lines.extend(
            [
                f"def {key} : List Nat := {codes}",
                f"theorem {key}_counts : {key}.length = {t['records']} ∧ hits {key} 0 = {t['listed']} ∧ hits {key} 1 + hits {key} 3 = {t['other']} ∧ hits {key} 2 + hits {key} 4 = {t['missing']} ∧ hits {key} 5 = {t['blank']} ∧ hits {key} 3 + hits {key} 4 = {t['restored']} := by decide",
            ]
        )
    for name, part in [("before", totals[:]), ("after", totals[:])]:
        active = [x for x in part if (x["date"] < "2026-04-22") == (name == "before")]
        if not active:
            continue
        for field, expr in [
            ("flagged", lambda x: x["other"] + x["missing"]),
            ("restored", lambda x: x["restored"]),
            ("blank", lambda x: x["blank"]),
        ]:
            vals = [expr(x) for x in active]
            lines.append(f"theorem {name}_{field} : List.sum ({vals} : List Nat) = {sum(vals)} := by decide")
    lines.append(f"#print axioms {key}_counts")
    path = out / "ModelCounts.lean"
    path.write_text("\n".join(lines) + "\n")
    target = {
        ("Darwin", "arm64"): "darwin_aarch64",
        ("Linux", "x86_64"): "linux",
        ("Linux", "aarch64"): "linux_aarch64",
    }[(platform.system(), platform.machine())]
    lean = ROOT / f".tools/lean/lean-4.35.0-{target}/bin/lean"
    with (out / "models.log").open("w") as log:
        subprocess.run(
            [lean, "-DwarningAsError=true", path], stdout=log, stderr=subprocess.STDOUT, check=True
        )
    return filehash(path)
