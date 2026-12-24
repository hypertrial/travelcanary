"""Compare reported and observed registrations to dated third-party FAA extracts.

Snapshots are publisher-created derivatives, not FAA-issued certificates, and
neither snapshot-date records nor matching models establish flight identity.
"""

import argparse
import csv
import hashlib
import json
import os
import re
import shutil
import sqlite3
import urllib.request
from collections import Counter
from datetime import UTC, date, datetime
from pathlib import Path

from aviation.archive import ROOT


def digest(path):
    h = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def read_csv(path):
    with path.open(newline="", encoding="utf-8-sig") as stream:
        return list(csv.DictReader(stream))


def releases(directory):
    result = {}
    for path in sorted(directory.glob("faa[0-9]*.json")):
        for release in json.loads(path.read_text()):
            match = re.fullmatch(r"data-(\d{4}-\d{2}-\d{2})", release.get("tag_name", ""))
            if not match:
                continue
            day = match.group(1)
            date.fromisoformat(day)
            assets = [x for x in release.get("assets", []) if x.get("name") == "aircraft.db"]
            if len(assets) != 1:
                continue
            asset = assets[0]
            if not re.fullmatch(r"sha256:[0-9a-f]{64}", asset.get("digest") or ""):
                continue
            if release.get("draft") or asset.get("state") != "uploaded":
                continue
            expected = f"https://github.com/FliteAxis/TrueHour/releases/download/data-{day}/aircraft.db"
            if asset.get("browser_download_url") != expected:
                raise ValueError(f"unexpected asset URL for {day}")
            entry = {
                "date": day,
                "tag": release["tag_name"],
                "release_url": release["html_url"],
                "published_at": release["published_at"],
                "immutable": release.get("immutable"),
                "url": expected,
                "sha256": asset["digest"][7:],
                "size": asset["size"],
                "metadata_file": path.name,
                "metadata_sha256": digest(path),
            }
            if day in result and result[day] != entry:
                raise ValueError(f"duplicate release {day}")
            result[day] = entry
    return result


def verified(path, release):
    return path.is_file() and path.stat().st_size == release["size"] and digest(path) == release["sha256"]


def acquire(path, release):
    if path.exists():
        if not verified(path, release):
            raise ValueError(f"changed local snapshot: {path}")
        return
    if shutil.disk_usage(path.parent).free < release["size"] + 1024**3:
        raise RuntimeError("insufficient free space for snapshot and 1 GiB reserve")
    temp = path.with_suffix(".db.part")
    if temp.exists():
        raise FileExistsError(f"partial snapshot exists: {temp}")
    with temp.open("xb") as dest:
        try:
            request = urllib.request.Request(release["url"], headers={"User-Agent": "TravelCanary-research"})
            with urllib.request.urlopen(request, timeout=120) as source:
                remaining = release["size"]
                while True:
                    chunk = source.read(min(1024 * 1024, remaining + 1))
                    if not chunk:
                        break
                    if len(chunk) > remaining:
                        raise ValueError(f"download exceeds published size: {release['date']}")
                    dest.write(chunk)
                    remaining -= len(chunk)
            dest.flush()
            if not verified(temp, release):
                raise ValueError(f"download hash or size mismatch: {release['date']}")
            temp.rename(path)
        except BaseException:
            temp.unlink(missing_ok=True)
            raise


def check_schema(db):
    required = {
        "master": {"n_number", "year_mfr", "mfr_mdl_code"},
        "acftref": {"code", "mfr", "model", "series"},
        "metadata": {"key", "value"},
    }
    for table, fields in required.items():
        objects = db.execute("SELECT type FROM sqlite_master WHERE name = ?", (table,)).fetchall()
        if objects != [("table",)]:
            raise ValueError(f"missing or unsafe registry table: {table}")
        columns = {row[1] for row in db.execute(f'PRAGMA table_info("{table}")')}
        if not fields <= columns:
            raise ValueError(f"unsupported registry schema: {table}")


def snapshot_metadata(db, day):
    db.execute("PRAGMA trusted_schema=OFF")
    check_schema(db)
    metadata_rows = db.execute("SELECT key,value FROM metadata").fetchall()
    metadata = dict(metadata_rows)
    if len(metadata) != len(metadata_rows) or any(
        not isinstance(k, str) or not isinstance(v, str) for k, v in metadata_rows
    ):
        raise ValueError(f"invalid snapshot metadata: {day}")
    try:
        updated = datetime.fromisoformat(metadata["last_updated"])
        if updated.tzinfo is None or updated.astimezone(UTC).date().isoformat() != day:
            raise ValueError("date or timezone mismatch")
    except (KeyError, TypeError, ValueError) as exc:
        raise ValueError(f"invalid snapshot metadata date: {day}") from exc
    return metadata


