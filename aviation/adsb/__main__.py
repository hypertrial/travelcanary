"""Reproduce the 2026 study locally, leaving original evidence untouched."""

import argparse
import tempfile
from pathlib import Path

from .archive import rows, verify
from .reconstruct import analyze, write
from .source import airport_locations, cases
from .summary import summarize


def data_root(path):
    if not path.is_absolute():
        raise ValueError("Supply an absolute private data directory")
    root = path.resolve(strict=True)
    repo = Path(__file__).resolve().parents[2]
    adsb = root / "adsb"
    if (
        root.is_relative_to(repo)
        or adsb.resolve().is_relative_to(repo)
        or adsb.is_symlink()
        or not adsb.is_dir()
    ):
        raise ValueError("Expected a separate private data directory outside the checkout")
    return root


def compare(out, baseline):
    for name in ["summary.csv", "comparison.csv"]:
        actual = rows(out / name)
        expected = rows(baseline / name)
        if expected != actual:
            index = next(
                (
                    i
                    for i, (left, right) in enumerate(zip(expected, actual, strict=False), 1)
                    if left != right
                ),
                min(len(expected), len(actual)) + 1,
            )
            raise ValueError(f"{name} differs from prior analysis at data row {index}")


def run(root, full=False, check=False):
    root = data_root(root)
    base = root / "adsb"
    cohort = cases(root)
    airports = airport_locations(base / "2026-06-expanded")
    archives, audit = verify(base, cohort, full)
    out = Path(tempfile.mkdtemp(prefix="replay-", dir=base))
    print(f"Private replay directory: {out}", flush=True)
    write(out / "inventory", "folder release parts bytes trace_files unreadable candidates", audit)
    analyze(cohort, archives, airports, out)
    summarize(cohort, archives, airports, out)
    if check:
        compare(out, base / "2026-03-10")
    print(
        f"Checked {sum(len(x) for x in archives.values())} candidates across {len(audit)} releases. "
        f"Unreadable members recorded: {sum(x[5] for x in audit)}."
    )
    print("Full archive scan" if full else "Indexed byte verification only")
    if check:
        print("Flight and event tables match the prior analysis.")
    return out


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data-root", required=True, type=Path)
    parser.add_argument(
        "--full-scan", action="store_true", help="Rehash split archives and rescan every trace"
    )
    parser.add_argument(
        "--compare", action="store_true", help="Require agreement with saved summary and event tables"
    )
    args = parser.parse_args()
    run(args.data_root, args.full_scan, args.compare)
