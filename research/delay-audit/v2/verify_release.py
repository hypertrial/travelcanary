#!/usr/bin/env python3
"""Verify edition 2 against the unchanged edition 1 scientific evidence."""

import importlib.util
import sys
from pathlib import Path

spec = importlib.util.spec_from_file_location(
    "delay_audit_v1", Path(__file__).resolve().parents[1] / "v1" / "verify_release.py"
)
base = importlib.util.module_from_spec(spec)
spec.loader.exec_module(base)
base.TAG = "paper-tc-2026-001-v2"
EVIDENCE_SHA = "cc56964110d2b524f4f66577cb9a20b26098bc7bc2f95b9b92285f9421ec7bc3"
_original_check_sums = base.check_sums


def check_sums(data, trusted):
    evidence_sha = _original_check_sums(data, trusted)
    base.require(evidence_sha == EVIDENCE_SHA, "evidence differs from edition 1")
    return evidence_sha


base.check_sums = check_sums
LIMIT = base.LIMIT


_original_replay = base.replay


def replay(archive):
    base.require(base.digest(archive.read_bytes()) == EVIDENCE_SHA, "evidence differs from edition 1")
    _original_replay(archive)


# Preparation and both verification modes share the same archive pin.
base.replay = replay

if __name__ == "__main__":
    try:
        base.main()
    except (ValueError, OSError, KeyError, TypeError, base.subprocess.SubprocessError, base.zipfile.BadZipFile) as exc:
        print(f"Verification failed: {exc}", file=sys.stderr)
        sys.exit(1)
