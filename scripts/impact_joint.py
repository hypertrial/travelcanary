"""Independent replay of the island scenario and joint mainland sensitivity."""

import csv
import json
import sys
from collections import defaultdict, namedtuple
from pathlib import Path

import duckdb

from aviation.archive import ROOT, filehash

Leg = namedtuple("Leg", "key tail origin dest st latest lastfin cancelled diverted landings delay late")


def clean(x):
    return x.cancelled == x.diverted == x.landings == 0


def histories(legs, edits):
    groups = defaultdict(list)
    for leg in legs:
        if leg.cancelled != 1:
            groups[edits.get(leg.key, leg.tail)].append(leg)
    result = {}
    for group in groups.values():
        known = [x for x in group if x.st is not None]
        known.sort(key=lambda x: (x.st, x.key))
        complete = len(known) == len(group)
        last_end = last_start = None
        prev = None
        for i, x in enumerate(known):
            if (x.late or 0) > 0:
                cap = None
                if (
                    complete
                    and prev
                    and clean(prev)
                    and clean(x)
                    and x.latest == x.st
                    and last_start < x.st
                    and last_end <= x.st
                    and (i + 1 == len(known) or known[i + 1].st > x.st)
                    and (x.origin or "").strip()
                    and prev.dest == x.origin
                    and prev.delay is not None
                ):
                    cap = max(0, prev.delay)
                result[x.key] = (prev.key if prev else None, cap)
            complete = complete and x.lastfin is not None and x.latest is not None
            if complete:
                last_end = max(last_end, x.lastfin) if last_end is not None else x.lastfin
                last_start = max(last_start, x.latest) if last_start is not None else x.latest
            prev = x
    return result


def excess(minutes, cap):
    return None if cap is None else max(0, minutes - cap)


def read(path):
    with path.open() as f:
        return list(csv.DictReader(f))


