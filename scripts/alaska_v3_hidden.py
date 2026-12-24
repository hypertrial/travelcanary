"""Private exploratory mainland manufacturer and matched-control screen."""

import csv
import json
import sqlite3
from collections import Counter, defaultdict
from contextlib import closing
from datetime import date
from pathlib import Path

from aviation.archive import ROOT, filehash
from scripts.alaska_models import compare
from scripts.alaska_registry import releases, snapshot_metadata, verified


def read(path):
    with path.open(newline="", encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))


def write(path, rows, fields):
    with path.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        w.writerows(rows)


def screen(data, snapshot, flights, editions):
    path = data / "alaska-v2/sources" / f"aircraft-{snapshot}.db"
    if not path.exists():
        return {}, {"status": "missing"}
    release = editions.get(snapshot)
    if path.is_symlink() or not release or not verified(path, release):
        raise ValueError(f"unverified snapshot: {snapshot}")
    with closing(sqlite3.connect(path.as_uri() + "?mode=ro&immutable=1", uri=True)) as db:
        metadata = snapshot_metadata(db, snapshot)
        count = db.execute("select count(*) from master").fetchone()[0]
        provenance = {
            "status": "available" if count >= 250_000 else "incomplete",
            "sha256": release["sha256"],
            "rows": count,
            "updated": metadata["last_updated"],
        }
        if count < 250_000:
            return {}, provenance
        cache = {}
        for row in flights:
            tail = row["tail"]
            if tail not in cache:
                cache[tail] = compare(db, row)
        return {
            r["leg_id"]: {**cache[r["tail"]], "leg_id": r["leg_id"], "date": r["FlightDate"]} for r in flights
        }, provenance


def category(row):
    if row["dual"]:
        return "dual"
    if row["reported"].endswith("HA"):
        return "HA"
    if row["fixed21_restored"]:
        return "mismatch-proxy"
    if row["reported"].endswith("AS") and row["fixed21_direct"] == "listed":
        return "AS-only"
    return "other"


def match_controls(rows, april_only=True):
    """Match with replacement on directed route and era, same date then nearest date.

    Stable leg_id ordering breaks ties. Unmatched candidates are explicitly retained.
    """
    pools = defaultdict(list)
    for r in rows:
        if r["exclusion"] == "eligible" and r["category"] in ("AS-only", "HA", "mismatch-proxy"):
            pools[(r["route"], r["period"], r["category"])].append(r)
    ledger = []
    for candidate in (r for r in rows if r["dual"] and (not april_only or r["date"].startswith("2026-04"))):
        for group in ("AS-only", "HA", "mismatch-proxy"):
            options = pools[(candidate["route"], candidate["period"], group)]
            day = date.fromisoformat(candidate["date"])
            chosen = min(
                options,
                key=lambda r: (abs((date.fromisoformat(r["date"]) - day).days), r["date"], r["leg_id"]),
                default=None,
            )
            ledger.append(
                {
                    "candidate_leg_id": candidate["leg_id"],
                    "group": group,
                    "control_leg_id": chosen["leg_id"] if chosen else "",
                    "candidate_date": candidate["date"],
                    "control_date": chosen["date"] if chosen else "",
                    "route": candidate["route"],
                    "period": candidate["period"],
                    "distance_days": abs((date.fromisoformat(chosen["date"]) - day).days) if chosen else "",
                    "match": ("same_day" if chosen["date"] == candidate["date"] else "nearest_day")
                    if chosen
                    else "unmatched",
                }
            )
    return ledger


