#!/usr/bin/env python3
"""Check the public software citation and links in the research catalog offline."""

import re
import subprocess
from pathlib import Path
from urllib.parse import urlparse

ROOT = Path(__file__).resolve().parents[1]
NAME = "travelcanary"
name = "TravelCanary"
site = "https://travelcanary.org/"
cff = (ROOT / "CITATION.cff").read_text()
# This deliberately constrains the small, unversioned software citation; update the
# check along with the schema if the citation gains additional metadata.
expected = (
    f'cff-version: 1.2.0\ntype: software\ntitle: "{name}"\n'
    'message: "Use this citation for the software. See PAPERS.md for research citations and evidence."\n'
    "authors:\n  - name: Hypertrial Labs\n"
    f'repository-code: "https://github.com/hypertrial/{NAME}"\nurl: "{site}"\n'
)
if cff != expected:
    raise SystemExit("CITATION.cff does not match the reviewed software citation")
papers = (ROOT / "PAPERS.md").read_text()
if f"# {name} Research Citations" not in papers or "## Technical Reports" not in papers:
    raise SystemExit("PAPERS.md is missing its title or technical reports section")
links = re.findall(r"\]\(([^)]+)\)", papers)
if not links:
    raise SystemExit("PAPERS.md has no research links")
for link in links:
    url = urlparse(link)
    if url.scheme != "https" or not url.netloc or url.username or url.password:
        raise SystemExit(f"Invalid catalog link: {link}")
    prefix = f"/hypertrial/{NAME}/"
    if url.netloc == "github.com" and url.path.startswith(prefix):
        match = re.fullmatch(re.escape(prefix) + r"(?:blob|tree)/([0-9a-f]{40})/(.+)", url.path)
        if (
            not match
            or subprocess.run(
                ["git", "cat-file", "-e", f"{match[1]}:{match[2]}"], cwd=ROOT, check=False
            ).returncode
        ):
            raise SystemExit(f"Catalog GitHub link is not pinned to an existing path: {link}")
    if url.path.startswith("/papers/") and "No numbered report has been released yet." in papers:
        raise SystemExit("Empty report catalog must not link to an unreleased archive")
print("Software citation and catalog links validated (external URLs not fetched).")
