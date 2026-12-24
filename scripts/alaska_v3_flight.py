"""Prepare a blinded private search queue and evaluate optional reviewed claims."""

import csv
import hashlib
import json
from collections import Counter, defaultdict
from pathlib import Path

from aviation.archive import ROOT
from scripts.alaska_identity import adjudicate
from scripts.mainland_release import days
from scripts.mainland_rescan import checked_rescan, frozen_protocol


def digest(path):
    h = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def read_rows(path):
    with path.open(newline="", encoding="utf-8-sig") as stream:
        rows = list(csv.DictReader(stream))
    result = {}
    for row in rows:
        leg = row["leg_id"]
        if not leg or leg in result:
            raise ValueError(f"duplicate or empty leg_id in {path}: {leg}")
        result[leg] = row
    return result


def complete_coverage(flight):
    try:
        if int(flight["takeoff"]) >= int(flight["landing"]):
            return False
        needed = {day[4:] for day in days(flight)}
        return (
            flight["exclusion"] == "eligible"
            and flight["both_endpoints"] == "True"
            and set(flight["utc_days_required"].split(",")) == needed
            and needed <= set(flight["utc_days_available"].split(","))
            and not flight["utc_days_incomplete_or_missing"]
        )
    except (KeyError, ValueError, OverflowError, OSError):
        return False


def mainland_coverage(data, manifest, leg, main, provenance, tables=None):
    """Check the locked review, flight, rescan and receipt chain for this leg."""
    base = data / "mainland-v1"
    try:
        review_manifest = base / "review/manifest.json"
        if digest(review_manifest) != manifest["inputs"]:
            raise ValueError("mainland review manifest mismatch")
        provenance["mainland-v1/review/manifest.json"] = digest(review_manifest)
        pins = json.loads(review_manifest.read_text())["files"]

        def pinned(name):
            path = base / name
            if digest(path) != pins[name]:
                raise ValueError(f"mainland evidence mismatch: {name}")
            provenance[str(path.relative_to(data))] = pins[name]
            return path

        # Share only verified tables within one adjudication run. The integrated
        # runner checks the full baseline again before writing its manifest.
        if tables is None:
            tables = {}
        for name in ("review/review.csv", "routes/flights.csv"):
            if name not in tables:
                tables[name] = read_rows(pinned(name))
        review = tables["review/review.csv"]
        flights = tables["routes/flights.csv"]
        pinned("protocol.json")
        protocol = frozen_protocol(base)
        row = flights.get(leg, {})
        if review.get(leg, {}).get("screen") != "accepted" or row != main:
            return False
        if int(row["takeoff"]) >= int(row["landing"]):
            return False
        required_days = days(row)
        if (
            row["exclusion"] != "eligible"
            or row["both_endpoints"] != "True"
            or not {day[4:] for day in required_days} <= set(row["available_days"].split(","))
        ):
            return False
        for full_day in required_days:
            day = full_day[4:]
            if not full_day.startswith("2026") or day not in protocol["dates"]:
                return False
            receipt_name = f"rotation-extended/raw/{day}/receipt.json"
            receipt = data / receipt_name
            if digest(receipt) != protocol["sha256"][receipt_name]:
                raise ValueError(f"receipt mismatch: {day}")
            provenance[receipt_name] = protocol["sha256"][receipt_name]
            result = checked_rescan(
                pinned(f"rescans/{day}.json"), day, json.loads(receipt.read_text()), digest(receipt)
            )
            if not result["complete"]:
                return False
        return True
    except (FileNotFoundError, KeyError, TypeError, ValueError, OverflowError, OSError):
        return False