def tracking_evidence(rows, population, flights, reviews, baseline_summary):
    """Summarize retained strict tracking associations, never independent identity."""

    def unique(items):
        result = {r["leg_id"]: r for r in items}
        if len(result) != len(items):
            raise ValueError("duplicate tracking input leg")
        return result

    pop, tracking, review = map(unique, (population, flights, reviews))
    if set(pop) != set(tracking) or set(pop) != set(review) or set(pop) != {r["leg_id"] for r in rows}:
        raise ValueError("tracking frame keys disagree")
    evidence = []
    for r in rows:
        key = r["leg_id"]
        flight, assessment = tracking[key], review[key]
        if any(flight.get(k) != v for k, v in pop[key].items()) or assessment["era"] != r["period"]:
            raise ValueError(f"tracking frame disagreement: {key}")
        accepted = assessment["screen"] == "accepted"
        observed = flight["associated_registration"]
        if accepted and (
            flight["exclusion"] != "eligible"
            or flight["both_endpoints"] != "True"
            or not observed
            or not flight["associated_icao"]
        ):
            raise ValueError(f"invalid accepted association: {key}")
        if not accepted:
            transformation = "unresolved"
        elif observed == r["reported"]:
            transformation = "same"
        elif r["reported"].endswith("AS") and observed == r["reported"][:-2] + "HA":
            transformation = "AS-to-HA"
        else:
            transformation = "other"
        evidence.append(
            dict(
                leg_id=key,
                date=r["date"],
                route=r["route"],
                period=r["period"],
                dual=r["dual"],
                review_screen=assessment["screen"],
                association_screen="accepted" if accepted else "unresolved",
                transformation=transformation,
                reported=r["reported"],
                associated_registration=observed,
                associated_icao=flight["associated_icao"],
                source_status=flight["status"],
                both_endpoints=flight["both_endpoints"],
                available_days=flight["available_days"],
            )
        )
    summaries = {}
    for period in ("before", "after"):
        group = [r for r in evidence if r["period"] == period]
        accepted = [r for r in group if r["association_screen"] == "accepted"]
        counts = Counter(r["transformation"] for r in accepted)
        expected = baseline_summary["periods"][period]
        if (len(group), len(accepted), counts["AS-to-HA"], counts["same"], counts["other"]) != (
            expected["records"],
            expected["accepted"],
            expected["suffix"],
            expected["same"],
            expected["other"],
        ):
            raise ValueError(f"retained tracking baseline disagreement: {period}")
        dual = [r for r in group if r["dual"]]
        summaries[period] = {
            "all_transformations": dict(Counter(r["transformation"] for r in group)),
            "dual_candidates": len(dual),
            "dual_association_screen": dict(Counter(r["association_screen"] for r in dual)),
            "dual_transformations": dict(Counter(r["transformation"] for r in dual)),
            "dual_review_screens": dict(Counter(r["review_screen"] for r in dual)),
        }
    return evidence, summaries


def reviewed_editions(base, sources):
    """Bind the registry dates to the two source ledgers in the checked baseline."""
    inventory = json.loads((base / "registry/summary.json").read_text())["snapshots"]
    april = json.loads((base / "model-sources.json").read_text())
    available = releases(sources)
    result = {}
    for ledger in (inventory, april):
        for day, entry in ledger.items():
            current = available.get(day)
            if not current or any(
                current[field] != entry[field]
                for field in ("date", "sha256", "size", "url", "metadata_sha256")
            ):
                raise ValueError(f"registry edition differs from reviewed source: {day}")
            if not (sources / f"aircraft-{day}.db").is_file():
                raise ValueError(f"missing reviewed registry snapshot: {day}")
            result[day] = current
    return result


