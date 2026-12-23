"""Reconcile independently extracted groups and enforce complete airport cell coverage."""

import re
import subprocess
from collections import Counter
from itertools import product

from . import verify
from .audit_dot import reconstruct
from .flights import NAMES


def check_grid(cells, carriers, airports):
    keys = Counter(
        (x["table"], x["carrier"], x["detail"]["airport"], x["detail"]["time"], x["metric"]) for x in cells
    )
    selected = {k[2] for k in keys if k[0] == "2A"}
    if len(selected) != 30 or not selected <= airports:
        raise ValueError("Invalid 30-airport panel")
    slots = ["TOTAL", "2300-0559", *(f"{h:02d}00-{h:02d}59" for h in range(6, 23))]
    expected = set(product(["2A"], carriers | {"TOTAL"}, selected, [None], ["arrival_count", "arrival_pct"]))
    for table, metric in (("3", "arrival_pct"), ("4", "departure_pct")):
        expected.update(product([table], ["TOTAL"], selected | {"ALL30"}, slots, [metric]))
    expected.update(
        product(
            ["5"],
            ["TOTAL"],
            airports,
            [None],
            ["arrival_count", "arrival_pct", "departure_count", "departure_pct"],
        )
    )
    if Counter(expected) != keys:
        raise ValueError(
            f"Missing, duplicate or unexpected airport cells: {len(expected - keys.keys())} missing, {len(keys.keys() - expected)} unexpected"
        )


def table5_airports(pdf):
    text = subprocess.run(
        ["pdftotext", "-raw", str(pdf), "-"], check=True, capture_output=True, timeout=60
    ).stdout.decode()
    airports = [
        code
        for page in text.split("\f")
        if re.search(r"TABLE\s+5\.\s+ON-TIME ARRIVAL", page, re.I)
        for code in re.findall(r"\(([A-Z]{3})\)", page)
    ]
    if not airports or len(airports) != len(set(airports)):
        raise ValueError("Ambiguous table 5 airport inventory")
    return set(airports)


def reconcile(flights, checks):
    if set(flights) != set(checks):
        raise ValueError("Flight populations differ")
    for name, row in flights.items():
        independent = checks[name]
        for field in (
            "scheduled",
            "cancelled",
            "diverted",
            "on_time",
            "unknown",
            "eligibleLate",
            "allocation_zero",
        ):
            other = {"eligibleLate": "late", "allocation_zero": "cause_zero"}.get(field, field)
            if row[field] != independent[other]:
                raise ValueError(f"Independent {field} differs for {name}")
        if (
            sum(independent[k] for k in ("cancelled", "diverted", "on_time", "late", "unknown"))
            != row["scheduled"]
        ):
            raise ValueError("Flight population not conserved")
        for rule, counts in independent["checks"].items():
            if sum(counts.values()) != row["scheduled"] or any(
                counts[k] != row["checks"].get(rule, {}).get(k, 0) for k in ("pass", "fail", "unknown")
            ):
                raise ValueError(f"Inconsistent {rule} for {name}")


def compare(parsed, checked, tables, extra, airports):
    month = parsed["month"]
    flights = parsed["flights"]
    reports = parsed["reports"]
    reconcile(flights, checked["groups"])
    names = set(flights)
    if set(tables["claims"]) != names or set(extra) != names:
        raise ValueError("Carrier groups differ across tables")
    check_grid(tables["cells"], names, airports)
    cells = []
    pages = {}
    for row in reports:
        carrier = row["carrier"]
        old = row["reliability"]
        for key, value in tables["claims"][carrier].items():
            if key in old and old[key] != value and not key.endswith("_source_status"):
                raise ValueError("Supplemental PDF claims disagree")
            old[key] = value
        pages[carrier] = {"7A": row["page"], "6A": old.get("cancelled_page"), "1A": old.get("on_time_page")}
        for table, label in (("1A", "on_time"), ("6A", "cancelled")):
            value = old.get(label + "_airports")
            count = extra[carrier]["airports"]
            cells.append(
                dict(
                    table=table,
                    carrier=carrier,
                    metric="airports",
                    published=value,
                    computed=count,
                    status="UNAVAILABLE" if value is None else "SAT" if count == value else "UNSAT",
                    detail={"population": "distinct origins and destinations"},
                )
            )
    cells.extend(reconstruct(month, reports, flights))
    models = {}
    for row, answers in zip(reports, verify.evaluate(reports), strict=True):
        if any(a["status"] not in ("SAT", "UNSAT") for a in answers.values()):
            raise ValueError("Inconclusive verifier")
        models[row["carrier"]] = answers
    for cell in cells:
        cell["detail"]["page"] = pages[cell["carrier"]][cell["table"]]
    exceptions = []
    for event in checked["exceptions"]:
        name = NAMES[event["carrier"]]
        outcome, delay, elapsed, cause = event["sql"]
        issues = [
            f"{rule}_{status}"
            for rule, status in zip(("delay", "elapsed", "cause"), (delay, elapsed, cause), strict=True)
            if status in ("fail", "unknown")
        ]
        if outcome == "unknown":
            issues.append("unclassified")
        if event["fields"]["DivAirportLandings"] == 9 and outcome != "cancelled":
            issues.append("conditional_return_conflict")
        if issues:
            exceptions.append({**event, "issues": issues, "name": name})
    return {
        "month": month,
        "sources": parsed["sources"],
        "carrierDirective": parsed["directive"],
        "reportingDirective": 31 if month < "2025-01" else parsed["directive"],
        "groups": checked["groups"],
        "extra": extra,
        "exceptions": exceptions,
        "models": models,
        "cells": cells + tables["cells"],
    }
