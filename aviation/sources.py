"""Discovery and bounded downloads from official DOT hosts."""

from __future__ import annotations

import html
import json
import logging
import os
import re
import tempfile
from datetime import date
from pathlib import Path
from urllib.parse import urljoin, urlparse
from urllib.request import HTTPRedirectHandler, Request, build_opener

ALLOWED = {"www.transportation.gov", "www.bts.gov", "www.transtats.bts.gov", "transtats.bts.gov"}
MAX_INDEX = 3_000_000
LOG = logging.getLogger(__name__)


class _OfficialRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        parsed = urlparse(newurl)
        if parsed.scheme != "https" or parsed.hostname not in ALLOWED or parsed.username or parsed.password:
            raise ValueError("unapproved redirect")
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def request_headers(url: str) -> dict[str, str]:
    """Request the actual source format, including on conditional reads."""
    path = urlparse(url).path.lower()
    if path.endswith(".pdf"):
        accept = "application/pdf"
    elif path.endswith(".zip"):
        # BTS returns 406 for ZIP-specific Accept values. Validate the archive on ingest.
        accept = "*/*"
    else:
        accept = "text/html,application/xhtml+xml"
    return {"User-Agent": "TravelCanary/1.0 research", "Accept": accept}


def _get(url: str, limit: int) -> bytes:
    parsed = urlparse(url)
    if parsed.scheme != "https" or parsed.hostname not in ALLOWED or parsed.username or parsed.password:
        raise ValueError("unapproved source URL")
    request = Request(url, headers=request_headers(url))
    with build_opener(_OfficialRedirect()).open(request, timeout=30) as response:
        final = urlparse(response.geturl())
        if final.scheme != "https" or final.hostname not in ALLOWED:
            raise ValueError("unapproved redirect")
        length = response.headers.get("Content-Length")
        if length and int(length) > limit:
            raise ValueError("source exceeds limit")
        body = response.read(limit + 1)
        if len(body) > limit:
            raise ValueError("source exceeds limit")
        return body


def download(url: str, dest: Path, max_bytes: int) -> str | None:
    if max_bytes < 1:
        raise ValueError("invalid size limit")
    parsed = urlparse(url)
    if parsed.scheme != "https" or parsed.hostname not in ALLOWED or parsed.username or parsed.password:
        raise ValueError("unapproved source URL")
    dest.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=dest.parent, prefix=".download-")
    try:
        request = Request(url, headers=request_headers(url))
        with (
            os.fdopen(fd, "wb") as out,
            build_opener(_OfficialRedirect()).open(request, timeout=30) as response,
        ):
            length = response.headers.get("Content-Length")
            if length and int(length) > max_bytes:
                raise ValueError("source exceeds limit")
            total = 0
            while chunk := response.read(1024 * 1024):
                total += len(chunk)
                if total > max_bytes:
                    raise ValueError("source exceeds limit")
                out.write(chunk)
            out.flush()
            os.fsync(out.fileno())
        os.replace(tmp, dest)
        # Bind the validator to the actual byte response, never a later HEAD.
        if response.geturl() == url and response.status == 200:
            return response.headers.get("ETag")
        return None
    finally:
        if os.path.exists(tmp):
            os.unlink(tmp)


def flight_url(month: str) -> str:
    if not re.fullmatch(r"20\d\d-(0[1-9]|1[0-2])", month):
        raise ValueError("invalid month")
    year, m = month.split("-")
    return (
        "https://www.transtats.bts.gov/PREZIP/On_Time_Reporting_Carrier_On_Time_Performance_1987_present_"
        + year
        + "_"
        + str(int(m))
        + ".zip"
    )


def flight_urls(month: str) -> list[str]:
    """Known official file-name revisions, newest spelling first."""
    current = flight_url(month)
    return [current, current.replace("1987_present", "(1987_present)")]


def discover(*, strict=False) -> dict[str, str]:
    """Find reports through official annual listings and detail pages.

    Use explicit delay periods or direct links to reviewed PDFs. A report
    publication month alone does not identify its flight-data month.
    """
    months = {
        name.lower(): i
        for i, name in enumerate(
            (
                "January",
                "February",
                "March",
                "April",
                "May",
                "June",
                "July",
                "August",
                "September",
                "October",
                "November",
                "December",
            ),
            1,
        )
    }
    reviewed = json.loads(Path(__file__).with_name("releases.json").read_text())
    direct = {url: month for month, url in reviewed.items()}
    found = {}

    def remember(month, url):
        if month in found and found[month] != url:
            raise ValueError(f"Conflicting report URLs for {month}")
        found[month] = url

    for year in range(date.today().year - 4, date.today().year + 1):
        index = f"https://www.transportation.gov/resources/individuals/aviation-consumer-protection/air-travel-consumer-reports-{year}"
        source = ""
        for annual_url in [index + "-0", index] if year == 2026 else [index]:
            try:
                source += _get(annual_url, MAX_INDEX).decode("utf-8", "replace")
            except (OSError, ValueError) as exc:
                if strict:
                    raise
                LOG.info("Annual index unavailable: %s", type(exc).__name__)
        for href, title in re.findall(
            r'<a\s+[^>]*href=["\']([^"\']+)["\'][^>]*>(.*?)</a>', source, re.IGNORECASE | re.DOTALL
        ):
            title = html.unescape(re.sub("<[^>]+>", " ", title))
            if "air travel consumer report" not in title.lower():
                continue
            page = urljoin(index, html.unescape(href))
            if urlparse(page).hostname not in ALLOWED or page == index:
                continue
            if urlparse(page).path.lower().endswith(".pdf"):
                if page in direct:
                    remember(direct[page], page)
                else:
                    # A named issue older than the study cannot cover a study month.
                    issue = re.match(
                        r"^([A-Za-z]+)\s+(20\d\d)\s+Air Travel Consumer Report", title.strip(), re.I
                    )
                    if issue and issue[1].lower() in months:
                        if f"{issue[2]}-{months[issue[1].lower()]:02d}" < min(reviewed):
                            continue
                    if year >= int(min(reviewed)[:4]):
                        raise ValueError("Unreviewed direct report link")
                continue
            try:
                detail = _get(page, MAX_INDEX).decode("utf-8", "replace")
            except (OSError, ValueError) as exc:
                if strict:
                    raise
                LOG.info("Report index unavailable: %s", type(exc).__name__)
                continue
            plain = html.unescape(re.sub("<[^>]+>", " ", detail))
            match = re.search(
                r"Flight\s+Delays\s*:\s*("
                + "|".join(months)
                + r")(?:(?:\s+and\s+|\s*/\s*)January\s*[-–]\s*\1)?\s+(20\d\d)\b",
                plain,
                re.IGNORECASE,
            )
            pdfs = {
                urljoin(page, html.unescape(x))
                for x in re.findall(r'href=["\']([^"\']+\.pdf(?:\?[^"\']*)?)["\']', detail, re.IGNORECASE)
                if "atcr" in x.lower()
            }
            if match:
                month = f"{match.group(2)}-{months[match.group(1).lower()]:02d}"
                if len(pdfs) != 1:
                    if strict or month >= min(reviewed):
                        raise ValueError(f"Ambiguous report PDFs for {month}")
                    continue
                remember(month, pdfs.pop())
    return found
