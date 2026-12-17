"""Single-writer, append-only source archive and recoverable private acquisition log."""

from __future__ import annotations

import csv
import fcntl
import hashlib
import json
import os
import re
import shutil
import sqlite3
import sys
import tempfile
from datetime import UTC, datetime
from pathlib import Path
from urllib.error import HTTPError

from . import flights, policy, reports, sources

ROOT = Path(__file__).resolve().parent.parent
DATA = Path(os.environ.get("TRAVELCANARY_DATA", ROOT / ".travelcanary/aviation")).absolute()
REGISTRY = json.loads((ROOT / "aviation/releases.json").read_text())
EXTRACT_SHA = "5873839bbb8c3bf72857bf9b8c61dd434781ba307a376a70c3525e3ae09f9813"
BASE_SHA = "1685594efe8c2de0c765f2dc9f14f6222ad4947bcb3fbb60f67504c33a980986"
LIMIT = 20 * 1024**3
CAP = {"report": 50_000_000, "flights": 150_000_000, "baseline": 500_000}
KINDS = ("report", "flights")
FIELDS = ("scheduled", "on_time", "cancelled", "diverted")
CAUSES = policy.FIVE


def now():
    return datetime.now(UTC).isoformat(timespec="seconds").replace("+00:00", "Z")


def digest(data):
    return hashlib.sha256(data).hexdigest()


