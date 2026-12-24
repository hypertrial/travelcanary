"""Reconcile private mainland studies, retaining unresolved labels and source exclusions."""

import csv
import json
import os
import subprocess
import sys
from collections import Counter, defaultdict
from datetime import UTC, datetime, timedelta
from pathlib import Path

from aviation.adsb.source import address
from aviation.archive import ROOT, filehash
from scripts.mainland_bound import evaluate
from scripts.mainland_rescan import checked_rescan, frozen_protocol
from scripts.rotation_alaska import candidates, checked_hits, read


def load(p):
    return json.loads(p.read_bytes())


def require(test, message):
    if not test:
        raise ValueError(message)


def days(r):
    a = datetime.fromtimestamp(int(r["takeoff"]) - 300, UTC).date()
    b = datetime.fromtimestamp(int(r["landing"]) + 300, UTC).date()
    require(a <= b and (b - a).days < 3, "invalid window")
    return {(a + timedelta(days=i)).strftime("%Y%m%d") for i in range((b - a).days + 1)}


def independently_match(r, hits):
    eligible = [
        h
        for h in hits
        if (h["origin"] or h["destination"]) and h["calls"].get(f"ASA{int(r['flight'])}", 0) >= 2
    ]
    choices = {(h["icao"], h["tail"]) for h in eligible}
    if len(choices) != 1:
        return False
    ident, tail = choices.pop()
    try:
        if address(tail) != ident:
            return False
    except ValueError:
        return False
    require(r["associated_registration"] == tail and r["associated_icao"] == ident, "identity mismatch")
    status = (
        "same"
        if tail == r["tail"]
        else "suffix"
        if r["tail"].endswith("AS") and tail == r["tail"][:-2] + "HA"
        else "other"
    )
    require(r["status"] == status, "suffix mismatch")
    return all(any(h[side] for h in eligible) for side in ("origin", "destination"))


def totals(rows):
    counts = Counter(r["status"] for r in rows if r["screen"] == "accepted")
    n = len(rows)
    accepted = sum(counts.values())
    return dict(
        records=n,
        accepted=accepted,
        suffix=counts["suffix"],
        same=counts["same"],
        other=counts["other"],
        unresolved=n - accepted,
        conditional_suffix_range=[counts["suffix"], n - accepted + counts["suffix"]],
    )


def proof(out, summary):
    lines = ["import Lean", "namespace Reassessment"]
    for i, group in enumerate(summary["periods"].values()):
        n, a, s, m, o, u = map(group.get, ["records", "accepted", "suffix", "same", "other", "unresolved"])
        lines.append(
            f"theorem accounting{i} : {s}+{m}+{o}={a} ∧ {a}+{u}={n} ∧ ∀ x : Nat, x ≤ {u} → {s} ≤ {s}+x ∧ {s}+x ≤ {s + u} := by\n  refine ⟨by decide, by decide, ?_⟩\n  intro x hx\n  omega"
        )
    n = summary["gate"]["population"]
    upper = summary["gate"]["upper_wrong"]
    require(not summary["gate"]["eligible"], "independent labels required")
    lines.extend([f"theorem withheld : ¬ (0 < {n} ∧ 100 * {upper} < {n}) := by omega", "end Reassessment"])
    path = out / "Accounting.lean"
    path.write_text("\n".join(lines) + "\n")
    subprocess.run(["lean", str(path)], check=True)


def review_pins(base, out):
    """Bind the reconciliation to its source edition and generated evidence."""
    inputs = [base / "protocol.json"]
    for folder in ("routes", "rescans", "challenge", "original", "provider", "recurring", "sensitivity"):
        inputs.extend((base / folder).glob("*.json"))
        inputs.extend((base / folder).glob("*.csv"))
    return {
        "inputs": {str(p.relative_to(base)): filehash(p) for p in sorted(inputs)},
        "outputs": {
            name: filehash(out / name)
            for name in ("Accounting.lean", "summary.json", "review.csv", "routes.csv", "reassessment.csv")
        },
        "code": {
            name: filehash(ROOT / name)
            for name in (
                "scripts/mainland_release.py",
                "scripts/mainland_bound.py",
                "scripts/mainland_rescan.py",
                "scripts/mainland_routes.py",
                "scripts/mainland_original.py",
                "scripts/mainland_provider.py",
                "scripts/mainland_recurring.py",
                "scripts/mainland_sensitivity.py",
                "scripts/mainland_challenge.py",
                "scripts/rotation_alaska.py",
                "scripts/rotation_associate.py",
                "aviation/adsb/source.py",
                "proofs/mainland/MainlandBound.lean",
            )
        },
    }


