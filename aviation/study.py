"""Produce a dated public investigation from checked observations. Never infer actual flight status."""

import io
import json
import os
import re
import subprocess
import zipfile
from fractions import Fraction
from statistics import median

from . import analysis, flights, verify
from .archive import CAUSES, EXTRACT_SHA, ROOT, canonical, digest, filehash, months, now
from .publish import atomic, kit, write_artifact

CODES = {name: code for code, name in flights.NAMES.items()}
TRANSITION = months("2026-10", 8)
VERSION = "aviation/v2"


def scenario(rows):
    june = {r["code"]: r for r in rows if r["month"] == "2026-06"}
    if not {"WN", "UA"} <= june.keys():
        return None
    wn, ua = june["WN"], june["UA"]
    if not wn["matched"] or not ua["matched"] or not wn["zero"]:
        return None
    crossing = (ua["cancelled"] * wn["scheduled"]) // ua["scheduled"] + 1 - wn["cancelled"]
    if not 1 <= crossing <= wn["zero"]:
        return None
    # The two-place scenario is only valid if no ties or third carrier intervene.
    for k in range(wn["zero"] + 1):
        lhs = Fraction(wn["cancelled"] + k, wn["scheduled"])
        peer = [Fraction(r["cancelled"], r["scheduled"]) for key, r in june.items() if key != "WN"]
        if lhs in peer or 1 + sum(t < lhs for t in peer) != wn["cancellationRank"] + int(k >= crossing):
            return None
    return dict(
        cancelled=wn["cancelled"],
        scheduled=wn["scheduled"],
        rivalCancelled=ua["cancelled"],
        rivalScheduled=ua["scheduled"],
        affected=wn["zero"],
        threshold=crossing,
        rank=wn["cancellationRank"],
        rivalRank=ua["cancellationRank"],
    )


def finding(rows, flags):
    group = [r for r in rows if r["month"] in TRANSITION]
    wn = [r for r in group if r["code"] == "WN"]
    peers = [r for r in group if r["code"] != "WN"]
    if sorted(r["month"] for r in wn) != TRANSITION or not peers or not all(r["matched"] for r in group):
        return None
    records = [f for f in flags if f["date"][:7] in TRANSITION]
    zeros = [f for f in records if f["carrier"] == "WN" and "cause_minutes_zero" in f["issues"]]
    featured = [
        f
        for f in zeros
        if (f["date"], f["flight"], f["origin"], f["destination"]) == ("2026-06-01", "247", "LAS", "SNA")
    ]
    if len(featured) != 1 or any(
        f["divAirportLandings"] != "9"
        or f["sourceFields"]["Div1Airport"] != f["origin"]
        or not all(
            f["sourceFields"].get(k)
            for k in ("ArrTime", "WheelsOn", "Div1Airport", "Div1WheelsOn", "Div1WheelsOff")
        )
        for f in zeros
    ):
        return None
    delays = [int(f["arrivalDelay"]) for f in zeros]
    if len(zeros) != sum(x["zero"] for x in wn):
        raise ValueError("Flight counts differ")
    return dict(
        flight=featured[0],
        zero=len(zeros),
        late=sum(r["impliedLate"] for r in wn),
        minutes=sum(delays),
        median=median(delays),
        peerLate=sum(r["impliedLate"] for r in peers),
        peerZero=sum(r["zero"] for r in peers),
        peerMissing=sum(f["carrier"] != "WN" and "cause_minutes_missing" in f["issues"] for f in records),
        gap=sum(r["gap"] for r in wn),
        fits=sum(r["fits"] for r in wn),
        months=len(wn),
        scenario=scenario(rows),
    )