def run(data: Path, out: Path, adjudications: Path | None = None):
    if not data.is_absolute() or not out.is_absolute():
        raise ValueError("data and output must be absolute paths")
    data, out = data.resolve(), out.resolve()
    if out.is_relative_to(ROOT.resolve()) or out == data:
        raise ValueError("output must be private and separate from the data root")
    base = data / "alaska-v2/review-01"
    paths = ["identity/identities.csv", "april/flights.csv", "fixed-2026-04-21/models.csv", "summary.json"]
    protocol = json.loads((data / "alaska-v3/protocol.json").read_text())
    if digest(base / "manifest.json") != protocol["review_sha256"]:
        raise ValueError("baseline manifest does not match locked protocol")
    manifest = json.loads((base / "manifest.json").read_text())
    hashes = {}
    for name in paths:
        hashes[name] = digest(base / name)
        if hashes[name] != manifest["files"][name]:
            raise ValueError(f"baseline digest mismatch: {name}")
    identities = read_rows(base / paths[0])
    flights = read_rows(base / paths[1])
    models = read_rows(base / paths[2])
    baseline = json.loads((base / paths[3]).read_text())
    if len(identities) != baseline["unique_legs"]:
        raise ValueError("incomplete identity inventory")
    adjacent = {tuple(x) for x in baseline["adjacent"]}
    dual = {key for key, row in models.items() if row["both_listed"] == "True"}
    if len(dual) != baseline["fixed"]["2026-04-21"]["both_listed"] or not dual <= flights.keys():
        raise ValueError("incomplete dual-candidate inventory")
    claims = defaultdict(list)
    if adjudications is not None:
        adjudications = adjudications.resolve()
        if not adjudications.is_relative_to(data):
            raise ValueError("adjudications must be in the private data root")
        claims_bytes = adjudications.read_bytes()
        for claim in json.loads(claims_bytes):
            if claim["leg_id"] not in identities.keys() | dual:
                raise ValueError("adjudication outside inventory")
            reviews = claim.get("reviews", [])
            if (
                len(reviews) != 2
                or any(
                    not isinstance(r.get("reviewer"), str)
                    or not r["reviewer"].strip()
                    or r.get("attests_independent_review") is not True
                    or r.get("attests_source_transcription_and_independence") is not True
                    for r in reviews
                )
                or reviews[0]["reviewer"].strip().casefold() == reviews[1]["reviewer"].strip().casefold()
            ):
                raise ValueError("two distinct independent source reviews required")
            claims[claim["leg_id"]].append(claim)
    provenance = {}
    tables = {}
    rows = []
    for leg in sorted(identities.keys() | dual):
        identity = identities.get(leg, {})
        flight = flights.get(leg, {})
        links = json.loads(identity.get("certificate_assignments", "[]"))
        records = [item["record"] for item in links]
        main = json.loads(identity.get("mainland_record", "{}"))
        if main:
            records.append(main)
        if flight:
            records.append(flight)
        keys = {tuple(r.get(k, "") for k in ("FlightDate", "flight", "Origin", "Dest")) for r in records}
        key = next(iter(keys)) if len(keys) == 1 else ("", "", "", "")
        alternatives = json.loads(identity.get("competing_assignments", "[]"))
        observed = {tuple(x) for x in alternatives}
        for record in (main, flight):
            if record.get("associated_registration") and record.get("associated_icao"):
                observed.add(
                    (
                        record["associated_registration"].strip().upper(),
                        record["associated_icao"].strip().lower(),
                    )
                )
        is_adjacent = bool(adjacent.intersection(tuple(x) for x in alternatives)) and key[0] in (
            "2026-04-21",
            "2026-04-22",
        )
        priority = "adjacent_identity" if is_adjacent else "dual_candidate" if leg in dual else "remaining"
        gaps = ["independent_dated_identity", "independent_operational_record", "two_independent_reviews"]
        if not all(key):
            gaps.append("missing_or_conflicting_flight_key")
        status = "unresolved"
        if claims.get(leg):
            selected = (
                flight
                if complete_coverage(flight)
                else main
                if mainland_coverage(data, manifest, leg, main, provenance, tables)
                else {}
            )
            if not selected or not all(key):
                gaps.append("complete_utc_coverage_not_established")
            else:
                status, reason = adjudicate(data, leg, sorted(observed), links, selected, claims[leg])
                if status in {"confirmed", "wrong"}:
                    gaps = []
                else:
                    gaps.append(reason)
        rows.append(
            {
                "leg_id": leg,
                "status": status,
                "priority": priority,
                "flight_date": key[0],
                "flight": key[1],
                "origin": key[2],
                "destination": key[3],
                "baseline_identity": "yes" if identity else "no",
                "source_lineage": "baseline identity and/or April fixed registry screen; ADS-B and BTS are not independent operational evidence",
                "gaps": ";".join(gaps),
            }
        )
    rows.sort(
        key=lambda r: (
            {"adjacent_identity": 0, "dual_candidate": 1, "remaining": 2}[r["priority"]],
            r["leg_id"],
        )
    )
    summary = {
        "inventory_legs": len(identities),
        "additional_priority_legs": len(rows) - len(identities),
        "rows": len(rows),
        "priority_counts": dict(Counter(r["priority"] for r in rows)),
        "dual_candidate_legs": len(dual),
        "adjacent_identities": len(adjacent),
        "status_counts": dict(Counter(r["status"] for r in rows)),
        "adjudications_sha256": hashlib.sha256(claims_bytes).hexdigest() if adjudications else None,
        "baseline_sha256": hashes,
        "adjudication_inputs_sha256": provenance,
        "manifest_sha256": digest(base / "manifest.json"),
        "search_status": "Queue coverage does not imply completed searches. See source receipts and individual adjudication outcomes.",
        "confirmation_gate": "dated registry and independent operational evidence, both endpoints, complete UTC windows, unique identity and independent double review required",
        "release": "withheld",
    }
    out.mkdir(mode=0o700, parents=True, exist_ok=False)
    with (out / "rows.csv").open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]) if rows else ["leg_id", "status"])
        writer.writeheader()
        writer.writerows(rows)
    (out / "summary.json").write_text(json.dumps(summary, indent=2, sort_keys=True) + "\n")
    (out / "records-request-draft.txt").write_text(
        "UNSENT DRAFTS — no outreach authorized. No passenger information requested.\n\n"
        "HDOT airport operations: For selected date, flight and route, are aircraft movement records retained with registration, source system, timestamps, retention and access terms?\n\n"
        "Carrier dispatch: For selected date, flight and route, are dispatch or aircraft assignment records retained with registration, source system, timestamps, retention and access terms?\n\n"
        "BTS submission history: Are original submissions, revisions and field-level history retained for selected carrier, month and flight records? Please describe access, dates and originating systems.\n"
    )
    return summary
