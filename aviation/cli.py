"""Local operator entrypoint. Network access is explicit and never triggered by the viewer."""

import argparse
import json
import re
import shutil
import subprocess
import sys
import zipfile
from collections import Counter
from pathlib import Path

from . import reports, sources, verify
from .archive import CAP, DATA, LIMIT, REGISTRY, ROOT, Store, months
from .publish import latest, publish


def infer_month(path):
    name = path.name
    match = re.search(r"(20\d\d)[_-](\d{1,2})\.zip$", name, re.I)
    if match:
        return f"{match[1]}-{int(match[2]):02d}"
    if (
        path.suffix.lower() == ".pdf"
        and path.is_file()
        and not path.is_symlink()
        and path.stat().st_size <= CAP["report"]
    ):
        text = subprocess.run(
            ["pdftotext", "-f", "1", "-l", "1", str(path.resolve()), "-"],
            timeout=15,
            capture_output=True,
            text=True,
            check=True,
        ).stdout.upper()
        found = re.search(r"FLIGHT\s+DELAYS\s*1?\s*(" + "|".join(reports.MONTHS) + r")\s+(20\d\d)", text)
        if found:
            return f"{found[2]}-{reports.MONTHS.index(found[1]) + 1:02d}"
    raise ValueError("Specify the flight month with --month YYYY-MM")


def summarize(publication):
    rows = publication["rows"]
    print(f"{len(rows)} carrier-months • {sum(r['scheduled'] for r in rows):,} scheduled operations")
    for policy in verify.POLICIES:
        print(policy, dict(Counter(r["checks"][policy] for r in rows)))
    for key in ("report", "flights"):
        print(key, dict(Counter(r[key] for r in publication["coverage"])))
    if (
        not rows
        or len(publication["coverage"]) < 36
        or any(c["report"] != "available" or c["flights"] != "available" for c in publication["coverage"])
    ):
        print("Historical study incomplete. Supplied extracts have independent coverage labels.")
    print("Replay kit:", DATA / "public/aviation/v1/assets" / publication["kit"].split("/")[-1])


def doctor(offline):
    failed = False
    for name in ("node", "npm", "uv", "pdftotext", "zstd"):
        path = shutil.which(name)
        print(name, path or "missing")
        failed |= not path
    print("Lean reference:", verify.LEAN.is_file())
    failed |= not verify.LEAN.is_file()
    print(
        "Disk free:",
        shutil.disk_usage(ROOT).free // 1024**3,
        "GiB. Research limit:",
        LIMIT // 1024**3,
        "GiB.",
    )
    if not offline:
        from urllib.request import Request, build_opener

        for url in (REGISTRY[max(REGISTRY)], sources.flight_url(max(REGISTRY))):
            try:
                with build_opener(sources._OfficialRedirect()).open(
                    Request(url, method="HEAD"), timeout=12
                ) as response:
                    print(url, response.status)
            except OSError as exc:
                print(url, "unavailable:", type(exc).__name__)
    return int(failed)


def main():
    parser = argparse.ArgumentParser(
        prog="travelcanary", description="Manual aviation research worker and loopback viewer"
    )
    commands = parser.add_subparsers(dest="command", required=True)
    for name in ("status", "audit", "refresh", "prove", "setup", "serve"):
        commands.add_parser(name)
    commands.add_parser("doctor").add_argument("--offline", action="store_true")
    commands.add_parser("backfill").add_argument(
        "--months", type=int, default=36, choices=range(1, 121), metavar="1..120"
    )
    imp = commands.add_parser("import")
    imp.add_argument("path", type=Path)
    imp.add_argument("--month")
    imp.add_argument(
        "--reviewed",
        action="store_true",
        help="Attest that this PDF or ZIP is the unmodified official edition",
    )
    imp.add_argument("--url", default="", help="Reviewed official permalink, without query string")
    commands.add_parser("replay").add_argument("path", type=Path)
    a = parser.parse_args()
    if a.command == "doctor":
        return doctor(a.offline)
    if a.command == "prove":
        verify.controls()
        return 0
    if a.command == "replay":
        files = sorted(a.path.glob("*.json")) if a.path.is_dir() else [a.path]
        if not files:
            raise ValueError("No evidence records")
        print(
            f"Replayed {verify.replay(files, complete=a.path.is_dir())} observation(s) with Z3, Lean and rational arithmetic."
        )
        return 0
    if a.command in ("setup", "serve"):
        raise ValueError("Run through bin/travelcanary")
    with Store() as store:
        if a.command == "status":
            print(f"Research storage {store.used:,} of {LIMIT:,} bytes")
            if store.setting("last_inconclusive"):
                print("Most recent withheld checker result:", store.setting("last_inconclusive"))
            if (store.public / "latest.json").is_file():
                summarize(latest(store))
            else:
                print("No publication yet.")
            for m in months(store.setting("end", max(REGISTRY)), int(store.setting("count", "36"))):
                attempts = store.db.execute(
                    "SELECT kind, result FROM attempts WHERE month=? ORDER BY kind", (m,)
                )
                print(m, " | ".join(f"{s[0]} {s[1]}" for s in attempts) or "not attempted")
            return 0
        if a.command == "import":
            month = a.month
            if not month and a.path.suffix.lower() != ".csv":
                month = infer_month(a.path)
            if month:
                months(month, 1)
            print(
                "Source SHA-256",
                store.ingest(a.path, month, a.url, origin="operator-reviewed" if a.reviewed else "manual"),
            )
            if month and month > store.setting("end", max(REGISTRY)):
                store.set("end", month)
        if a.command in ("backfill", "refresh"):
            store.backfill(getattr(a, "months", 36), refresh=a.command == "refresh")
        summarize(publish(store))
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (
        OSError,
        zipfile.BadZipFile,
        ValueError,
        KeyError,
        subprocess.SubprocessError,
        RuntimeError,
        json.JSONDecodeError,
    ) as exc:
        sys.exit(f"TravelCanary • {exc}")
