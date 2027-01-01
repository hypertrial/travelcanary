"""Operator checks for both independently specified examples and the blind controls.

Run from a private export. This does not record an example, open a run or freeze a contract.
"""
from __future__ import annotations

import argparse
import hashlib
from importlib.metadata import version
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

from bettong.canonical import loads_strict
from bettong.compare import compare_rules
from bettong.contracts import load_contract
from bettong.documents import check_documents, compile_contract
from bettong.example import check_example, example_files, expand_example, missing_cases, own_problems, places
from bettong.regression import NegativeControl, run_negative_controls
from bettong.solver import Verdict

ROOT = Path(__file__).resolve().parent
INDEPENDENT = ROOT / "independent"
GENERATED = INDEPENDENT / "generated"
OLD_TEMPLATE_PIN = "f3577a41132403094f6b23a57232dd6b31db094d07a0d0a0197944b11766b4f2"
SOURCES_TEMPLATE_PIN = "6c6885502c011028c6b24bc33d9d8e76a2a753d5fea4b63bdca2e7d0a78910c9"
SOURCES_PIN = "9dc75792b445db1087f526508af04c034ca8b1f3b98fd2b7adc7f78cb75d6348"
OLD_PIN = "9e5969f23789ac079c31ffc3ec603f61873f42d230fce7ac6d9b40761692092f"
NEW_PIN = "5c8e05b6b2744728118479238e40fb0de49ecf3f2e815f7ff8a44289e47e1387"
GENERATOR_PIN = "a796be9dcdd9148c80c6caba5b44acc1a664c0bb15a6ee753aff85b38de60397"
CONTROL_PIN = "eb6b4dcf4f597d1eb47a8cfe563994f1b5f13bdfd376835b7a7b644c1bb5a0f9"


def require(condition, detail):
    if not condition:
        raise ValueError(detail)


def verified(path, digest):
    require(not path.is_symlink() and path.is_file(), path)
    data = path.read_bytes()
    require(hashlib.sha256(data).hexdigest() == digest, f"Changed file {path.name}")
    return data


def read_example(folder, pin, size, *, manifest=None):
    require(not folder.is_symlink(), folder)
    example = expand_example(loads_strict(verified(manifest or folder / "example.json", pin)))
    require(len(example["cases"]) == len({case["id"] for case in example["cases"]}) == size, "Case roster")
    files = example_files(example)
    require(len(files) == size and set(files) == {p.name for p in folder.glob("*.csv")}, "File roster")
    for name, digest in files.items():
        require(Path(name).name == name, "Nonlocal case")
        verified(folder / name, digest)
    return example


def private_records():
    """Reconstruct only the identity fields of two pinned private records."""
    previous = verified(ROOT / "example/example.json", OLD_TEMPLATE_PIN)
    sources = verified(ROOT / "data-sources.json", SOURCES_TEMPLATE_PIN)
    previous = previous.replace(b"PLACEHOLDER-AGENT-ID", os.environ["DELAY_PREVIOUS_AGENT"].encode())
    previous = previous.replace(b"PLACEHOLDER-SESSION-ID", os.environ["DELAY_PREVIOUS_SESSION"].encode())
    sources = sources.replace(b"PLACEHOLDER-REVIEWER-ID", os.environ["DELAY_SOURCE_REVIEWER"].encode())
    require(hashlib.sha256(previous).hexdigest() == OLD_PIN, "Previous author record mismatch")
    require(hashlib.sha256(sources).hexdigest() == SOURCES_PIN, "Source review record mismatch")
    return {"previous.json": previous, "data-sources.json": sources}


def reviewed_sources():
    require(not INDEPENDENT.is_symlink() and not GENERATED.is_symlink(), "Unexpected symlink")
    verified(ROOT / "data-sources.json", SOURCES_TEMPLATE_PIN)
    return verified(GENERATED / "data-sources.json", SOURCES_PIN)


