"""Rebuild or check the private, 40-day rotation trace inventory.

Verification checks release metadata and every retained trace against its receipt;
it does not rescan or rehash the original split archives. Extraction of a missing
calendar day performs the full source hash and archive scan in rotation_raw.
"""

import argparse
import json
import os
import threading
from pathlib import Path

from scripts import rotation_raw

# UTC dates, selected trace counts, and unreadable source member counts from the
# existing extraction receipts. Broad days predate tail-list recording.
INVENTORY = {
    "0101": (306, 0),
    "0201": (164, 1),
    "0301": (1057, 0),
    "0302": (1065, 0),
    "0303": (1062, 0),
    "0305": (1062, 0),
    "0306": (1067, 0),
    "0307": (1059, 0),
    "0309": (1062, 0),
    "0310": (1052, 0),
    "0311": (311, 0),
    "0313": (306, 0),
    "0314": (308, 0),
    "0322": (310, 0),
    "0324": (318, 0),
    "0325": (307, 1),
    "0326": (310, 0),
    "0328": (309, 0),
    "0331": (320, 0),
    "0401": (315, 1),
    "0403": (311, 0),
    "0404": (308, 0),
    "0406": (312, 0),
    "0407": (312, 0),
    "0408": (311, 0),
    "0409": (309, 0),
    "0410": (305, 0),
    "0411": (304, 0),
    "0412": (306, 0),
    "0417": (315, 0),
    "0418": (303, 0),
    "0421": (314, 0),
    "0423": (309, 0),
    "0424": (313, 0),
    "0425": (307, 0),
    "0427": (312, 0),
    "0428": (303, 0),
    "0718": (328, 0),
    "1004": (308, 0),
    "1005": (317, 0),
}
BROAD = frozenset("0301 0302 0303 0305 0306 0307 0309 0310".split())
EXTRA = frozenset(("0101", "0201"))


def run(adsb, extra, work, output, extract=False):
    tails, _ = rotation_raw.population(work)
    if extract:
        output.mkdir(mode=0o700, parents=True, exist_ok=True)
    if not output.is_dir():
        raise ValueError(f"Missing inventory directory: {output}")
    temporary = sorted(p.name for p in output.iterdir() if p.is_dir() and p.name.startswith("."))
    if temporary:
        print(f"Excluded incomplete private directories: {temporary}")
    unexpected = {p.name for p in output.iterdir()} - set(INVENTORY) - set(temporary)
    if unexpected:
        raise ValueError(f"Unexpected inventory entries: {sorted(unexpected)}")
    budget = [sum(p.stat().st_size for p in output.rglob("*") if p.is_file())]
    if budget[0] > rotation_raw.LIMIT:
        raise ValueError("Existing output exceeds 15 GB limit")
    lock = threading.Lock()
    for day, (selected, unreadable) in INVENTORY.items():
        source = extra if day in EXTRA else adsb
        broad = day in BROAD
        if not rotation_raw.completed(source, output, day, tails, broad):
            if not extract:
                raise ValueError(f"Missing inventory date: {day}")
            rotation_raw.extract_day(source, output, day, tails, budget, lock, broad)
            rotation_raw.completed(source, output, day, tails, broad)
        receipt = json.loads((output / day / "receipt.json").read_text())
        if (len(receipt["selected"]), len(receipt["unreadable"])) != (selected, unreadable):
            raise ValueError(f"Inventory count mismatch: {day}")
    print(
        f"Verified {len(INVENTORY)} UTC dates; {sum(x[0] for x in INVENTORY.values())} retained traces; "
        f"{sum(x[1] for x in INVENTORY.values())} unreadable source members."
    )
    print(
        "Release metadata and retained files checked; source archives were not rehashed or rescanned during verification."
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("adsb", type=Path, help="main private ADS-B source root")
    parser.add_argument("extra", type=Path, help="private January/February source root")
    parser.add_argument("work", type=Path, help="private rotation work directory")
    parser.add_argument("output", type=Path, help="private raw trace inventory")
    parser.add_argument("--extract", action="store_true", help="extract missing days from source archives")
    args = parser.parse_args()
    os.umask(0o077)
    run(args.adsb, args.extra, args.work, args.output, args.extract)


if __name__ == "__main__":
    main()
