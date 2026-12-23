"""Recompute the operating-carrier totals using exact fractions."""

import re
import subprocess
from fractions import Fraction

from .audit_dot import reconstruct
from .flights import CAUSES
from .reports import FIELDS


def totals(pdf, parsed):
    raw = parsed["flights"]
    pages = subprocess.check_output(["pdftotext", "-layout", str(pdf), "-"], timeout=60).decode().split("\f")
    page = parsed["reports"][0]["page"]
    matches = re.findall(r"^\s*TOTAL[ \t]+([\d., \t]+)$", pages[page - 1], re.M)
    fields = [line.replace(",", "").split() for line in matches]
    candidates = [f for f in fields if len(f) == len(FIELDS)]
    if len(candidates) != 1:
        return [
            dict(
                carrier="TOTAL",
                table="7A",
                metric=f,
                published=None,
                computed=None,
                status="UNAVAILABLE",
                detail={"page": page},
            )
            for f in FIELDS
        ]
    row = {k: (v if k.endswith("_pct") else int(v)) for k, v in zip(FIELDS, candidates[0], strict=True)}
    row.update(month=parsed["month"], carrier="TOTAL")
    combined = {
        key: sum(g[key] for g in raw.values())
        for key in ("scheduled", "on_time", "diverted", "cancelled", "unknown", "allocation_incomplete")
    }
    combined["checks"] = {}
    combined["allocation"] = {c: str(sum(Fraction(g["allocation"][c]) for g in raw.values())) for c in CAUSES}
    for key in ("allocation_flight_rounded", "allocation_airport_rounded"):
        combined[key] = {c: sum(g[key][c] for g in raw.values()) for c in CAUSES}
    cells = [x for x in reconstruct(parsed["month"], [row], {"TOTAL": combined}) if x["table"] == "7A"]
    for cell in cells:
        cell["detail"].update(page=page, population="All reporting operating carriers")
    return cells
