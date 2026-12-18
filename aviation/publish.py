"""Build a complete, replayable local generation before changing the visible pointer."""

import hashlib
import io
import json
import os
import re
import subprocess
import tempfile
import zipfile
from pathlib import Path

from . import analysis, verify
from .archive import (
    CAUSES,
    FIELDS,
    KINDS,
    REGISTRY,
    ROOT,
    canonical,
    digest,
    filehash,
    months,
    now,
    parser_key,
    safe_dir,
)

API = "/api/aviation/v1/assets/"
KIT_FILES = [
    "LICENSE",
    ".python-version",
    "proofs/README.md",
    "PRODUCT_SPEC.md",
    "pyproject.toml",
    "uv.lock",
    "scripts/lean-toolchain",
    "proofs/TravelCanary.lean",
    "proofs/Main.lean",
    "proofs/lean-toolchain",
    "proofs/lakefile.lean",
    "proofs/lake-manifest.json",
    "aviation/__init__.py",
    "aviation/archive.py",
    "aviation/sources.py",
    "aviation/reports.py",
    "aviation/flights.py",
    "aviation/releases.json",
    "aviation/verify.py",
    "aviation/analysis.py",
    "aviation/policy.py",
    "aviation/publish.py",
    "aviation/study.py",
]


def revision():
    pinned = os.environ.get("TRAVELCANARY_REVISION")
    if pinned and re.fullmatch("[a-f0-9]{40}", pinned):
        return pinned
    result = subprocess.run(["git", "rev-parse", "HEAD"], cwd=ROOT, capture_output=True, text=True)
    if result.returncode:
        return "unversioned"
    state = subprocess.run(
        ["git", "status", "--porcelain"], cwd=ROOT, capture_output=True, text=True, check=True
    )
    return result.stdout.strip() + ("-dirty" if state.stdout else "")


def write_artifact(store, data, extension, *, v2=False):
    if len(data) > (128 if extension == "zip" else 8) * 1024**2:
        raise ValueError("Publication artifact exceeds replay size limit")
    folder = safe_dir((store.v2 if v2 else store.public) / "assets")
    name = digest(data) + "." + extension
    target = folder / name
    if target.exists() or target.is_symlink():
        if (
            target.is_symlink()
            or not target.is_file()
            or target.stat().st_nlink != 1
            or filehash(target) != name.split(".")[0]
        ):
            raise ValueError("Corrupt immutable asset")
    else:
        store.reserve(len(data))
        atomic(target, data)
        store.used += len(data)
    return ("/api/aviation/v2/assets/" if v2 else API) + name


def atomic(path, data):
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as out:
        out.write(data)
        out.flush()
        os.fsync(out.fileno())
    tmp = Path(out.name)
    try:
        if filehash(tmp) != digest(data):
            raise OSError("Staged write failed verification")
        os.replace(tmp, path)
        fd = os.open(path.parent, os.O_RDONLY)
        try:
            os.fsync(fd)
        finally:
            os.close(fd)
    finally:
        tmp.unlink(missing_ok=True)


def kit(evidence, study, cover, investigation=None):
    output = io.BytesIO()
    sums = {}
    with zipfile.ZipFile(output, "w", compression=zipfile.ZIP_DEFLATED) as archive:

        def add(name, data):
            if isinstance(data, str):
                data = data.encode()
            sums[name] = hashlib.sha256(data).hexdigest()
            info = zipfile.ZipInfo(name)
            info.external_attr = 0o100644 << 16
            archive.writestr(info, data, compress_type=zipfile.ZIP_DEFLATED)

        for name in KIT_FILES:
            add(name, (ROOT / name).read_bytes())
        add("study.json", canonical(study))
        if investigation is not None:
            add("investigation.json", canonical(investigation))
        add("coverage.json", canonical(cover))
        add("README.md", (ROOT / "docs/replay.md").read_bytes())
        add("replay.py", (ROOT / "scripts/replay.py").read_bytes())
        for record in evidence:
            label = record["digest"]
            add("evidence/" + label + ".json", canonical(record))
            for policy, model in record["models"].items():
                add("queries/" + label + "/" + policy + ".smt2", model["smtlib"])
        add("SHA256SUMS", "".join(f"{sha}  {name}\n" for name, sha in sorted(sums.items())))
    return output.getvalue()


def normalized(store, edition, *, reparse=True):
    from . import flights, reports
    from .archive import baseline

    path = store.original(edition["sha"])
    if edition["kind"] == "baseline":
        result = baseline(path)[edition["month"]]
    else:
        key = parser_key(edition["kind"], edition["sha"])
        checksum = digest(edition["normalized"].encode())
        if not reparse and store.setting(key) == checksum:
            return json.loads(edition["normalized"])
        parser = reports.parse if edition["kind"] == "report" else flights.parse
        result = parser(path, edition["month"])
    if canonical(result).decode() != edition["normalized"]:
        raise ValueError(
            "Normalized observations changed. Review the new extraction policy before publication."
        )
    if edition["kind"] != "baseline":
        store.set(key, checksum)
    return result


def flagged_records(groups, edition):
    # Cached JSON has sorted keys. A fresh CSV can introduce carriers in any order.
    for carrier in sorted(groups):
        for flight in groups[carrier]["flagged"]:
            yield {**flight, "url": edition["url"], "sha256": edition["sha"]}


