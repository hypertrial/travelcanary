"""Bind independent SQL and Lean results to the exact input and verifier."""

import json
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from tempfile import TemporaryDirectory

from . import audit_scan
from .archive import ROOT, canonical, digest, filehash
from .audit_sources import WINDOW, original, save


def verifier():
    return {
        p.name: filehash(p)
        for p in (
            audit_scan.BINARY,
            ROOT / "proofs/Audit.lean",
            Path(audit_scan.__file__),
            ROOT / "aviation/flights.py",
        )
    }


def check(args):
    recovery, out, month, source, version = args
    path = original(recovery, source)
    target = out / f"{month}.json"
    expected = {"month": month, "source": source, "verifier": version}
    if target.exists():
        record = json.loads(target.read_bytes())
        if record["inputs"] != expected or record["digest"] != digest(canonical(record["results"])):
            raise ValueError(f"Stale or changed audit for {month}")
    else:
        with TemporaryDirectory(dir=out) as tmp:
            exceptions = Path(tmp) / "exceptions.jsonl"
            groups = audit_scan.scan(path, month, exceptions)
            rows = [json.loads(line) for line in exceptions.read_text().splitlines()]
        if any(r["sql"] != r["lean"] for r in rows) or not groups or version != verifier():
            raise ValueError(f"Checker disagreement or build changed for {month}")
        results = {"groups": groups, "exceptions": rows}
        save(target, {"inputs": expected, "results": results, "digest": digest(canonical(results))})
    return month, filehash(target)


def batch(recovery, output, manifest, jobs=2):
    output.mkdir(mode=0o700, parents=True, exist_ok=True)
    version = verifier()
    order = ["2024-04", *(m for m in WINDOW if m != "2024-04")]
    tasks = [(recovery, output, m, manifest[m]["flights"], version) for m in order]
    with ProcessPoolExecutor(max_workers=jobs) as pool:
        for month, _ in pool.map(check, tasks):
            print("Cross-checked", month, flush=True)


def additional(recovery, output, manifest):
    from . import audit_rules

    output.mkdir(mode=0o700, parents=True, exist_ok=True)
    for m in ["2024-04", *(m for m in WINDOW if m != "2024-04")]:
        target = output / f"{m}.json"
        source = manifest[m]["flights"]
        inputs = {"source": source, "month": m, "rules": filehash(Path(audit_rules.__file__))}
        if target.exists():
            record = json.loads(target.read_bytes())
            if record["inputs"] != inputs or digest(canonical(record["results"])) != record["digest"]:
                raise ValueError(f"Stale rule checkpoint {m}")
            continue
        results = audit_rules.extra(original(recovery, source), m)
        save(target, {"inputs": inputs, "results": results, "digest": digest(canonical(results))})
        print("Additional rules", m, flush=True)
