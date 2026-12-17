"""Only skip a daily restoration on complete, strongly validated inputs."""

import json
import re
import sys
from datetime import UTC, datetime
from urllib.error import HTTPError
from urllib.parse import urlparse
from urllib.request import Request, build_opener

from . import sources
from .archive import REGISTRY, Store, months


def strong(tag):
    return isinstance(tag, str) and re.fullmatch(r'"[!#-~]{1,256}"', tag) is not None


def unchanged(url, tag):
    parsed = urlparse(url)
    if (
        not strong(tag)
        or parsed.scheme != "https"
        or parsed.hostname not in sources.ALLOWED
        or parsed.username
        or parsed.password
    ):
        return False
    req = Request(url, headers={"If-None-Match": tag, "User-Agent": "TravelCanary/1.0 research"})
    try:
        with build_opener(sources._OfficialRedirect()).open(req, timeout=30):
            return False
    except HTTPError as exc:
        with exc:
            return exc.code == 304 and exc.geturl() == url and exc.headers.get("ETag") == tag


def inventory(store):
    end = store.setting("end")
    window = months(end, int(store.setting("count")))
    if len(window) < 36 or end >= "2027-01" or store.setting("unsupported"):
        raise ValueError("Incomplete or unsupported window")
    reports = {}
    latest = {}
    for month in window:
        for kind in ("report", "flights"):
            rows = store.editions(month, kind)
            if not rows and kind == "flights" and month < window[-12]:
                continue
            if not rows:
                raise ValueError("Coverage gap")
            row = rows[0]
            if kind == "report":
                reports[month] = row["url"]
            if month == end:
                url, digest, tag = json.loads(store.setting(f"validator:{month}:{kind}", "null") or "null")
                if (
                    row["origin"] != "download"
                    or url != row["url"]
                    or digest != row["sha"]
                    or not strong(tag)
                ):
                    raise ValueError("No bound validator")
                latest[kind] = [url, digest, tag]
    return dict(end=end, reports=reports, latest=latest, sweep=store.setting("lastRevisionSweep"))


def matches(data, discovered):
    sweep = datetime.fromisoformat(data["sweep"])
    if not 0 <= (datetime.now(UTC) - sweep).total_seconds() < 7 * 86400:
        return False
    end = data["end"]
    if end >= "2027-01" or max(discovered, default="") != end or max(REGISTRY) > end:
        return False
    reports = data["reports"]
    catalog = discovered
    if (
        len(reports) < 36
        or set(reports) != set(months(end, len(reports)))
        or any(catalog.get(m) != url for m, url in reports.items())
    ):
        return False
    for kind, expected in (("report", reports[end]), ("flights", sources.flight_url(end))):
        url, digest, tag = data["latest"][kind]
        if (
            url != expected
            or not re.fullmatch("[a-f0-9]{64}", digest)
            or not strong(tag)
            or not unchanged(url, tag)
        ):
            return False
    return True


if __name__ == "__main__":
    if sys.argv[1] == "inventory":
        with Store() as store:
            print(json.dumps(inventory(store)))
    else:
        sys.exit(0 if matches(json.load(sys.stdin), sources.discover(strict=True)) else 1)