def run(data, out):
    if out.is_relative_to(ROOT) or out.exists():
        raise ValueError("fresh private output required")
    base = data / "rotation-impact-complete/comparison.parquet"
    times = data / "rotations-v1/times.parquet"
    study = data / "alaska-v3/review-05"
    proof = data / "rotation-impact-proof/receipt.json"
    receipt = json.loads(proof.read_text())
    manifest = study / "manifest.json"
    hashes = json.loads(manifest.read_text())["files"]
    mapping = data / "rotation-envelopes/mapping.csv"
    expected = {
        base: receipt["comparison_digest"],
        times: receipt["times_digest"],
        mapping: json.loads((base.parent / "summary.json").read_text())["mapping_digest"],
        **{study / k: hashes[k] for k in ["hidden/rows.csv", "hidden/tracking-evidence.csv"]},
    }
    for path, digest in expected.items():
        if filehash(path) != digest:
            raise ValueError(path.name)
    island = {
        (x["period"], int(x["row"])): x["registration"] for x in read(mapping) if x["changed"] == "True"
    }
    flagged = {
        x["leg_id"]: x["reported"]
        for x in read(study / "hidden/rows.csv")
        if x["category"] == "mismatch-proxy"
    }
    tracked = {
        x["leg_id"]: x["associated_registration"]
        for x in read(study / "hidden/tracking-evidence.csv")
        if x["transformation"] == "AS-to-HA" and x["both_endpoints"] == "True"
    }
    tails = set(flagged.values()) | {v[:-2] + "HA" for v in flagged.values()}
    tails.update(x["registration"] for x in read(mapping))
    tails.update(x[:-2] + "AS" for x in island.values())
    with duckdb.connect(config={"threads": 1}) as db:
        records = db.execute(
            """select period,csv_row,tail,Origin,Dest,st,latest,lastfin,Cancelled,Diverted,DivAirportLandings,ArrDelay,LateAircraftDelay
        from read_parquet(?) where tail in (select unnest(?))""",
            [str(times), sorted(tails)],
        ).fetchall()
        # The earlier scenario also changed unprojected interisland legs, including diversions.
        expanded = {
            (p, r): v[:-2] + "HA"
            for p, r, v in db.execute(
                """
            select period,csv_row,tail from read_parquet(?) where carrier='AS'
            and FlightDate between '2026-01-01' and '2026-04-21' and Origin<>Dest
            and Origin in ('HNL','OGG','KOA','LIH','ITO','JHM','MKK','LNY')
            and Dest in ('HNL','OGG','KOA','LIH','ITO','JHM','MKK','LNY')
            and regexp_full_match(tail,'N[1-9][A-Z0-9]{0,2}AS') and tail in (select unnest(?))
        """,
                [str(times), sorted(tails)],
            ).fetchall()
        }
        if not island.items() <= expanded.items():
            raise ValueError("island edition")
        island = expanded
        baseline = db.execute(
            """select period,csv_row,LateAircraftDelay,before_previous_period,before_previous_row,before_cap,after_previous_period,after_previous_row,after_cap from read_parquet(?)""",
            [str(base)],
        ).fetchall()
    legs = [Leg((p, r), *v) for p, r, *v in records]
    lookup = {x.key: x for x in legs}
    mainland = {(p, int(r)): tail[:-2] + "HA" for k, tail in flagged.items() for p, r in [k.split("_")]}
    if (
        len(lookup) != len(legs)
        or island.keys() & mainland.keys()
        or any(lookup[k].tail != v[:-2] + "AS" for k, v in (island | mainland).items())
        or any(flagged[k][:-2] + "HA" != v for k, v in tracked.items())
    ):
        raise ValueError("inconsistent registration mapping")
    scenarios = {
        "reported": {},
        "island": island,
        "joint": island | mainland,
        "tracked_mainland_only": {k: v for k, v in mainland.items() if f"{k[0]}_{k[1]}" in tracked},
    }
    runs = {s: histories(legs, m) for s, m in scenarios.items()}
    summary = {s: defaultdict(int) for s in scenarios}
    out.mkdir(mode=0o700, parents=True)
    with (out / "sensitivity.csv").open("x", newline="") as f:
        w = csv.writer(f)
        w.writerow(
            ["period", "csv_row", "minutes", "scenario", "previous", "cap", "excess", "target_flagged"]
        )
        seen = set()
        for p, r, m, bp, br, bc, ap, ar, ac in sorted(baseline):
            k = p, r
            if k in seen or lookup[k].late != m or m <= 0:
                raise ValueError("baseline key")
            seen.add(k)
            for name, h in runs.items():
                prev, cap = h.get(k, (None, None))
                for s, period, row, c in [("reported", bp, br, bc), ("island", ap, ar, ac)]:
                    if name == s and (prev, cap) != ((period, row) if row else None, c):
                        raise ValueError((k, name, prev, cap, period, row, c))
                delta = excess(m, cap)
                a = summary[name]
                a["records"] += 1
                a["recorded_minutes"] += m
                a["conditional"] += cap is not None
                a["exceeded"] += bool(delta)
                a["excess_minutes"] += delta or 0
                a["unresolved_minutes"] += m if cap is None else 0
                a["changed_previous"] += prev != runs["reported"].get(k, (None, None))[0]
                w.writerow([p, r, m, name, f"{prev[0]}_{prev[1]}" if prev else "", cap, delta, k in mainland])
    if summary["island"]["changed_previous"] != receipt["counts"]["predecessor_changed"]:
        raise ValueError("replay mismatch")
    (out / "summary.json").write_text(
        json.dumps(
            dict(
                scenarios=summary,
                outputs={name: filehash(out / name) for name in ["sensitivity.csv"]},
                edits={s: len(m) for s, m in scenarios.items()},
                inputs={str(p.relative_to(data)): v for p, v in expected.items()},
                scope="Fixed prior positive-claim cohort. Scenario totals have different cap coverage. Tracking is selective. No confirmed edits.",
            ),
            indent=2,
        )
    )


if __name__ == "__main__":
    run(*(Path(p).resolve() for p in sys.argv[1:]))
