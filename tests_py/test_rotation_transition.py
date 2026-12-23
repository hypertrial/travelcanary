import csv

import pytest

from scripts.rotation_transition import evidence, generate, reconcile


@pytest.fixture
def rows():
    return [
        ("a", "2026-04-21", "AS", "HNL", "OGG", "N123AS"),
        ("b", "2026-04-22", "AS", "HNL", "OGG", "N123HA"),
        ("c", "2026-04-22", "AS", "HNL", "JHM", "N456HA"),
        ("d", "2026-04-22", "AA", "LAX", "HNL", None),
    ]


def test_reconcile_requires_all_groups(tmp_path, rows):
    path = tmp_path / "daily_routes.csv"
    with path.open("w", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(["date", "carrier", "origin", "destination", "scope", "suffix", "records"])
        writer.writerows(
            [
                ["2026-04-21", "AS", "HNL", "OGG", "interisland", "AS", 1],
                ["2026-04-22", "AS", "HNL", "OGG", "interisland", "HA", 1],
                ["2026-04-22", "AS", "HNL", "JHM", "interisland", "HA", 1],
                ["2026-04-22", "AA", "LAX", "HNL", "one_island", "missing", 1],
            ]
        )
    assert reconcile(rows, path) == 4
    with path.open("a") as f:
        f.write("2026-04-22,AA,LAX,HNL,one_island,missing,1\n")
    with pytest.raises(ValueError, match="duplicate"):
        reconcile(rows, path)


def test_evidence_keeps_absent_and_unreported_distinct(rows):
    results = {"details": [["0421", "a", "N123AS", [["abc123", "N123HA"]], "before", "suffix"]]}
    got = evidence(rows, results)
    assert got["2026-04-21"]["suffix"] == 1
    assert got["2026-04-22"]["denominator"] == 1
    assert got["2026-04-22"]["not_in_results"] == 1
    assert generate(rows)[1] == 3
    results["details"].append(results["details"][0])
    with pytest.raises(ValueError, match="duplicate"):
        evidence(rows, results)


def test_proof_represents_unexpected_suffix(rows):
    rows[0] = (*rows[0][:-1], None)
    proof, count = generate(rows)
    assert count == 3
    assert "⟨0, 2⟩" in proof


def test_lean_accepts_flip_and_rejects_bad_or_missing_day(tmp_path, rows):
    import os
    import subprocess
    from pathlib import Path

    from scripts.rotation_transition import MODEL

    lean = next((Path(__file__).resolve().parents[1] / ".tools/lean").glob("lean-4.35.0-*/bin/lean"), None)
    if lean is None:
        pytest.skip("local Lean toolchain unavailable")
    subprocess.run([str(lean), "-o", str(tmp_path / "Transition.olean"), str(MODEL)], check=True)
    env = dict(os.environ, LEAN_PATH=str(tmp_path))
    proof = tmp_path / "Observed.lean"

    def check(sample):
        proof.write_text(generate(sample)[0])
        return subprocess.run([str(lean), str(proof)], env=env, capture_output=True, timeout=60)

    assert check(rows).returncode == 0
    invalid = list(rows)
    invalid[0] = (*invalid[0][:-1], "N123HA")
    assert check(invalid).returncode != 0
    assert check(rows[1:]).returncode != 0
