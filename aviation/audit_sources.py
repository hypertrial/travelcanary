"""Read the preserved 36-month recovery edition without modifying the launch study."""

import json
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from tempfile import NamedTemporaryFile

from . import flights, reports
from .archive import ROOT, canonical, digest, filehash, months
from .policy import accepted

WINDOW = months("2026-10", 36)
SOURCE_ID = "bb8e4e5eac2b507f3f9e804302f77aa7dd388794b78bfea8c5dc0365bff4c28c"


def inventory(recovery):
    manifest = {}
    for path in sorted((recovery / "restore-live/evidence").glob("*.json")):
        record = json.loads(path.read_bytes())
        month, source = record["input"]["month"], record["source"]
        pair = {
            kind: {"url": value["url"].split("#")[0], "sha256": value["sha256"]}
            for kind, value in (("report", source), ("flights", source["flights"]))
        }
        if manifest.setdefault(month, pair) != pair:
            raise ValueError(f"Mixed editions for {month}")
    if sorted(manifest) != WINDOW or digest(json.dumps(manifest, sort_keys=True).encode()) != SOURCE_ID:
        raise ValueError("Incomplete or changed recovery inventory")
    for item in json.loads((ROOT / "publication/manifest.json").read_bytes())["sources"]:
        if manifest[item["month"]][item["kind"]]["sha256"] != item["sha256"]:
            raise ValueError("Launch overlap differs")
    for pair in manifest.values():
        for source in pair.values():
            original(recovery, source)
    return manifest


def original(recovery, source):
    path = recovery / "restored-worker/originals" / source["sha256"]
    if path.is_symlink() or not path.is_file() or filehash(path) != source["sha256"]:
        raise ValueError(f"Missing or altered original {path.name}")
    return path


def save(path, data):
    with NamedTemporaryFile(dir=path.parent, delete=False) as temp:
        temp.write(canonical(data))
    Path(temp.name).replace(path)


def extract(args):
    recovery, output, month, pair = args
    target = output / f"{month}.json"
    parsed = {
        "month": month,
        "sources": pair,
        "directive": accepted(month).directive,
        "reports": reports.parse(original(recovery, pair["report"]), month),
        "flights": flights.parse(original(recovery, pair["flights"]), month),
    }
    if {r["carrier"] for r in parsed["reports"]} != set(parsed["flights"]):
        raise ValueError(f"Unmatched carrier list in {month}")
    save(target, parsed)
    return month, filehash(target)


def prepare(recovery, output, jobs=3):
    manifest = inventory(recovery)
    version = digest(
        canonical(
            [filehash(Path(m.__file__)) for m in (flights, reports)]
            + [filehash(Path(__file__)), filehash(ROOT / "aviation/policy.py")]
        )
    )
    output.mkdir(mode=0o700, parents=True, exist_ok=True)
    state = output / "inputs.json"
    hashes = {}
    if state.exists():
        previous = json.loads(state.read_bytes())
        if previous["version"] != version or previous["sources"] != manifest:
            raise ValueError("Use a new candidate directory for changed extraction code or sources")
        hashes = previous["hashes"]
        for month, sha in hashes.items():
            if month not in WINDOW or filehash(output / f"{month}.json") != sha:
                raise ValueError("Altered extraction checkpoint")
    pending = [
        (recovery, output, m, manifest[m])
        for m in ["2024-04", *(m for m in WINDOW if m != "2024-04")]
        if m not in hashes
    ]
    if pending:
        with ProcessPoolExecutor(max_workers=jobs) as pool:
            for month, sha in pool.map(extract, pending):
                hashes[month] = sha
                save(state, {"version": version, "sources": manifest, "hashes": hashes})
                print("Extracted", month, flush=True)
    return manifest
