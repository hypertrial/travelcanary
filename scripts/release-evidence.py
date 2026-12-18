"""Check release artifacts without executing code from the replay archive."""

import hashlib
import json
import os
import re
import sys
import zipfile
from pathlib import Path

kit = Path(sys.argv[1])
destination = Path(sys.argv[2])
expected = kit.name.removesuffix(".zip")
if not re.fullmatch(r"[a-f0-9]{64}", expected) or hashlib.sha256(kit.read_bytes()).hexdigest() != expected:
    raise SystemExit("Replay kit filename or SHA-256 mismatch")
with zipfile.ZipFile(kit) as archive:
    entries = archive.infolist()
    if len(entries) > 10000 or sum(x.file_size for x in entries) > 512 * 1024**2:
        raise SystemExit("Replay kit exceeds extraction limits")
    names = [x.filename for x in entries]
    if len(names) != len(set(names)):
        raise SystemExit("Duplicate replay kit entry")
    for entry in entries:
        path = Path(entry.filename)
        if (
            path.is_absolute()
            or ".." in path.parts
            or "\\" in entry.filename
            or (entry.external_attr >> 16) & 0o170000 == 0o120000
        ):
            raise SystemExit("Unsafe replay kit entry")
    archive.extractall(destination)
manual = json.loads(Path(os.environ["TRAVELCANARY_RELEASE_ATTESTATION"]).read_text())
if manual.get("revision") != os.environ["TRAVELCANARY_RELEASE_SHA"]:
    raise SystemExit("Release attestation does not match the revision")
if manual.get("edition") != os.environ["TRAVELCANARY_RELEASE_EDITION"]:
    raise SystemExit("Release attestation does not match the local edition")
for key in (
    "visual",
    "performance",
    "screen_reader",
    "zoom",
    "touch",
    "multiarch_docker",
    "clean_native",
    "offline_demo",
    "rollback",
    "restore",
    "budget_pause",
    "failed_refresh",
    "scheduled_daily",
    "scheduled_weekly",
    "architecture_review",
    "code_review",
    "data_review",
    "security_review",
    "editorial_review",
    "final_verification",
    "owner_claim_approval",
):
    value = manual.get(key)
    if not isinstance(value, str) or not value.strip():
        raise SystemExit(f"Missing release evidence reference: {key}")
print("Replay archive hash and release evidence references verified")
