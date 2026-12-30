"""Check the supplied certificates, then solve the declared rules again."""
from pathlib import Path
import importlib.metadata
import json
import runpy
from bettong import rules, documents

base = Path(__file__).resolve().parent
if importlib.metadata.version("bettong") != "4.1.0":
    raise RuntimeError("Use the locked Bettong 4.1.0 environment.")
runpy.run_path(str(base / "verify.py"))["verify"]()
contract = json.loads((base / "study/contracts/delay-audit-contract-v1.json").read_bytes())
model = documents.rules_of(contract["tables"], contract["claims"])
total = 0
for pack in sorted((base / "decisions").glob("*.jsonl")):
    for line in pack.read_text().splitlines():
        obj = json.loads(line)
        policy = obj["subject"]["grain"]["claim_id"]
        rows = {"dot": [obj["rows"]["dot"][0]["values"]]}
        decision = json.loads(obj["derivation"]["payload"])
        if decision["verdict"] != obj["verdict"] or not rules.check_decision(model, policy, rows, decision):
            raise ValueError((policy, obj["subject"]["ref"], "invalid certificate"))
        again = rules.decide(model, policy, rows, timeout_seconds=30)
        if again["verdict"] != obj["verdict"] or not rules.check_decision(model, policy, rows, again):
            raise ValueError((policy, obj["subject"]["ref"], "recomputation disagrees"))
        total += 1
print(f"Bettong 4.1.0 checked and recomputed {total} certified decisions.")
