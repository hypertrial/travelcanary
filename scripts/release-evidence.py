"""Check release artifacts without executing code from the replay archive."""

import hashlib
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
print("Replay archive hash and extraction verified")