def derive(rows, evidence):
    for row, item in zip(rows, evidence, strict=True):
        summary = item["flight"]
        matched = "completeCaseCount" in summary and not summary["checks"].get(
            "arrival_classification", {}
        ).get("fail")
        fits = None
        if matched:
            fits = sum(
                abs(Fraction(summary["allocation"][k]) - item["input"][c]) <= Fraction(1, 2)
                for k, c in zip(flights.CAUSES, CAUSES, strict=True)
            )
        metrics = item["reliability"].get("metrics", {})
        row.update(
            code=CODES[row["carrier"]],
            matched=matched,
            zero=summary.get("allocation_zero") if matched else None,
            fits=fits,
            cancellationRank=metrics.get("cancelled", {}).get("rankRange", [None])[0],
            onTimeRank=metrics.get("on_time", {}).get("rankRange", [None])[0],
            eligibleLate=summary.get("eligibleLate") if matched else None,
            possibleReturns=summary.get("possibleReturns") if matched else None,
            missingCauses=summary.get("allocation_missing") if matched else None,
            directive=int(row["month"][:4]) - 1986,
        )
        if row["sha256"] == EXTRACT_SHA:
            row["source"] = "extract"


def archive_index(store, coverage):
    result = []
    for period in coverage:
        if period["flights"] != "available":
            continue
        month = period["month"]
        item = store.editions(month, "flights")[0]
        result.append(
            dict(
                month=month,
                sha256=item["sha"],
                url=item["url"],
                origin=item["origin"],
                retrieved=item["received"],
            )
        )
    return result


def release(store, publication, evidence, flags, demo, stage):
    rows = publication["rows"]
    if not rows:
        raise ValueError("Empty study withheld")
    report = analysis.study(rows)
    derive(rows, evidence)
    revisions = []
    if not demo:
        for c in publication["coverage"]:
            for kind in ["report", "flights"]:
                editions = store.editions(c["month"], kind)
                if len(editions) > 1:
                    revisions.extend(
                        dict(month=c["month"], kind=kind, observed=e["received"], sha256=e["sha"])
                        for e in editions
                    )
    mode = "demo" if demo else "official" if all(r["source"] == "report" for r in rows) else "research"
    publication.update(
        version=VERSION,
        mode=mode,
        flights=flags,
        archives=archive_index(store, publication["coverage"]),
        revisions=revisions,
        feature=finding(rows, flags),
        lastSuccess=None if demo else store.setting("lastSuccess"),
    )
    if len({f["recordId"] for f in flags}) != len(flags):
        raise ValueError("Duplicate flight evidence")
    investigation = {"flights": flags, "feature": publication["feature"]}
    bundle = kit(evidence, report, publication["coverage"], investigation)
    publication["kit"] = write_artifact(store, bundle, "zip", v2=True)
    key = write_artifact(store, canonical(publication), "json", v2=True).split("/")[-1][:64]
    summary = {
        "version": "aviation/summary-v1",
        "edition": key,
        "study": {**publication, "rows": [], "flights": []},
        "rowCount": len(publication["rows"]),
        "flightCount": len(publication["flights"]),
    }
    summary_key = write_artifact(store, canonical(summary), "json", v2=True).split("/")[-1][:64]
    validate_schema(store, key, summary_key)
    pointer = store.v2 / ("candidate.json" if stage else "latest.json")
    if demo and pointer.exists() and current(store)["mode"] != "demo":
        raise ValueError("Use an isolated directory for the synthetic demo")
    atomic(pointer, canonical({"version": VERSION, "asset": key, "summary": summary_key}))
    return publication


def validate_schema(store, key, summary_key):
    # Use exactly the deployed reader, including its arithmetic and URL checks.
    env = {k: os.environ[k] for k in ("PATH", "HOME", "TMPDIR") if k in os.environ}
    subprocess.run(
        ["node", "--import", "tsx", "scripts/validate-publication.mjs", str(store.v2), key, summary_key],
        cwd=ROOT,
        env=env,
        check=True,
        timeout=45,
    )