def build():
    require(not INDEPENDENT.is_symlink() and not GENERATED.is_symlink(), "Unexpected symlink")
    require(not GENERATED.exists(), "Use a fresh export or check the existing example without --build")
    records = private_records()
    with tempfile.TemporaryDirectory() as scratch:
        scratch = Path(scratch)
        script = scratch / "generate.py"
        script.write_bytes(verified(INDEPENDENT / script.name, GENERATOR_PIN))
        env = {key: os.environ[key] for key in ("DELAY_EXAMPLE_AGENT", "DELAY_EXAMPLE_SESSION")}
        subprocess.run([sys.executable, "-IB", str(script)], cwd=scratch, env=env, check=True)
        read_example(scratch, NEW_PIN, 744)
        # Install only the pinned example and its own CSVs. Never replace a reviewed folder.
        GENERATED.mkdir(mode=0o700)
        for name, data in records.items():
            with (GENERATED / name).open("xb") as target:
                target.write(data)
        for path in [scratch / "example.json", *scratch.glob("*.csv")]:
            with path.open("rb") as source, (GENERATED / path.name).open("xb") as target:
                shutil.copyfileobj(source, target)


def stage_example(folder, contract):
    """Provide the full exploratory comparison with exactly its declared, verified files."""
    require(contract["example"] == {"file": "independent/generated/example.json", "sha256": NEW_PIN}, "Example pin")
    example = read_example(GENERATED, NEW_PIN, 744)
    destination = (folder / contract["example"]["file"]).parent
    destination.mkdir(parents=True, exist_ok=False)
    for name, pin in {"example.json": NEW_PIN, **example_files(example)}.items():
        with (destination / name).open("xb") as target:
            target.write(verified(GENERATED / name, pin))


def check_set(contract, rules, folder, pin, size, *, manifest=None):
    example = read_example(folder, pin, size, manifest=manifest)
    require(not example["objections"], "Author objection")
    require({c["claim"] for c in example["cases"]} == {c["id"] for c in contract["claims"]}, "Claim coverage")
    for errors in (places(compare_rules(contract, example)), *own_problems(example)[:2],
                   places(check_example(rules, example, contract, numbers=False)),
                   missing_cases(rules, example, contract, numbers=False)):
        require(not errors, errors[:10])
    print(f"{size} cases verified, SHA-256 {pin}", flush=True)
    return example["author"]


def check_controls(contract):
    raw = loads_strict(verified(INDEPENDENT / "controls.json", CONTROL_PIN))
    fields = {t["id"]: dict.fromkeys((f["id"] for f in t["fields"]), "") for t in contract["tables"]}
    require(len(raw) == len({c["name"] for c in raw}) == 46, "Control roster")
    controls = []
    for case in raw:
        for table, rows in case["rows"].items():
            for row in rows:
                # The author supplies sparse synthetic rows. Every omitted cell is blank.
                require(row["values"].keys() <= fields[table].keys(), "Unknown control field")
                row["values"] = fields[table] | row["values"]
        controls.append(NegativeControl(case["name"], case["claim_id"], case["unit_ref"],
                                        case["rows"], Verdict[case["expected"]]))
    results = run_negative_controls(None, controls, contract)
    require(len(results) == len(controls), "Control count")
    failed = [r for r in results if not r["passed"]]
    require(not failed, failed)
    print(f"{len(results)} independent controls verified", flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--build", action="store_true", help="Generate the candidate once in a new private export")
    args = parser.parse_args()
    require(version("bettong") == "4.2.1", "Expected Bettong 4.2.1")
    contract = load_contract(ROOT / "contract.json")
    check_documents(ROOT, contract["documents"])
    require(contract["example"] == {"file": "independent/generated/example.json", "sha256": NEW_PIN}, "Example pin")
    verified(INDEPENDENT / "generate.py", GENERATOR_PIN)
    rules = compile_contract(contract)
    check_controls(contract)
    if args.build:
        build()
    verified(ROOT / "example/example.json", OLD_TEMPLATE_PIN)
    reviewed_sources()
    previous = check_set(contract, rules, ROOT / "example", OLD_PIN, 939, manifest=GENERATED / "previous.json")
    author = check_set(contract, rules, GENERATED, NEW_PIN, 744)
    for key in ("session_id", "agent_id"):
        require(author[key] and author[key] != previous[key], f"Reused {key}")


if __name__ == "__main__":
    main()
