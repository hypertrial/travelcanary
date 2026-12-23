"""Reject mixed editions before using airborne witnesses."""

import json

from aviation.archive import ROOT, filehash
from scripts.rotations import validate_stage


def validate_air(work):
    validate_stage(work, "history")
    manifest = json.loads((work / "manifest.json").read_bytes())
    for name in ("history.stamp", "air_evidence.parquet", "air-proof.json", "AirProof.lean"):
        if manifest["artifacts"][name] != filehash(work / name):
            raise ValueError(f"unbound air evidence {name}")
    for name in ("scripts/rotation_witness.py", "proofs/Rotations.lean"):
        if manifest["code"][name] != filehash(ROOT / name):
            raise ValueError(f"changed witness dependency {name}")
    proof = json.loads((work / "air-proof.json").read_bytes())
    if (
        proof["evidence"] != manifest["artifacts"]["air_evidence.parquet"]
        or proof["proof"] != manifest["artifacts"]["AirProof.lean"]
        or proof["theorem"] != manifest["code"]["proofs/Rotations.lean"]
    ):
        raise ValueError("stale airborne proof")