def get_record(db, registration):
    if not registration or not re.fullmatch(r"N[A-Z0-9]{1,5}", registration):
        return None
    columns = {r[1].lower() for r in db.execute("PRAGMA table_info(master)")}
    serial = 'm."serial_number"' if "serial_number" in columns else "NULL"
    icao = 'm."mode_s_code_hex"' if "mode_s_code_hex" in columns else "NULL"
    rows = db.execute(
        f"SELECT m.n_number, m.year_mfr, m.mfr_mdl_code, a.mfr, a.model, a.series, {serial}, {icao} "
        "FROM master AS m LEFT JOIN acftref AS a ON m.mfr_mdl_code = a.code "
        "WHERE m.n_number = ?",
        (registration[1:],),
    ).fetchall()
    if len(rows) > 1:
        raise ValueError(f"duplicate registry entry {registration}")
    if not rows:
        return None
    r = rows[0]
    return {
        "registration": "N" + r[0],
        "year": r[1],
        "model_code": r[2],
        "manufacturer": r[3],
        "model": r[4],
        "series": r[5],
        "serial": r[6],
        "icao": r[7].lower() if r[7] else None,
    }


def run(data, out, fetch=False, identity=None):
    data, out = data.resolve(), out.resolve()
    if out.is_relative_to(ROOT.resolve()):
        raise ValueError("private output required")
    if out.exists():
        raise FileExistsError(f"output already exists: {out}")
    sources = data / "alaska-v2/sources"
    identity = identity.resolve() if identity else data / "alaska-v2/identity/identities.csv"
    legs = read_csv(identity)
    if len({x["leg_id"] for x in legs}) != len(legs):
        raise ValueError("duplicate leg ID")
    by_day = {}
    for leg in legs:
        associations = json.loads(leg["certificate_assignments"])
        records = [x["record"] for x in associations] or [json.loads(leg["mainland_record"])]
        dates = {r.get("FlightDate") for r in records}
        if len(dates) != 1 or not next(iter(dates)):
            raise ValueError(f"inconsistent flight date: {leg['leg_id']}")
        day = next(iter(dates))
        date.fromisoformat(day)
        by_day.setdefault(day, []).append((leg, records, associations))
    available = releases(sources)
    provenance, results, failures = {}, [], {}
    for day, group in sorted(by_day.items(), key=lambda item: (not item[0].startswith("2026-04-"), item[0])):
        release = available.get(day)
        path = sources / f"aircraft-{day}.db"
        if fetch and release:
            print(f"fetching {day}", flush=True)
            try:
                acquire(path, release)
            except (OSError, ValueError, RuntimeError) as exc:
                failures[day] = str(exc)
        db = None
        snapshot_status = "missing"
        if path.exists():
            if path.is_symlink() or not release or not verified(path, release):
                raise ValueError(f"unverified snapshot: {day}")
            db = sqlite3.connect(path.as_uri() + "?mode=ro&immutable=1", uri=True)
            try:
                metadata = snapshot_metadata(db, day)
            except Exception:
                db.close()
                raise
            count = db.execute("SELECT count(*) FROM master").fetchone()[0]
            snapshot_status = "incomplete" if count < 250_000 else "available"
            provenance[day] = {
                **release,
                "local_file": path.name,
                "database_metadata": metadata,
                "master_records": count,
                "snapshot_status": snapshot_status,
            }
        for leg, records, associations in group:
            reported = sorted({r.get("tail", "").upper() for r in records if r.get("tail")})
            mainland = json.loads(leg["mainland_record"])
            observed = sorted(
                {
                    x["association"].get("registration", "").upper()
                    for x in associations
                    if x["association"].get("registration")
                }
                | (
                    {mainland.get("associated_registration", "").upper()}
                    if mainland.get("associated_registration")
                    else set()
                )
            )
            providers = json.loads(leg["provider_records"])
            observed = sorted(
                set(observed)
                | {p.get("registration", "").upper() for p in providers if p.get("registration")}
            )
            observed_addresses = sorted(
                {
                    x["association"].get("icao", "").lower()
                    for x in associations
                    if x["association"].get("icao")
                }
                | {p.get("icao", "").lower() for p in providers if p.get("icao")}
                | (
                    {mainland.get("associated_icao", "").lower()}
                    if mainland.get("associated_icao")
                    else set()
                )
            )
            records_by_reg = {r: get_record(db, r) for r in sorted(set(reported + observed))} if db else {}
            model_comparisons = []
            for reported_reg in reported:
                for observed_reg in observed:
                    left, right = records_by_reg.get(reported_reg), records_by_reg.get(observed_reg)
                    if (
                        not left
                        or not right
                        or not all(
                            (
                                left.get("manufacturer"),
                                left.get("model"),
                                right.get("manufacturer"),
                                right.get("model"),
                            )
                        )
                    ):
                        model = "unavailable"
                    else:
                        model = (
                            "same"
                            if (left["manufacturer"], left["model"])
                            == (right["manufacturer"], right["model"])
                            else "different"
                        )
                    serial_comparison = "unavailable"
                    if (
                        left
                        and right
                        and left.get("serial")
                        and right.get("serial")
                        and left.get("manufacturer")
                        and right.get("manufacturer")
                    ):
                        serial_comparison = (
                            "same"
                            if (left["manufacturer"], left["serial"])
                            == (right["manufacturer"], right["serial"])
                            else "different"
                        )
                    model_comparisons.append(
                        {
                            "reported": reported_reg,
                            "observed": observed_reg,
                            "manufacturer_model": model,
                            "serial": serial_comparison,
                        }
                    )
            reg_addresses = {}
            for observed_reg in observed:
                addresses = {
                    x["association"].get("icao", "").lower()
                    for x in associations
                    if x["association"].get("registration", "").upper() == observed_reg
                    and x["association"].get("icao")
                }
                addresses |= {
                    p.get("icao", "").lower()
                    for p in providers
                    if p.get("registration", "").upper() == observed_reg and p.get("icao")
                }
                if mainland.get("associated_registration", "").upper() == observed_reg and mainland.get(
                    "associated_icao"
                ):
                    addresses.add(mainland["associated_icao"].lower())
                entry = records_by_reg.get(observed_reg)
                expected_icao = entry.get("icao") if entry else None
                reg_addresses[observed_reg] = {
                    "observed": sorted(addresses),
                    "registry": expected_icao,
                    "comparison": (
                        "unavailable"
                        if not expected_icao or not addresses
                        else "same"
                        if addresses == {expected_icao}
                        else "different"
                    ),
                }
            results.append(
                {
                    "leg_id": leg["leg_id"],
                    "flight_date": day,
                    "snapshot_status": snapshot_status,
                    "reported_registrations": json.dumps(reported),
                    "observed_registrations": json.dumps(observed),
                    "registry_records": json.dumps(records_by_reg, sort_keys=True),
                    "registry_comparisons": json.dumps(model_comparisons, sort_keys=True),
                    "observed_icao": json.dumps(observed_addresses),
                    "address_comparisons": json.dumps(reg_addresses, sort_keys=True),
                    "certificate_ids": leg["certificate_ids"],
                    "accepted_mainland": leg["accepted_mainland"],
                }
            )
        if db:
            db.close()
    summary = {
        "legs": len(results),
        "dates": len(by_day),
        "snapshots_checked": sorted(provenance),
        "legs_by_snapshot_status": dict(Counter(x["snapshot_status"] for x in results)),
        "dates_missing": sorted(set(by_day) - provenance.keys()),
        "dates_without_release_metadata": sorted(set(by_day) - available.keys()),
        "incomplete_dates": sorted(
            day for day, item in provenance.items() if item["snapshot_status"] == "incomplete"
        ),
        "identity_sha256": digest(identity),
        "download_failures": failures,
        "snapshots": provenance,
        "limitations": [
            "This is a third-party derivative of FAA data; release dates and digests attest publisher metadata, not FAA provenance or flight-date validity.",
            "Serial and Mode S comparisons are unavailable when absent from the publisher database. Manufacturer and model do not prove aircraft identity.",
            "A registry record does not establish which aircraft operated a flight.",
            "Snapshots with fewer than 250,000 master records are marked incomplete; a missing registration is not evidence of absence.",
        ],
    }
    out.mkdir(parents=True, mode=0o700, exist_ok=False)
    with (out / "comparisons.csv").open("w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(results[0]))
        writer.writeheader()
        writer.writerows(results)
    (out / "summary.json").write_text(json.dumps(summary, indent=2) + "\n")
    return summary


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("data", type=Path)
    parser.add_argument("out", type=Path)
    parser.add_argument("--fetch", action="store_true")
    parser.add_argument("--identity", type=Path)
    args = parser.parse_args()
    print(json.dumps(run(args.data, args.out, args.fetch, args.identity), indent=2))


if __name__ == "__main__":
    os.umask(0o077)
    main()