def build(data, out):
    base = data / "mainland-v1"
    require(not out.exists() and not out.is_relative_to(ROOT), "fresh private output required")
    protocol = frozen_protocol(base)
    for key, pin in protocol["sha256"].items():
        require(filehash(data / key) == pin, key)
    raw = data / "rotation-extended/raw"
    routes = base / "routes"
    source = load(routes / "sources.json")
    require(source["code"] == filehash(ROOT / "scripts/mainland_routes.py"), "stale route analysis")
    full = set()
    for day in protocol["dates"]:
        receipt = raw / day / "receipt.json"
        rec = checked_rescan(base / "rescans" / f"{day}.json", day, load(receipt), filehash(receipt))
        if rec["complete"]:
            full.add("2026" + day)
    hits = defaultdict(list)
    for day, legs in candidates(read(routes / "legs.csv")).items():
        if not (raw / day).exists():
            continue
        path = routes / f"{day}.json"
        require(filehash(path) == source["days"][day]["candidates"], "changed match file")
        for h in checked_hits(raw / day, legs, path):
            hits[h["leg"]].append(h)
    rows = read(routes / "flights.csv")
    pop = read(routes / "population.csv")
    require(len(rows) == len(pop) == len({r["leg_id"] for r in rows}), "population")
    check = load(base / "original/summary.json")
    require(
        check["checked_rows"] == check["BTS_state_frame_rows"] == check["population_rows"] == len(rows),
        "BTS reconciliation",
    )
    require(check["population_sha256"] == filehash(routes / "population.csv"), "changed population")
    eligible = [{k: v for k, v in r.items() if k != "exclusion"} for r in pop if r["exclusion"] == "eligible"]
    require(eligible == read(routes / "legs.csv"), "candidate cohort")
    errors = load(base / "original/discrepancies.json")
    require(all(e["error"].startswith("clock:") for e in errors), "source mismatch")
    require(Counter(e["error"] for e in errors) == check["error_counts"], "incomplete exceptions")
    disputed = {e["leg_id"] for e in errors}
    for r, original in zip(rows, pop, strict=True):
        require(original == {k: r[k] for k in original}, "row mismatch")
        r["era"] = "before" if r["FlightDate"] < protocol["cutover"] else "after"
        if r["leg_id"] in disputed:
            r["screen"] = "source_clock_discrepancy"
            continue
        if r["exclusion"] != "eligible":
            r["screen"] = "excluded"
            continue
        both = independently_match(r, hits[r["leg_id"]])
        require(both == (r["both_endpoints"] == "True"), "endpoint mismatch")
        required = days(r)
        covered = required <= full and required <= {"2026" + k for k in r["available_days"].split(",")}
        r["screen"] = "coverage_gap" if not covered else "accepted" if both else "insufficient_or_ambiguous"
    discoveries = set(load(routes / "summary.json")["control_reproduction"]["reference_suffix_ids"])
    old = load(data / "rotation-extended/evidence/associations.json")
    selected = [r for r in rows if r["leg_id"] in discoveries]
    require(
        len(selected) == 24 and sum(r["both_endpoints"] == "True" for r in selected) == 14, "discovery count"
    )
    for r in selected:
        a = old[r["leg_id"]]
        require(
            r["status"] == "suffix"
            and a["icao"] == r["associated_icao"]
            and (a["origin"] and a["destination"]) == (r["both_endpoints"] == "True"),
            "changed discovery",
        )
    certificates = read(base / "challenge/certificates.csv")
    ids = {w["case"]["case_id"] for w in load(data / "rotation-extended/evidence/witnesses.json")}
    require(
        len(certificates) == len(ids) == 952 and ids == {r["case_id"] for r in certificates},
        "certificate coverage",
    )
    require(all(r["result"] == "passed_retained_evidence" for r in certificates), "witness replay")
    groups = defaultdict(list)
    for r in rows:
        groups[(r["Origin"], r["Dest"], r["era"])].append(r)
    periods = {era: totals([r for r in rows if r["era"] == era]) for era in ("before", "after")}
    gate = evaluate(
        [
            dict(population=g["accepted"], sampled=g["accepted"], wrong=0, unresolved=g["accepted"])
            for g in periods.values()
        ]
    )
    require(gate["upper_wrong"] == gate["population"], "unresolved census")
    summary = dict(
        periods=periods,
        gate=gate,
        discovery=totals(selected),
        complete_days=sorted(full),
        screens=Counter(r["screen"] for r in rows),
        certificates=len(ids),
        status="Withheld. No independent operational labels. All unreviewed assignments count adversely.",
    )
    out.mkdir(mode=0o700)

    def write(name, items):
        with (out / name).open("x", newline="") as f:
            w = csv.DictWriter(f, fieldnames=list(items[0]))
            w.writeheader()
            w.writerows(items)

    write(
        "review.csv",
        [
            dict(
                leg_id=r["leg_id"],
                era=r["era"],
                screen=r["screen"],
                review="unresolved",
                discovery=r["leg_id"] in discoveries,
            )
            for r in rows
        ],
    )
    write(
        "routes.csv",
        [dict(origin=k[0], destination=k[1], era=k[2], **totals(v)) for k, v in sorted(groups.items())],
    )
    write(
        "reassessment.csv",
        [
            dict(
                case_id=r["case_id"],
                prior="rotation-extended/evidence/witnesses.json",
                replay=r["result"],
                association="unresolved",
                reason="No independent assignment adjudication",
            )
            for r in certificates
        ],
    )
    proof(out, summary)
    (out / "summary.json").write_text(json.dumps(summary, indent=2))
    (out / "review-pins.json").write_text(json.dumps(review_pins(base, out), indent=2))
    print(json.dumps(summary))


if __name__ == "__main__":
    os.umask(0o077)
    build(*(Path(x).resolve() for x in sys.argv[1:]))
