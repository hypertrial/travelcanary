"""Rebuild a separate, private, retrospective Alaska evidence edition."""

import argparse
import csv
import json
import os
from collections import Counter
from pathlib import Path

import duckdb

from aviation.archive import ROOT, filehash
from scripts import alaska_april, alaska_identity, alaska_proof, alaska_registry
from scripts.alaska_collect import DAYS, baseline, plan
from scripts.alaska_identity import unique
from scripts.alaska_models import run as model_screen
from scripts.mainland_release import days, load, require
from scripts.rotation_alaska import read


def save(p, v):
    p.write_text(json.dumps(v, indent=2, sort_keys=True) + "\n")


def table(p, rows):
    with p.open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)


def groups(ids, certs, frame):
    expected = {k for k, r in frame.items() if r["screen"] == "accepted"}
    actual = {k for k, r in ids.items() if r["accepted_mainland"] == "True"}
    require(expected == actual, "mainland keys")
    references = set()
    pairs = []
    for key, r in certs.items():
        a, b = r["leg_a"], r["leg_b"]
        require(a != b and all(key in json.loads(ids[k]["certificate_ids"]) for k in [a, b]), "pair keys")
        references.update([a, b])
        labels = [ids[k]["identity_status"] for k in [a, b]]
        status = (
            "wrong" if "wrong" in labels else "confirmed" if labels == ["confirmed"] * 2 else "unresolved"
        )
        pairs.append(dict(case_id=key, leg_a=a, leg_b=b, status=status, reason=" / ".join(labels)))
    require(references | actual == ids.keys(), "inventory mismatch")

    def tally(values):
        c = Counter(values)
        require(set(c) <= {"confirmed", "wrong", "ambiguous", "unresolved"}, "unknown outcome")
        return dict(
            population=len(values),
            confirmed=c["confirmed"],
            wrong=c["wrong"],
            unresolved=c["unresolved"] + c["ambiguous"],
        )

    result = {"pairs": tally([p["status"] for p in pairs])}
    for group in ["mainland", "before", "after"]:
        result[group] = tally(
            [ids[k]["identity_status"] for k in actual if group == "mainland" or frame[k]["era"] == group]
        )
    return pairs, result


def assess(rows, ids, full):
    counts = []
    evidence = []
    for day in DAYS:
        rs = [r for r in rows if r["FlightDate"] == "2026-04-" + day[2:]]
        require(rs, "missing BTS date")
        c = Counter()
        for r in rs:
            if r["exclusion"] != "eligible":
                continue
            needed = {d[4:] for d in days(r)}
            require(needed == set(r["utc_days_required"].split(",")), "UTC window mismatch")
            if not needed <= full or r["both_endpoints"] != "True":
                continue
            reg = r["associated_registration"]
            old = r["tail"].endswith("AS") and reg == r["tail"][:-2] + "HA"
            same = r["tail"] == reg
            label = (
                "old" if old else "new" if same and reg.endswith("HA") else "control" if same else "exception"
            )
            c[label] += 1
            status = ids.get(r["leg_id"], {}).get("identity_status", "unassessed")
            if status == "confirmed":
                require(
                    json.loads(ids[r["leg_id"]]["competing_assignments"]) == [[reg, r["associated_icao"]]],
                    "changed identity",
                )
            evidence.append(
                dict(
                    leg_id=r["leg_id"],
                    day=int(day[2:]),
                    route=r["Origin"] + "-" + r["Dest"],
                    reported=r["tail"],
                    tracked=reg,
                    icao=r["associated_icao"],
                    label=label,
                    assignment=status,
                )
            )
        counts.append(
            dict(
                day=int(day[2:]),
                records=len(rs),
                reported_ha=sum(r["tail"].endswith("HA") for r in rs),
                **{k: c[k] for k in ["old", "new", "control", "exception"]},
            )
        )
    return counts, evidence


def compare_sql(path, counts):
    # Independent evaluation against the exported flight table, before proofs.
    with duckdb.connect() as db:
        rows = db.execute(
            """select right(FlightDate,2)::int, count(*), countif(ends_with(tail,'HA')),
            countif(ok and ends_with(tail,'AS') and replace(tail,'AS','HA')=associated_registration),
            countif(ok and ends_with(tail,'HA') and tail=associated_registration),
            countif(ok and not ends_with(tail,'HA') and tail=associated_registration)
            from (select *, exclusion='eligible' and both_endpoints='True'
            and utc_days_incomplete_or_missing is null as ok from read_csv(?,all_varchar=true))
            group by 1 order by 1""",
            [str(path)],
        ).fetchall()
    require(
        rows
        == [tuple(r[k] for k in ("day", "records", "reported_ha", "old", "new", "control")) for r in counts],
        "SQL disagreement",
    )


def signals(evidence, independent=False):
    rows = [r for r in evidence if not independent or r["assignment"] == "confirmed"]
    return {key + "_days": sorted({r["day"] for r in rows if r["label"] == key}) for key in ("old", "new")}


def repeat(evidence, start, end):
    before = {(r["tracked"], r["icao"]) for r in evidence if start <= r["day"] < 22 and r["label"] == "old"}
    after = {(r["tracked"], r["icao"]) for r in evidence if 22 <= r["day"] <= end and r["label"] == "new"}
    return sorted(before & after)


