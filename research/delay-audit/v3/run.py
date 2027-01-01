"""usage: run.py NAME [MONTH]. Both readers, the join gate and Lean, in runs/NAME (not in Git).
With MONTH: the day and carrier-month cut of contract.json. Without: all 36 months."""
import json, resource, shutil, sys, time
from collections import Counter
from functools import partial
from pathlib import Path
HERE = Path(__file__).resolve().parent
import make
from lab import FILES, MONTHS, Reader, study
import bettong
from bettong import pipeline
from bettong.pipeline import Run
from bettong.audit import audit_failures
from bettong.canonical import loads_strict
from bettong.errors import BettongError
from bettong.evidence import ask_second
from bettong.ledger import Actor
from bettong.store import Store
LEAN = Path(bettong.__file__).parent / "bin/bettong-check"

def prepare(folder, month):
    full = json.loads((HERE / "contract.json").read_text())
    if full["investigation"] == "delay-audit-36m-retrospective":
        raise SystemExit("Reserved for the retrospective record. Do not open a trial ledger.")
    [pinned] = full["second_reader"]["files"]
    for path, digest in ((HERE / pinned["path"], pinned["sha256"]), (HERE / "claimed-values.csv", make.CLAIMED_SHA256)):
        if study.sha(path) != digest:
            raise SystemExit(f"{path} differs from its recorded digest")
    rows = study.read_csv(HERE / "claimed-values.csv")
    if month:
        contract, rows = make.month_cut(full, rows, month)
        contract["budgets"]["max_total_bytes"] = 4_000_000_000
    else:
        contract = full
    make.folder(folder, contract, rows)  # documents, golden.csv, claimed values
    if not month:
        from check_examples import stage_example

        stage_example(folder, contract)
        shutil.copyfile(HERE / "claimed-values.csv", folder / "claimed-values.csv")
    (folder / "second-reader").mkdir(exist_ok=True)
    reader = folder / "second-reader/second_reader.py"
    shutil.copyfile(HERE / "second-reader/second_reader.py", reader)
    contract["second_reader"] = {"command": ["python3", "second-reader/second_reader.py"], "timeout_seconds": 3600,
                                 "files": [{"path": "second-reader/second_reader.py", "sha256": study.sha(reader)}]}
    contract["solver"]["independent"].update(command=[str(LEAN)], command_sha256=study.sha(LEAN))
    (folder / "contract.json").write_text(json.dumps(contract, indent=1) + "\n")
    return contract

def main(name, month=None):
    folder = (HERE / "runs" / name).resolve()
    if folder.parent != (HERE / "runs").resolve() or folder.exists():
        raise ValueError("Choose an unused direct child of runs/")
    contract = prepare(folder, month)
    months = [month] if month else MONTHS
    out = {"month": month, "seconds": {}, "phases": {}}
    save = lambda: (folder / "result.json").write_text(json.dumps(out, indent=1, default=str) + "\n")
    def peak():
        out["peak_gib"] = {who: round(resource.getrusage(flag).ru_maxrss / 2**30, 2)
                           for who, flag in (("self", resource.RUSAGE_SELF), ("child", resource.RUSAGE_CHILDREN))}
    requests = [{"source_id": kind, "path": str(study.BASE / FILES[kind][m]["sha256"])} for m in months for kind in ("bts", "dot")]
    requests.append({"source_id": "claimed", "path": str(folder / "claimed-values.csv")})
    data = folder / "data"
    with Run.open(folder / "contract.json", data_root=data, ledger_path=folder / "ledger.jsonl",
                  actor=Actor("operator", "trial-operator", "trial-session"),
                  adapters=pipeline.Adapters(reader=Reader(months, folder / "claimed-values.csv")), git_revision="trial") as run:
        for call in (partial(pipeline.register_sources, run, folder / "data-sources.json"), partial(pipeline.acquire_sources, run, requests),
                     partial(pipeline.decode_population, run), partial(pipeline.validate_population, run),
                     partial(pipeline.compare_readers, run), partial(pipeline.check_population, run),
                     partial(pipeline.build_audit_report, run, window=f"preparation, {month or '36 months'}")):
            phase, start = call.func.__name__, time.monotonic()
            try:
                result = call()
            except BettongError as error:
                out["failed"] = [phase, error.code, str(error), error.next_action, getattr(error, "adapter_line", None), error.__dict__.get("outputs")]
                peak(); save(); print("FAILED", out["failed"]); return 1
            out["seconds"][phase] = round(time.monotonic() - start, 1)
            out["phases"][phase] = result.data
            peak(); save()
            print(phase, out["seconds"][phase], "s", out["peak_gib"], flush=True)
        start = time.monotonic()
        audit = pipeline._load(run, "audit")
        out["gate"] = audit_failures(audit, contract, pipeline._evidence(run, audit))
        out["seconds"]["gate"] = round(time.monotonic() - start, 1)
    print("gate", out["gate"], flush=True)
    measure(folder, data, out)
    # Lean: every certificate of every record, one evidence pack at a time
    start = time.monotonic()
    under = pipeline.replayer(contract)
    store = Store(data, readonly=True)
    [state] = (data / "state").glob("*.json")
    checked, refused = 0, Counter()
    for entry in store.get_asset(json.loads(state.read_text())["digests"]["evidence"])["packs"]:
        records = dict(enumerate(loads_strict(line) for line in (store.root / "assets" / f"{entry['sha256']}.jsonl").open("rb")))
        bad = ask_second(records, under._replace(second=([str(LEAN)], 60.0, time.monotonic() + 3600)))
        checked += len(records)
        for at, error in bad.items():
            refused[f"{records[at]['subject']['grain']['claim_id']} {error.code}"] += 1
    out["seconds"]["lean"] = round(time.monotonic() - start, 1)
    out["lean"] = {"records": checked, "refused": dict(refused)}
    out["sizes"]["second_reader_bytes"] = None
    peak(); save()
    print(json.dumps({k: out[k] for k in ("verdicts", "unsat", "sizes", "lean", "seconds", "peak_gib")})[:6000])
    return 1 if out["gate"] or refused else 0

def measure(folder, data, out):
    [state] = (data / "state").glob("*.json")
    store = Store(data, readonly=True)
    index = store.get_asset(json.loads(state.read_text())["digests"]["evidence"])
    verdicts, unsat, largest, sizes = {}, [], {}, Counter()
    for entry in index["packs"]:
        path = store.root / "assets" / f"{entry['sha256']}.jsonl"
        sizes["evidence_bytes"] += path.stat().st_size
        sizes["evidence_packs"] += 1
        for line in path.open("rb"):
            record = loads_strict(line)
            claim, unit = record["subject"]["grain"]["claim_id"], record["subject"]["ref"]
            verdicts.setdefault(claim, Counter())[record["verdict"]] += 1
            if record["verdict"] != "SAT":
                unsat.append([claim, unit, record["verdict"]])
            if len(line) > largest.get(claim, (0,))[0]:
                largest[claim] = (len(line), unit)
    sizes["data_bytes"] = sum(p.stat().st_size for p in data.rglob("*") if p.is_file())
    out.update(verdicts=verdicts, unsat=sorted(unsat), largest=largest, sizes=dict(sizes))


if __name__ == "__main__":
    sys.exit(main(*sys.argv[1:]))
