#!/usr/bin/env python3
"""Stage unapproved candidate attachments; never publish them."""

import argparse
import hashlib
import importlib.util
import shutil
from pathlib import Path

spec = importlib.util.spec_from_file_location(
    "verify_release", Path(__file__).resolve().with_name("verify_release.py")
)
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)
replay = module.replay


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--evidence", required=True, type=Path)
    p.add_argument("--output", required=True, type=Path, help="new directory")
    a = p.parse_args()
    if a.evidence.is_symlink() or not a.evidence.is_file():
        p.error("evidence must be a regular, non-symlink file")
    if not 0 < a.evidence.stat().st_size <= module.LIMIT:
        p.error("invalid evidence size")
    a.output.mkdir(exist_ok=False)
    try:
        target = a.output / "evidence.zip"
        shutil.copyfile(a.evidence, target)
        if not 0 < target.stat().st_size <= module.LIMIT:
            raise ValueError("invalid evidence size")
        replay(target)
        sha = hashlib.sha256(target.read_bytes()).hexdigest()
        sums = f"{sha}  evidence.zip\n".encode("ascii")
        (a.output / "SHA256SUMS").write_bytes(sums)
    except BaseException:
        shutil.rmtree(a.output)
        raise
    print("Unapproved SHA256SUMS SHA-256:", hashlib.sha256(sums).hexdigest())
    print("Review both files and approve their digest independently; this command does not publish.")


if __name__ == "__main__":
    main()