def run(data: Path, out: Path):
    if not data.is_absolute() or not out.is_absolute():
        raise ValueError("absolute paths required")
    data, out = data.resolve(), out.resolve()
    if data.is_relative_to(ROOT.resolve()) or out.is_relative_to(ROOT.resolve()):
        raise ValueError("private data and output required")
    if out.exists():
        raise FileExistsError(out)
    base = data / "alaska-v2/review-01"
    flights = read(data / "mainland-v1/routes/population.csv")
    original = json.loads((data / "mainland-v1/original/summary.json").read_text())
    if len(flights) != original["population_rows"] or len({r["leg_id"] for r in flights}) != len(flights):
        raise ValueError("frame size or keys disagree with baseline")
    if any(not ("2026-01-01" <= r["FlightDate"] <= "2026-10-31") for r in flights):
        raise ValueError("frame outside January–October")
    editions = reviewed_editions(base, data / "alaska-v2/sources")
    fixed21, p21 = screen(data, "2026-04-21", flights, editions)
    fixed22, p22 = screen(data, "2026-04-22", flights, editions)
    if not fixed21 or not fixed22:
        raise ValueError("fixed snapshots unavailable or incomplete")
    by_day = defaultdict(list)
    for r in flights:
        by_day[r["FlightDate"]].append(r)
    daily, provenance = {}, {}
    for day, group in sorted(by_day.items()):
        if day not in editions:
            provenance[day] = {"status": "missing"}
            continue
        found, info = screen(data, day, group, editions)
        if info["status"] == "missing":
            raise ValueError(f"missing reviewed registry snapshot: {day}")
        daily.update(found)
        provenance[day] = info
    screened = {r["leg_id"]: r for r in read(base / "screened.csv")}
    baseline = {r["leg_id"]: r for r in read(base / "fixed-2026-04-21/models.csv")}
    rows = []
    for r in flights:
        key, day = r["leg_id"], r["FlightDate"]
        a, b, d = fixed21[key], fixed22[key], daily.get(key)
        row = dict(
            leg_id=key,
            date=day,
            route=r["Origin"] + "-" + r["Dest"],
            reported=r["tail"],
            exclusion=r["exclusion"],
            period="before" if day < "2026-04-22" else "after",
            dual=a["both_listed"],
            fixed21_direct=a["direct"],
            fixed21_alternate=a["alternate"],
            fixed21_restored=a["restored"],
            fixed22_direct=b["direct"],
            fixed22_alternate=b["alternate"],
            fixed22_dual=b["both_listed"],
            daily_status=provenance[day]["status"],
            daily_direct=d["direct"] if d else "",
            daily_alternate=d["alternate"] if d else "",
            daily_dual=d["both_listed"] if d else "",
            tracking_label=screened.get(key, {}).get("label", "unavailable"),
        )
        row["category"] = category(row)
        if day.startswith("2026-04"):
            old = baseline[key]
            if any(
                str(a[field]) != old[field]
                for field in ("direct", "alternate", "restored", "control", "both_listed")
            ):
                raise ValueError(f"April baseline disagreement: {key}")
        rows.append(row)
    april = [r for r in rows if r["date"].startswith("2026-04")]
    dual = [r for r in april if r["dual"]]
    controls = sum(r["tracking_label"] == "control" for r in dual)
    if len(dual) != 98 or controls != 17:
        raise ValueError(f"April dual reproduction differs: {len(dual)} dual, {controls} tracking controls")
    ledger = match_controls(rows)
    all_ledger = match_controls(rows, april_only=False)
    tracking_path = data / "mainland-v1/routes/flights.csv"
    review_path = data / "mainland-v1/review/review.csv"
    review_summary_path = data / "mainland-v1/review/summary.json"
    evidence, transformations = tracking_evidence(
        rows, flights, read(tracking_path), read(review_path), json.loads(review_summary_path.read_text())
    )
    summaries = {}
    for period in ("before", "after"):
        group = [r for r in rows if r["period"] == period]
        summaries[period] = {
            "rows": len(group),
            "categories": dict(Counter(r["category"] for r in group)),
            "daily_status": dict(Counter(r["daily_status"] for r in group)),
            "fixed21_direct": dict(Counter(r["fixed21_direct"] for r in group)),
        }
    summary = {
        "scope": "retrospective exploratory manufacturer screen; not aircraft identity or causal evidence",
        "frame_rows": len(rows),
        "april_dual": len(dual),
        "april_dual_tracking_controls": controls,
        "april_dual_tracking_labels": dict(Counter(r["tracking_label"] for r in dual)),
        "periods": summaries,
        "exploratory_tracking": {
            "interpretation": "Accepted refers to the retained complete-coverage tracking screen, not independently confirmed assignment. All other screens remain unresolved; raw partial associations are descriptive only.",
            "periods": transformations,
        },
        "all_month_matching": {
            "method": "directed route and era; same day then nearest day; with replacement; ties by date and leg_id",
            "counts": {
                g: dict(Counter(x["match"] for x in all_ledger if x["group"] == g))
                for g in ("AS-only", "HA", "mismatch-proxy")
            },
        },
        "fixed_sources": {"2026-04-21": p21, "2026-04-22": p22},
        "daily_sources": provenance,
        "matching": {
            "method": "directed route and era; same day then nearest day; with replacement; ties by date and leg_id",
            "counts": {
                g: dict(Counter(x["match"] for x in ledger if x["group"] == g))
                for g in ("AS-only", "HA", "mismatch-proxy")
            },
        },
        "inputs_sha256": {
            "population.csv": filehash(data / "mainland-v1/routes/population.csv"),
            "tracking_flights.csv": filehash(tracking_path),
            "tracking_review.csv": filehash(review_path),
            "tracking_review_summary.json": filehash(review_summary_path),
            "screened.csv": filehash(base / "screened.csv"),
            "fixed21_models.csv": filehash(base / "fixed-2026-04-21/models.csv"),
        },
    }
    out.mkdir(mode=0o700, parents=True)
    write(out / "rows.csv", rows, list(rows[0]))
    write(
        out / "control-ledger.csv",
        ledger,
        [
            "candidate_leg_id",
            "group",
            "control_leg_id",
            "candidate_date",
            "control_date",
            "route",
            "period",
            "distance_days",
            "match",
        ],
    )
    write(out / "tracking-evidence.csv", evidence, list(evidence[0]))
    write(
        out / "control-ledger-all-months.csv",
        all_ledger,
        [
            "candidate_leg_id",
            "group",
            "control_leg_id",
            "candidate_date",
            "control_date",
            "route",
            "period",
            "distance_days",
            "match",
        ],
    )
    (out / "summary.json").write_text(json.dumps(summary, indent=2, sort_keys=True) + "\n")
    return summary
