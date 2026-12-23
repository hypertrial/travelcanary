"""Reconstruct airport and reliability observations outside the original parser."""

import json
from pathlib import Path

from . import audit_airport, audit_tables
from .archive import canonical, digest, filehash
from .audit_compare import check_grid, table5_airports
from .audit_sources import WINDOW, original, save


def prepare_tables(recovery, output, manifest):
    output.mkdir(mode=0o700, parents=True, exist_ok=True)
    version = digest(
        canonical(
            [filehash(Path(m.__file__)) for m in (audit_airport, audit_tables)] + [filehash(Path(__file__))]
        )
    )
    for month in ["2024-04", *(m for m in WINDOW if m != "2024-04")]:
        pair = manifest[month]
        target = output / f"{month}.json"
        identity = {"version": version, "month": month, "sources": pair}
        if target.exists():
            saved = json.loads(target.read_bytes())
            if saved["inputs"] != identity or digest(canonical(saved["results"])) != saved["digest"]:
                raise ValueError(f"Stale table checkpoint {month}")
            continue
        pdf = original(recovery, pair["report"])
        archive = original(recovery, pair["flights"])
        cells = audit_airport.airport_cells(month, pdf, archive)
        names = sorted({c["carrier"] for c in cells if c["table"] == "2A" and c["carrier"] != "TOTAL"})
        check_grid(cells, set(names), table5_airports(pdf))
        rows = [{"carrier": name, "reliability": {}} for name in names]
        audit_tables.supplement(pdf, month, rows)
        results = {"cells": cells, "claims": {r["carrier"]: r["reliability"] for r in rows}}
        save(target, {"inputs": identity, "results": results, "digest": digest(canonical(results))})
        print("Airport tables", month, flush=True)