def current(store, candidate=False):
    ref = json.loads((store.v2 / ("candidate.json" if candidate else "latest.json")).read_bytes())
    if ref["version"] != VERSION or not re.fullmatch("[a-f0-9]{64}", ref["asset"]):
        raise ValueError("Invalid study pointer")
    data = (store.v2 / "assets" / (ref["asset"] + ".json")).read_bytes()
    if digest(data) != ref["asset"]:
        raise ValueError("Study digest mismatch")
    return json.loads(data)


def validate_kit(path, expected):
    """Compare every file, allowing different ZIP compression implementations."""
    with zipfile.ZipFile(path) as actual, zipfile.ZipFile(io.BytesIO(expected)) as reference:
        if sorted(actual.namelist()) != sorted(reference.namelist()):
            raise ValueError("Replay kit inventory mismatch")
        for entry in reference.infolist():
            if actual.getinfo(entry.filename).file_size != entry.file_size or actual.read(
                entry.filename
            ) != reference.read(entry):
                raise ValueError("Replay kit differs from approved evidence")


def qualify(store, publication):
    if (
        publication["mode"] != "official"
        or not publication["feature"]
        or not re.fullmatch("[0-9a-f]{40}", publication["revision"])
    ):
        raise ValueError("Production requires original reports, reviewed feature and a clean revision")
    from .reproduce import regression

    regression(publication)
    coverage = publication["coverage"]
    if publication.get("archives") != archive_index(store, coverage):
        raise ValueError("Missing or changed flight archive index")
    if len(coverage) < 36 or [c["month"] for c in coverage[-36:]] != months(coverage[-1]["month"], 36):
        raise ValueError("Missing 36-month report window")
    for c in coverage[-36:]:
        m = c["month"]
        rows = [r for r in publication["rows"] if r["month"] == m]
        if c["report"] != "available" or not rows or any(r["source"] != "report" for r in rows):
            raise ValueError(f"Missing original report for {m}")
        for kind in ["report", "flights"] if c in coverage[-12:] else ["report"]:
            editions = store.editions(m, kind)
            if not editions or not editions[0]["url"]:
                raise ValueError(f"Missing {m} {kind} provenance")
            store.original(editions[0]["sha"])
            if kind == "flights" and (c["flights"] != "available" or not all(r["matched"] for r in rows)):
                raise ValueError(f"Unmatched {m} flight population")
    files = []
    for url in [publication["kit"], *[r["evidence"] for r in publication["rows"]]]:
        name = url.rsplit("/", 1)[-1]
        path = store.v2 / "assets" / name
        if (
            not re.fullmatch(r"[0-9a-f]{64}\.(json|zip)", name)
            or path.is_symlink()
            or filehash(path) != name[:64]
        ):
            raise ValueError("Corrupt linked asset")
        if name.endswith(".json"):
            files.append(path)
    verify.replay(files, complete=True)
    if finding(publication["rows"], publication["flights"]) != publication["feature"]:
        raise ValueError("Investigation differs from checked rows")
    for path, row in zip(files, publication["rows"], strict=True):
        evidence = json.loads(path.read_bytes())
        if any(
            evidence["input"][k] != row[k]
            for k in ("month", "carrier", "scheduled", "on_time", "cancelled", "diverted")
        ):
            raise ValueError("Evidence identity mismatch")
        for kind, label in (("report", evidence["source"]), ("flights", evidence["source"].get("flights"))):
            active = store.editions(row["month"], kind)
            if (active and (not label or active[0]["sha"] != label["sha256"])) or (label and not active):
                raise ValueError("Source edition changed since publication")
    expected = kit(
        [json.loads(path.read_bytes()) for path in files],
        analysis.study(publication["rows"]),
        coverage,
        {"flights": publication["flights"], "feature": publication["feature"]},
    )
    validate_kit(store.v2 / "assets" / publication["kit"].rsplit("/", 1)[-1], expected)
    print("Qualified", len(files), "observations at", now())
