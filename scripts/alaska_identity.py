"""Create a private, traceable inventory of conditional aircraft assignments.

Retained ADS-B associations and BTS records are not independent labels. Optional
--adjudications is a JSON list of curated claims, each with leg_id, registry and
operation. Both sources contain path (relative to DATA), sha256, url, family,
registration and icao. Registry also has valid_from and valid_through (ISO dates).
Operation has date, flight, origin, destination, and independent_of exactly
["adsb", "bts", "registry"]. Hashes validate files, not transcription or
independence; those remain explicit manual attestations requiring review.
"""

import argparse
import csv
import hashlib
import json
import os
from collections import Counter, defaultdict
from datetime import date
from pathlib import Path

from aviation.archive import ROOT


def sha256(path):
    h = hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def read_csv(path):
    with path.open(newline="", encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))


def unique(rows, key):
    result = {}
    for row in rows:
        value = row[key]
        if not value or value in result:
            raise ValueError(f"duplicate or empty {key}: {value}")
        result[value] = row
    return result


def encoded(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"))


def aircraft_key(registration, icao):
    return (registration or "").strip().upper(), (icao or "").strip().lower()


def family_key(source):
    return "".join(c for c in source["family"].casefold() if c.isalnum())


def adjudicate(data, leg, alternatives, links, flight, claims):
    """Evaluate manually transcribed claims; source content still needs human review."""
    if not claims:
        return "unresolved", "No independent adjudication submitted"
    records = [x["record"] for x in links] + ([flight] if flight else [])
    keys = {(r.get("FlightDate"), r.get("flight"), r.get("Origin"), r.get("Dest")) for r in records}
    if len(keys) != 1 or not all(next(iter(keys))):
        return "ambiguous", "Missing or conflicting flight keys"
    day, number, origin, dest = next(iter(keys))
    day = date.fromisoformat(day)
    registry, operations = [], []
    for claim in claims:
        if claim.get("leg_id") != leg:
            raise ValueError("adjudication leg mismatch")
        for source in (claim["registry"], claim["operation"]):
            path = (data / source["path"]).resolve()
            if not path.is_relative_to(data) or not source.get("url") or not source.get("family"):
                raise ValueError("invalid evidence source")
            if sha256(path) != source["sha256"]:
                raise ValueError("evidence hash mismatch")
        reg, op = claim["registry"], claim["operation"]
        if (
            reg["sha256"] == op["sha256"]
            or reg["url"] == op["url"]
            or family_key(reg)
            not in {"faa", "faaregistry", "registry", "federalaviationadministration", "truehour"}
            or not family_key(op)
            or family_key(reg) == family_key(op)
            or family_key(op).startswith(
                (
                    "adsb",
                    "bts",
                    "registry",
                    "faa",
                    "truehour",
                    "bureauoftransportationstatistics",
                    "federalaviationadministration",
                )
            )
            or op.get("independent_of") != ["adsb", "bts", "registry"]
        ):
            continue
        if (op.get("date"), op.get("flight"), op.get("origin"), op.get("destination")) != (
            day.isoformat(),
            number,
            origin,
            dest,
        ):
            continue
        if not date.fromisoformat(reg["valid_from"]) <= day <= date.fromisoformat(reg["valid_through"]):
            continue
        registry.append(aircraft_key(reg.get("registration"), reg.get("icao")))
        operations.append(aircraft_key(op.get("registration"), op.get("icao")))
    if not registry:
        return "unresolved", "No qualifying dated and independent evidence"
    observed = {aircraft_key(*item) for item in alternatives}
    proposed = set(registry) | set(operations)
    if len(proposed) == 1 and len(observed) == 1 and proposed != observed:
        claimed, actual = next(iter(proposed)), next(iter(observed))
        if all(claimed) and all(actual) and all(x != y for x, y in zip(claimed, actual, strict=True)):
            return "wrong", "Independent adjudication contradicts the retained assignment"
    if len(proposed) != 1 or len(observed) != 1 or proposed != observed or not all(next(iter(proposed))):
        return "ambiguous", "Conflicting registry, operation, or retained assignments"
    both = any(
        x["association"].get("origin") is True and x["association"].get("destination") is True for x in links
    )
    both |= flight.get("both_endpoints", "").lower() == "true"
    if not both:
        return "unresolved", "Both observed endpoints not established"
    return (
        "confirmed",
        "Dated registry and independently attested operational record agree; source transcription requires review",
    )


def run(data, out, adjudications=None):
    data, out = data.resolve(), out.resolve()
    if out.is_relative_to(ROOT.resolve()):
        raise ValueError("identity outputs must be outside the repository")
    paths = {
        "witnesses": data / "rotation-extended/evidence/witnesses.json",
        "sources": data / "rotation-extended/evidence/sources.json",
        "replay": data / "rotation-extended/replay/summary.json",
        "review": data / "mainland-v1/review/review.csv",
        "review_summary": data / "mainland-v1/review/summary.json",
        "flights": data / "mainland-v1/routes/flights.csv",
        "provider": data / "mainland-v1/provider/300.csv",
        "registry": data / "rotation-extended/registry/summary.json",
    }
    sources = json.loads(paths["sources"].read_text())
    if sha256(paths["witnesses"]) != sources["outputs"]["witnesses.json"]:
        raise ValueError("witness digest mismatch")
    witnesses = json.loads(paths["witnesses"].read_text())
    cases = unique([w["case"] for w in witnesses], "case_id")
    replay = json.loads(paths["replay"].read_text())
    if replay["status"] != "passed" or replay["pairs"] != len(witnesses):
        raise ValueError("witnesses do not match replay")
    if replay["input_sha256"]["witnesses.json"] != sha256(paths["witnesses"]):
        raise ValueError("replay witness digest mismatch")
    review = unique(read_csv(paths["review"]), "leg_id")
    flights = unique(read_csv(paths["flights"]), "leg_id")
    accepted = {k: v for k, v in review.items() if v["screen"] == "accepted"}
    expected = json.loads(paths["review_summary"].read_text())["gate"]["population"]
    if len(accepted) != expected or not accepted.keys() <= flights.keys():
        raise ValueError("accepted frame is incomplete")
    providers = defaultdict(list)
    for row in read_csv(paths["provider"]):
        providers[row["leg_id"]].append(row)
    assignments = defaultdict(list)
    for w in witnesses:
        case = w["case"]
        for side, name in (("a", "first"), ("b", "second")):
            hit, record = w[name], w[name + "_record"]
            if record["leg_id"] != case["leg_" + side]:
                raise ValueError("witness leg mismatch")
            assignments[record["leg_id"]].append(
                {
                    "case_id": case["case_id"],
                    "case": case,
                    "seconds": w.get("seconds"),
                    "side": side,
                    "association": hit,
                    "record": record,
                }
            )
    claims = defaultdict(list)
    if adjudications:
        paths["adjudications"] = adjudications.resolve()
        for claim in json.loads(adjudications.read_text()):
            claims[claim["leg_id"]].append(claim)
        if not claims.keys() <= (set(assignments) | set(accepted)):
            raise ValueError("adjudication outside inventory")
    rows = []
    for leg_id in sorted(set(assignments) | set(accepted)):
        links = assignments.get(leg_id, [])
        flight = flights.get(leg_id, {})
        alternatives = sorted(
            {
                aircraft_key(x["association"].get("registration", ""), x["association"].get("icao", ""))
                for x in links
            }
            | (
                {aircraft_key(flight.get("associated_registration", ""), flight.get("associated_icao", ""))}
                if flight.get("associated_icao")
                else set()
            )
            | {
                aircraft_key(p.get("registration", ""), p.get("icao", ""))
                for p in providers.get(leg_id, [])
                if p.get("icao")
            }
        )
        status, reason = adjudicate(data, leg_id, alternatives, links, flight, claims.get(leg_id, []))
        rows.append(
            {
                "leg_id": leg_id,
                "accepted_mainland": leg_id in accepted,
                "certificate_ids": encoded(sorted(x["case_id"] for x in links)),
                "certificate_assignments": encoded(links),
                "mainland_record": encoded(flight),
                "mainland_review": encoded(review.get(leg_id, {})),
                "provider_records": encoded(providers.get(leg_id, [])),
                "competing_assignments": encoded(alternatives),
                "conflicting_assignments": len(alternatives) > 1,
                "identity_status": status,
                "reason": reason,
                "adjudication_claims": encoded(claims.get(leg_id, [])),
            }
        )
    summary = {
        "certificate_cases": len(cases),
        "certificate_legs": sum(len(v) for v in assignments.values()),
        "unique_certificate_legs": len(assignments),
        "accepted_mainland": len(accepted),
        "unique_inventory_legs": len(rows),
        "confirmed": sum(r["identity_status"] == "confirmed" for r in rows),
        "conflicting_legs": sum(r["conflicting_assignments"] for r in rows),
        "status_counts": dict(Counter(r["identity_status"] for r in rows)),
        "input_sha256": {k: sha256(v) for k, v in paths.items()},
        "limitations": [
            "Retained associations are conditional and are not independent operational labels.",
            "A registry snapshot establishes only its stated date; temporal validity for a flight requires evidence.",
            "No assignment is confirmed without both dated registry evidence and independent flight-specific operational evidence.",
            "The replay checked selected members rather than every complete archive.",
            "Adjudications are curated assertions; source hashes do not validate transcription or independence.",
        ],
    }
    out.mkdir(parents=True, mode=0o700, exist_ok=False)
    with (out / "identities.csv").open("w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    (out / "summary.json").write_text(json.dumps(summary, indent=2) + "\n")
    return summary


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("data", type=Path)
    parser.add_argument("out", type=Path)
    parser.add_argument("--adjudications", type=Path)
    args = parser.parse_args()
    print(json.dumps(run(args.data, args.out, args.adjudications), indent=2))


if __name__ == "__main__":
    os.umask(0o077)
    main()