def filehash(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def parser_key(kind, sha):
    """Reuse a parse only with the same interpreter, rules, locked dependencies and extractor."""
    parser = {"flights": "flights.py", "report": "reports.py"}[kind]
    components = [
        sys.version,
        filehash(ROOT / "aviation" / parser),
        filehash(ROOT / "aviation" / "policy.py"),
        filehash(ROOT / "uv.lock"),
    ]
    if kind == "report":
        executable = shutil.which("pdftotext")
        if not executable:
            raise ValueError("Missing pdftotext for report verification")
        components.append(filehash(Path(executable)))
    return f"parsed:{kind}:{sha}:{digest(canonical(components))}"


def canonical(value):
    return json.dumps(
        value, separators=(",", ":"), sort_keys=True, ensure_ascii=False, allow_nan=False
    ).encode()


def months(end, count):
    if not re.fullmatch(r"20\d\d-(0[1-9]|1[0-2])", end) or not 1 <= count <= 120:
        raise ValueError("Invalid date or backfill length")
    y, m = map(int, end.split("-"))
    return [f"{idx // 12:04d}-{idx % 12 + 1:02d}" for idx in range(y * 12 + m - count, y * 12 + m)]


def validate_input(row):
    month = row["month"]
    months(month, 1)
    policy.accepted(month)
    if not re.fullmatch(r"[A-Z][A-Z .&'-]{1,89}", row["carrier"]):
        raise ValueError("Unexpected carrier identity")
    for key in (*FIELDS, *CAUSES):
        if type(row[key]) is not int or not 0 <= row[key] <= 10_000_000:
            raise ValueError("Missing or out of range count")
        if key != "scheduled":
            pct = row[key + "_pct"]
            if not re.fullmatch(r"\d{1,3}\.\d{2}", pct) or int(pct.replace(".", "")) > 10000:
                raise ValueError("Invalid percentage")
    if not 1 <= row["page"] <= 200 or row["scheduled"] < sum(row[f] for f in FIELDS[1:]):
        raise ValueError("Invalid page or population")
    return row


def baseline(path):
    if filehash(path) not in {BASE_SHA, EXTRACT_SHA}:
        raise ValueError("Only the pinned research baseline is accepted as CSV")
    rows = {}
    with path.open(newline="") as f:
        for line in csv.DictReader(f):
            r = {key: int(line[key]) if key in (*FIELDS, *CAUSES) else line[key] for key in reports.FIELDS}
            r.update(month=line["month"], carrier=line["carrier"], page=int(line["page"]), url=line["url"])
            rows.setdefault(r["month"], []).append(validate_input(r))
    return rows


def safe_dir(path):
    if path.is_symlink() or path.resolve() != path.absolute():
        raise ValueError("Unsafe storage directory")
    path.mkdir(mode=0o700, parents=True, exist_ok=True)
    return path


class Store:
    def __init__(self, root=DATA):
        self.root = safe_dir(Path(root))
        self.private = safe_dir(self.root / "private")
        self.cache = safe_dir(self.root / "cache")
        self.objects = safe_dir(self.private / "originals")
        self.v2 = safe_dir(self.root / "public" / "aviation" / "v2")
        self.public = safe_dir(self.root / "public" / "aviation" / "v1")
        path = self.private / "state.sqlite3"
        if path.is_symlink() or (path.exists() and path.stat().st_nlink != 1):
            raise ValueError("Unsafe private database")
        self.lock = os.fdopen(
            os.open(self.private / "worker.lock", os.O_WRONLY | os.O_CREAT | os.O_NOFOLLOW, 0o600), "a"
        )
        fcntl.flock(self.lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        self.db = sqlite3.connect(path)
        self.db.row_factory = sqlite3.Row
        self.db.executescript("""
        CREATE TABLE IF NOT EXISTS editions (
          id INTEGER PRIMARY KEY,month TEXT,kind TEXT,sha TEXT,url TEXT,received TEXT,size INTEGER,
          normalized TEXT, UNIQUE(month,kind,sha));
        CREATE TABLE IF NOT EXISTS attempts (
          month TEXT,kind TEXT,checked TEXT,result TEXT,url TEXT,PRIMARY KEY(month,kind));
        CREATE TABLE IF NOT EXISTS timeline (
           event INTEGER PRIMARY KEY,edition INTEGER REFERENCES editions(id),url TEXT,observed TEXT);
        INSERT INTO timeline(edition,url,observed) SELECT id,url,received FROM editions
           WHERE NOT EXISTS (SELECT 1 FROM timeline WHERE edition=editions.id) ORDER BY id;
        CREATE TABLE IF NOT EXISTS settings (key TEXT PRIMARY KEY,value TEXT);
        """)
        columns = {r[1] for r in self.db.execute("pragma table_info(timeline)")}
        with self.db:
            if "origin" not in columns:
                self.db.execute("alter table timeline add column origin text default 'baseline'")
            if "reviewed_data" not in columns:
                self.db.execute("alter table timeline add column reviewed_data text")
        self.used = sum(p.stat().st_size for p in self.root.rglob("*") if not p.is_symlink() and p.is_file())

    def __enter__(self):
        return self

    def __exit__(self, *args):
        self.db.close()
        self.lock.close()

    def reserve(self, n):
        self.used = sum(p.stat().st_size for p in self.root.rglob("*") if not p.is_symlink() and p.is_file())
        if self.used + n + 16 * 1024**2 > LIMIT or shutil.disk_usage(self.root).free < n + 512 * 1024**2:
            raise OSError("Research storage budget exhausted")

    def setting(self, key, default=None):
        row = self.db.execute("SELECT value FROM settings WHERE key=?", (key,)).fetchone()
        return row[0] if row else default

    def set(self, key, value):
        with self.db:
            self.db.execute("INSERT OR REPLACE INTO settings VALUES (?,?)", (key, value))

    def record(self, m, k, url, result):
        with self.db:
            self.db.execute("INSERT OR REPLACE INTO attempts VALUES (?,?,?,?,?)", (m, k, now(), result, url))

    def editions(self, m, k):
        return list(
            self.db.execute(
                """
            SELECT e.id,e.month,e.kind,e.sha,e.size,COALESCE(t.reviewed_data,e.normalized) AS normalized,t.origin,t.url,t.observed AS received
            FROM timeline t JOIN editions e ON e.id=t.edition
            WHERE e.month=? AND e.kind=?
            AND ((e.kind='baseline' AND t.origin='baseline') OR
                 (e.kind!='baseline' AND t.origin IN ('operator-reviewed','download')))
            ORDER BY t.event DESC""",
                (m, k),
            )
        )

    def original(self, sha):
        if not re.fullmatch("[0-9a-f]{64}", sha):
            raise ValueError("Invalid digest")
        path = self.objects / sha
        if path.is_symlink() or not path.is_file() or path.stat().st_nlink != 1 or filehash(path) != sha:
            raise ValueError("Original missing or corrupt")
        return path

    def ingest(self, path, month=None, url="", *, origin="manual"):
        path = Path(path).absolute()
        kind = {".pdf": "report", ".zip": "flights", ".csv": "baseline"}.get(path.suffix.lower())
        if not kind or not path.is_file() or path.is_symlink() or path.stat().st_size > CAP[kind]:
            raise ValueError("Expected a bounded regular PDF, ZIP or pinned baseline CSV")
        if kind != "baseline":
            months(month or "", 1)
            policy.accepted(month)
            if origin not in {"download", "operator-reviewed"}:
                raise ValueError("Verify the file against the official source, then import with --reviewed")
        else:
            if month is not None or url:
                raise ValueError("The baseline CSV supplies its own months and source URLs")
            origin = "baseline"
        size = path.stat().st_size
        sha = filehash(path)
        target = self.objects / sha
        if url and (
            len(url) > 1024
            or not re.fullmatch(
                r"https://(?:www[.])?(?:transportation[.]gov|(?:transtats[.])?bts[.]gov)/[a-zA-Z0-9_./%()+~-]+",
                url,
            )
        ):
            raise ValueError("Expected a canonical public DOT or BTS permalink without query data")
        if kind == "report" and url and not url.startswith("https://www.transportation.gov/"):
            raise ValueError("Expected a report permalink")
        if target.is_symlink() or (target.exists() and (not target.is_file() or target.stat().st_nlink != 1)):
            raise ValueError("Unsafe archived file")
        # A known-good reimport may repair a damaged copy after parsing and hashing it anew.
        fresh = not target.exists() or filehash(target) != sha
        if fresh:
            self.reserve(size)
            with tempfile.NamedTemporaryFile(dir=self.cache, delete=False) as tmp:
                with path.open("rb") as stream:
                    shutil.copyfileobj(stream, tmp)
                tmp.flush()
                os.fsync(tmp.fileno())
            pending = Path(tmp.name)
        else:
            pending = self.original(sha)
        try:
            if filehash(pending) != sha:
                raise ValueError("Source changed during import")
            if kind == "baseline":
                values = baseline(pending)
            elif kind == "report":
                values = {month: [validate_input(r) for r in reports.parse(pending, month)]}
            else:
                values = {month: flights.parse(pending, month)}
            if not all(values.values()):
                raise ValueError("Source is empty")
            self.reserve(len(canonical(values)) * 3)
            if fresh:
                os.replace(pending, target)
        finally:
            if fresh:
                pending.unlink(missing_ok=True)
        for m, records in values.items():
            data = canonical(records).decode()
            previous = self.editions(m, kind)
            with self.db:
                self.db.execute(
                    "INSERT OR IGNORE INTO editions(month,kind,sha,url,received,size,normalized) VALUES(?,?,?,?,?,?,?)",
                    (m, kind, sha, url, now(), size, data),
                )
                edition = self.db.execute(
                    "SELECT id,normalized FROM editions WHERE month=? AND kind=? AND sha=?",
                    (m, kind, sha),
                ).fetchone()
                # Keep the initial parse and each reviewed replacement. Never silently
                # reinterpret a previously indexed hash with a new parser.
                accepted = next((e for e in previous if e["sha"] == sha), None)
                if accepted and accepted["normalized"] != data and origin != "operator-reviewed":
                    raise ValueError("Changed extraction requires an operator-reviewed import")
                if (
                    not previous
                    or previous[0]["normalized"] != data
                    or previous[0]["sha"] != sha
                    or previous[0]["url"] != url
                    or previous[0]["origin"] != origin
                ):
                    self.db.execute(
                        "INSERT INTO timeline(edition,url,observed,origin,reviewed_data) VALUES (?,?,?,?,?)",
                        (edition["id"], url, now(), origin, data if data != edition["normalized"] else None),
                    )
            if kind in KINDS:
                self.set(parser_key(kind, sha), digest(data.encode()))
            self.record(m, kind, url, "available")
        return sha

    def acquire(self, m, k, urls):
        result = "no reviewed URL"
        url = ""
        for url in urls:
            suffix = ".pdf" if k == "report" else ".zip"
            dest = self.cache / (m + suffix)
            try:
                self.reserve(2 * CAP[k])
                tag = sources.download(url, dest, CAP[k])
            except HTTPError as e:
                result = f"HTTP {e.code}"
                if e.code in (403, 429):
                    break
                continue
            except (OSError, ValueError) as e:
                result = "download failed (" + type(e).__name__ + ")"
                continue
            except Exception as e:
                result = "download failed (" + type(e).__name__ + ")"
                continue
            try:
                self.ingest(dest, m, url, origin="download")
                self.set(f"validator:{m}:{k}", json.dumps([url, filehash(dest), tag]))
                return "available"
            except Exception as exc:
                result = "invalid (" + type(exc).__name__ + ")"
                break
            finally:
                dest.unlink(missing_ok=True)
        self.record(m, k, url, result)
        return result

    def extend_window(self, end, requested=36):
        """Keep the launch sample and older backfilled months as the calendar advances."""
        previous = self.setting("end", max(REGISTRY))
        start = min(min(REGISTRY), months(previous, int(self.setting("count", "36")))[0])
        year, month = map(int, end.split("-"))
        year0, month0 = map(int, start.split("-"))
        span = 12 * (year - year0) + month - month0 + 1
        count = min(120, max(requested, 36, span))
        months(end, count)
        with self.db:
            self.db.executemany(
                "INSERT OR REPLACE INTO settings VALUES (?,?)", [("end", end), ("count", count)]
            )

    def backfill(self, count, refresh=False, daily=False):
        if daily and os.environ.get("TRAVELCANARY_FAST_DISCOVERY") == "true":
            sweep = self.setting("lastRevisionSweep")
            if (
                not sweep
                or not 0 <= (datetime.now(UTC) - datetime.fromisoformat(sweep)).total_seconds() < 7 * 86400
            ):
                refresh = True
                daily = False
        discovered = (
            sources.discover(strict=True)
            if (daily or refresh) and os.environ.get("TRAVELCANARY_FAST_DISCOVERY") == "true"
            else sources.discover()
        )
        catalog = {**REGISTRY, **discovered}
        self.set("unsupported", ",".join(sorted(m for m in discovered if m >= "2027-01")))
        ok = max(discovered, default="") >= max(REGISTRY) and not self.setting("unsupported")
        # Future policy changes must not move the visible window past reviewed releases.
        reviewed = max(m for m in catalog if "2023-01" <= m < "2027-01")
        previous = self.setting("end", reviewed)
        end = max(reviewed, previous) if previous < "2027-01" else reviewed
        self.extend_window(end, count)
        active_window = months(end, int(self.setting("count", "36")))
        window = months(end, count)
        if (daily or refresh) and os.environ.get("TRAVELCANARY_FAST_DISCOVERY") == "true":
            window = [m for m in active_window if m >= "2023-01"]
        if daily or refresh:
            ok = ok and max(discovered, default="") >= end
            if os.environ.get("TRAVELCANARY_FAST_DISCOVERY") == "true":
                ok = ok and all(m in discovered for m in active_window if m >= "2023-01")
            if ok:
                self.set("lastDiscovery", now())
        for m in reversed(window):
            for k in KINDS:
                if m < "2023-01":
                    self.record(m, k, "", "outside reviewed reporting rules")
                    continue
                urls = (
                    [catalog[m]]
                    if k == "report" and m in catalog
                    else sources.flight_urls(m)
                    if k == "flights"
                    else []
                )
                old = self.editions(m, k)
                if daily and m != end and not old and k == "flights" and m < window[-min(12, len(window))]:
                    continue
                if old and not refresh and not (daily and m == end) and old[0]["url"] in urls:
                    try:
                        self.original(old[0]["sha"])
                    except (OSError, ValueError):
                        pass
                    else:
                        continue
                result = self.acquire(m, k, urls)
                ok &= result == "available"
                print(m, k, result, flush=True)
        if ok and (daily or refresh):
            self.set("lastSuccess", now())
            if refresh:
                self.set("lastRevisionSweep", now())
        return ok