def run(data, out, supplement=None, adjudications=None):
    data, out = data.resolve(), out.resolve()
    require(
        not out.exists() and not out.is_relative_to(ROOT) and not data.is_relative_to(ROOT),
        "fresh private paths required",
    )
    baseline(data)
    base = data / "mainland-v1"
    if supplement:
        for k, r in plan(data).items():
            pin = supplement / "pins" / f"{k}.json"
            if not pin.exists():
                require(not (supplement / "raw" / k).exists(), "partial supplement")
                continue
            meta = supplement / "2026-03-10" / k / "release.json"
            receipt = supplement / "raw" / k / "receipt.json"
            files = [meta, receipt, supplement / "rescans" / f"{k}.json", supplement / "routes" / f"{k}.json"]
            require(
                load(pin) == {p.name + p.parent.name: filehash(p) for p in files} and load(meta) == r,
                "unverified supplement",
            )
        require({p.name for p in (supplement / "raw").iterdir()} <= set(plan(data)), "unexpected dates")
    out.mkdir(mode=0o700, parents=True)
    alaska_identity.run(data, out / "identity", adjudications)
    april = alaska_april.run(data, out / "april", supplement)
    require(
        not april["source"]["error_counts"]
        and april["source"]["sha256"] == load(base / "original/summary.json")["sources"]["2026-04"]["sha256"],
        "BTS conflict",
    )
    ids = unique(read(out / "identity/identities.csv"), "leg_id")
    pairs, g = groups(
        ids,
        unique(read(base / "challenge/certificates.csv"), "case_id"),
        unique(read(base / "review/review.csv"), "leg_id"),
    )
    table(out / "pairs.csv", pairs)
    full = set(april["utc_coverage"]["complete_days"])
    counts, ev = assess(read(out / "april/flights.csv"), ids, full)
    compare_sql(out / "april/flights.csv", counts)
    table(out / "days.csv", counts)
    table(out / "screened.csv", ev)
    results = {}
    for kind, independent in [("assignment", True), ("conditional", False)]:
        source = out / (kind + ".json")
        save(source, dict(groups=g, **signals(ev, independent)))
        results[kind] = alaska_proof.certify(source, out / kind)
    matched = repeat(ev, 1, 30)
    adjacent = repeat(ev, 21, 22)
    common_routes = sorted(
        {r["route"] for r in ev if r["label"] == "old" and r["day"] == 21}
        & {r["route"] for r in ev if r["label"] == "new" and r["day"] == 22}
    )
    registry = alaska_registry.run(data, out / "registry", identity=out / "identity/identities.csv")
    flights = read(out / "april/flights.csv")
    registry_days = model_screen(data, flights, out)
    fixed = {}
    for date in ("2026-04-21", "2026-04-22"):
        dest = out / ("fixed-" + date)
        totals = model_screen(data, flights, dest, fixed=date)
        require(len(totals) == 30, "missing sensitivity edition")
        save(
            dest / "dates.json",
            dict(
                groups=g,
                old_days=[int(r["date"][-2:]) for r in totals if r["other"] + r["missing"] > 0],
                new_days=[int(r["date"][-2:]) for r in totals if r["listed"] + r["blank"] == r["records"]],
            ),
        )
        proof = alaska_proof.certify(dest / "dates.json", dest / "bound")
        models = unique(read(dest / "models.csv"), "leg_id")
        flags = {k for k, r in models.items() if r["direct"] in {"other", "missing"}}
        screened_flags = [r for r in ev if r["leg_id"] in flags]
        matches = [r for r in screened_flags if models[r["leg_id"]]["alternative"] == r["tracked"]]
        fixed[date] = dict(
            days=totals,
            possible=proof["possible_transition_days"],
            distinct_flagged=len({models[k]["reported"] for k in flags}),
            screened_flags=len(screened_flags),
            matched_alternatives=len(matches),
            controls=sum(t["controls"] for t in totals),
            both_listed=sum(t["both_listed"] for t in totals),
        )

    summary = dict(
        registry_days=registry_days,
        fixed=fixed,
        registry_checked=len(registry["snapshots_checked"]),
        registry_dates=registry["dates"],
        unique_legs=len(ids),
        groups=g,
        days=counts,
        utc_complete=sorted(full & set(DAYS)),
        adjacent=adjacent,
        common_routes=common_routes,
        repeated=matched,
        independent_days=results["assignment"]["possible_transition_days"],
        conditional_days=results["conditional"]["possible_transition_days"],
        release="withheld",
    )
    save(out / "summary.json", summary)
    from scripts.alaska_report import render

    render(out, summary)
    baseline(data)
    save(
        out / "manifest.json",
        dict(
            inputs=filehash(base / "review/manifest.json"),
            files={str(p.relative_to(out)): filehash(p) for p in sorted(out.rglob("*")) if p.is_file()},
            code={
                str(p.relative_to(ROOT)): filehash(p) for p in sorted((ROOT / "scripts").glob("alaska_*.py"))
            },
        ),
    )
    return summary


if __name__ == "__main__":
    os.umask(0o077)
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("data", type=Path)
    parser.add_argument("out", type=Path)
    parser.add_argument("--supplement", type=Path)
    parser.add_argument("--adjudications", type=Path)
    print(json.dumps(run(**vars(parser.parse_args()))))