def inputs(store, *, flagged=None, reparse=True):
    coverage = []
    observations = []
    end = store.setting("end", max(REGISTRY))
    window = months(end, int(store.setting("count", "36")))
    for month in window:
        reports = store.editions(month, "report")
        flights = store.editions(month, "flights")
        extracts = store.editions(month, "baseline")
        active = reports or extracts
        attempts = {
            r["kind"]: r["result"] for r in store.db.execute("select * from attempts where month=?", (month,))
        }
        notes = []
        status = {}
        for k, editions in zip(KINDS, (reports, flights), strict=True):
            outcome = attempts.get(k, "not acquired")
            status[k] = "available" if editions else "invalid" if outcome.startswith("invalid") else "missing"
            if outcome != "available":
                notes.append(k + ": " + outcome + (" (previous valid edition retained)" if editions else ""))
        if extracts and not reports:
            status["report"] = "baseline"
        coverage.append({"month": month, **status, "note": " · ".join(notes)})
        if not active:
            if flights:
                store.original(flights[0]["sha"])
            continue
        r = active[0]
        rows = normalized(store, r, reparse=reparse)
        observations_for_flights = None
        if flights:
            edition = flights[0]
            observations_for_flights = normalized(store, edition, reparse=reparse)
            if flagged is not None:
                if set(observations_for_flights) != {x["carrier"] for x in rows}:
                    raise ValueError("Reporting carrier sets differ")
                flagged.extend(flagged_records(observations_for_flights, edition))
        for row in rows:
            carrier = row["carrier"]
            if r["kind"] == "report":
                row["url"] = r["url"].split("#")[0] + "#page=" + str(row["page"]) if r["url"] else ""
            source = {
                "type": r["kind"],
                "origin": r["origin"],
                "sha256": r["sha"],
                "retrieved": r["received"],
                "bytes": r["size"],
                "table": "7A",
                "directive": int(month[:4]) - 1986,
                "url": row["url"],
            }
            if flights:
                source["flights"] = {
                    "origin": flights[0]["origin"],
                    "sha256": flights[0]["sha"],
                    "url": flights[0]["url"],
                    "retrieved": flights[0]["received"],
                }
            flight_input = (
                None
                if observations_for_flights is None
                else {
                    carrier: {
                        k: v
                        for k, v in observations_for_flights[carrier].items()
                        if k not in {"airport_allocations", "flagged"}
                    }
                }
                if carrier in observations_for_flights
                else {}
            )
            observations.append(
                {
                    "flightInput": flight_input,
                    "input": row,
                    "source": source,
                    "editions": analysis.changes(active, carrier),
                    "flight": analysis.reconcile(row, observations_for_flights),
                    "reliability": analysis.reliability(row, rows),
                    "peers": [{k: q[k] for k in ("carrier", *FIELDS)} for q in rows],
                }
            )
    return coverage, observations


def publish(store, *, v2=False, reparse=True, demo=False, stage=False):
    verify.controls()
    flagged = []
    if demo:
        from .demo import samples

        coverage, observations = samples(store, flagged)
    else:
        coverage, observations = inputs(store, flagged=flagged if v2 else None, reparse=reparse)
    answers = verify.evaluate([e["input"] for e in observations])
    proof = {**verify.identity(), "revision": revision()}
    evidence = []
    rows = []
    for observation, models in zip(observations, answers, strict=True):
        raw = observation["input"]
        for policy, check in models.items():
            if check["status"] not in ("SAT", "UNSAT", "UNAVAILABLE"):
                message = f"{raw['month']} {raw['carrier']} {policy} {check['status']}"
                store.set("last_inconclusive", now() + " " + message)
                raise ValueError("Publication withheld after inconclusive check: " + message)
        record = verify.seal(
            {
                "version": "aviation/evidence-v1",
                **observation,
                "assumptions": verify.ASSUMPTIONS,
                "proof": proof,
                "models": models,
            }
        )
        evidence.append(record)
        link = write_artifact(store, canonical(record), "json", v2=v2)
        causes = [raw[k] for k in CAUSES]
        expected = verify.late(raw)
        row = {k: raw[k] for k in ("month", "carrier", *FIELDS, "url", "page")}
        row.update(
            causes=causes,
            causePcts=[raw[k + "_pct"] for k in CAUSES],
            impliedLate=expected,
            causeSum=sum(causes),
            gap=expected - sum(causes),
            checks={p: v["status"] for p, v in models.items()},
            source=record["source"]["type"],
            sha256=record["source"]["sha256"],
            evidence=link,
            flightStatus=record["flight"]["status"],
            reliability=record["reliability"]["status"],
            revisions=len(record["editions"]) - 1,
        )
        rows.append(row)
    if len({(row["month"], row["carrier"]) for row in rows}) != len(rows):
        raise ValueError("Duplicate evidence identity")
    report = analysis.study(rows)
    bundle = None if v2 else write_artifact(store, kit(evidence, report, coverage), "zip")
    publication = {
        "version": "aviation/v1",
        "generatedAt": now(),
        "revision": proof["revision"],
        "rows": rows,
        "coverage": coverage,
        "kit": bundle,
    }
    if v2:
        from .study import release

        return release(store, publication, evidence, flagged, demo, stage)
    if len(canonical(publication)) > 15 * 1024**2:
        raise ValueError("Publication is too large")
    pointer = store.public / "latest.json"
    if not rows and pointer.exists():
        raise ValueError("Empty results cannot replace an earlier generation")
    manifest = write_artifact(store, canonical(publication), "json")
    store.reserve(4096)
    atomic(pointer, canonical({"version": "aviation/v1", "asset": manifest.split("/")[-1]}))
    return publication


def latest(store):
    pointer = json.loads((store.public / "latest.json").read_bytes())
    name = pointer["asset"]
    if not re.fullmatch(r"[0-9a-f]{64}\.json", name):
        raise ValueError("Invalid publication key")
    data = (store.public / "assets" / name).read_bytes()
    if digest(data) != name[:64]:
        raise ValueError("Invalid manifest")
    return json.loads(data)
