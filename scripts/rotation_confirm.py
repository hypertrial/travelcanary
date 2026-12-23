"""Synthetic-only prospective aggregation of normalized JSONL records.

Each line is one object, sorted strictly by (date, kind, id), with an ISO local
service date, kind and nonempty source identity. The normalizer must retain all
eligible records and establish source identity, eligibility, matching, complete
clock choices and fixed prior-year benchmarks independently. No raw 2027 layout
is supported here. Records are:

* calendar: exactly one record per local date, id "coverage", attesting that
  the normalizer accounted for that date (including zero-observation dates).
* tracking: cohort primary/control/ha; status one of missing_day,
  unmatched_callsign, nonunique_address, competing_registration, matched_suffix,
  matched_same, matched_other. Every leg has a canonical uppercase US
  reported_registration; primary/control require N + numeric stem + AS.
  Matched records also require observed_registration. Their status must agree
  with the registrations: literal equality is matched_same, identical numeric
  stem AS-to-HA is matched_suffix, and all other matches are matched_other.
  Unmatched records must omit observed_registration or set it to null. Only
  uniquely matched records enter the denominator; primary/control numerators
  count suffix matches, while the HA cohort counts literal matches.
* cap: completed boolean, late_minutes, caps (all feasible nonnegative caps,
  empty if the predecessor range is incomplete), locations (one per cap,
  continuous/gap/unknown). Primary requires every location continuous.
* flight: status completed/cancelled/diverted; completed records have
  integer observed_delay, departure_delay, actual_duration, prior_n and, when
  matched, benchmarks in tenths of a minute (allowing interpolation noise) mapping prior_median, p10, p90, peer_median and prior_actual_median
  to numbers or null. Benchmark matching and the 20-record cutoff are external.

Input must be synthetic and cannot establish confirmation, coverage or source
validity. Lock and receipts are checked but their metadata are not evidence of
blindness. Output is written only into a new private directory outside the repo.
"""

import argparse
import calendar
import json
import math
import os
import re
from collections import Counter
from datetime import date
from pathlib import Path

from scripts.rotation_prospective import MONTHS, ROOT, eligibility, simultaneous_intervals, verify_lock

STATUSES = (
    "missing_day",
    "unmatched_callsign",
    "nonunique_address",
    "competing_registration",
    "matched_suffix",
    "matched_same",
    "matched_other",
)
BENCHMARKS = ("prior_median", "p10", "p90", "peer_median", "prior_actual_median")
MAX_LINE = 1024 * 1024
REGISTRATION = re.compile(r"N[1-9][A-Z0-9]{0,4}\Z")
AS_SUFFIX = re.compile(r"N[1-9][0-9]{0,2}AS\Z")
MATCHED = ("matched_suffix", "matched_same", "matched_other")


def tracking_status(row, cohort, status):
    reported = row.get("reported_registration")
    observed = row.get("observed_registration")
    if not isinstance(reported, str) or not REGISTRATION.fullmatch(reported):
        raise ValueError("invalid reported registration")
    if cohort in ("primary", "control") and not AS_SUFFIX.fullmatch(reported):
        raise ValueError("ineligible AS suffix registration")
    if status not in MATCHED:
        if observed is not None:
            raise ValueError("unmatched record has observed registration")
        return
    if not isinstance(observed, str) or not REGISTRATION.fullmatch(observed):
        raise ValueError("invalid observed registration")
    expected = (
        "matched_same"
        if observed == reported
        else "matched_suffix"
        if AS_SUFFIX.fullmatch(reported) and observed == reported[:-2] + "HA"
        else "matched_other"
    )
    if status != expected:
        raise ValueError("tracking status disagrees with registrations")


def number(value, name, minimum=None):
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
        raise ValueError(f"invalid {name}")
    if minimum is not None and value < minimum:
        raise ValueError(f"invalid {name}")
    return value


def integer(value, name, minimum=None):
    if type(value) is not int or (minimum is not None and value < minimum):
        raise ValueError(f"invalid {name}")
    return value


def benchmark_tenths(value, name):
    number(value, name, 0)
    scaled = value * 10
    if not math.isfinite(scaled):
        raise ValueError(f"invalid {name}")
    rounded = round(scaled)
    if not math.isclose(scaled, rounded, rel_tol=0, abs_tol=1e-7):
        raise ValueError(f"invalid {name}: benchmark must be in tenths")
    return rounded


def all_dates():
    return [
        date(y, m, d).isoformat()
        for month in MONTHS
        for y, m in [map(int, month.split("-"))]
        for d in range(1, calendar.monthrange(y, m)[1] + 1)
    ]


def aggregate(records, draws=20000, seed=20261222):
    """Consume ordered normalized records with memory bounded by dates and categories."""
    days = {day: [[0, 0] for _ in range(3)] for day in all_dates()}
    tracking = {
        cohort: Counter({status: 0 for status in STATUSES}) for cohort in ("primary", "control", "ha")
    }
    cap = Counter(
        {
            key: 0
            for key in (
                "records",
                "not_completed_positive",
                "incomplete_range",
                "primary_denominator",
                "primary_numerator",
                "sensitivity_denominator",
                "sensitivity_numerator",
                "location_excluded",
                "location_gap",
                "location_unknown",
            )
        }
    )
    flights = Counter({key: 0 for key in ("completed", "cancelled", "diverted", "no_match")})
    scenarios = {
        name: Counter(
            {
                key: 0
                for key in (
                    "denominator",
                    "observed_late",
                    "scenario_late",
                    "became_late",
                    "became_on_time",
                    "missing_benchmark",
                )
            }
        )
        for name in ("primary", "all_cell", *BENCHMARKS[1:])
    }
    previous = None
    covered_dates = set()
    for row in records:
        if not isinstance(row, dict):
            raise ValueError("record must be an object")
        day, kind, identity = (row.get(k) for k in ("date", "kind", "id"))
        if (
            day not in days
            or not isinstance(identity, str)
            or not identity
            or kind not in ("calendar", "tracking", "cap", "flight")
        ):
            raise ValueError("invalid date, kind or identity")
        key = (day, kind, identity)
        if previous is not None and key <= previous:
            raise ValueError("records must have unique, strictly ordered date/kind/id")
        previous = key
        if kind == "calendar":
            if identity != "coverage":
                raise ValueError("invalid calendar marker")
            covered_dates.add(day)
        elif kind == "tracking":
            cohort, status = row.get("cohort"), row.get("status")
            if cohort not in tracking or status not in STATUSES:
                raise ValueError("invalid tracking cohort or status")
            tracking_status(row, cohort, status)
            tracking[cohort][status] += 1
            if cohort == "primary" and status in MATCHED:
                days[day][0][1] += 1
                days[day][0][0] += status == "matched_suffix"
        elif kind == "cap":
            completed = row.get("completed")
            if type(completed) is not bool:
                raise ValueError("invalid completed")
            late = number(row.get("late_minutes"), "late_minutes", 0)
            caps, locations = row.get("caps"), row.get("locations")
            if not isinstance(caps, list) or not isinstance(locations, list) or len(caps) != len(locations):
                raise ValueError("invalid cap choices")
            for value in caps:
                number(value, "cap", 0)
            if any(loc not in ("continuous", "gap", "unknown") for loc in locations):
                raise ValueError("invalid location")
            cap["records"] += 1
            if not completed or late <= 0:
                cap["not_completed_positive"] += 1
            elif not caps:
                cap["incomplete_range"] += 1
            else:
                exceeded = late > max(caps)
                cap["sensitivity_denominator"] += 1
                cap["sensitivity_numerator"] += exceeded
                if all(loc == "continuous" for loc in locations):
                    cap["primary_denominator"] += 1
                    cap["primary_numerator"] += exceeded
                    days[day][1][1] += 1
                    days[day][1][0] += exceeded
                else:
                    cap["location_excluded"] += 1
                    cap["location_gap"] += "gap" in locations
                    cap["location_unknown"] += "unknown" in locations
        else:
            status = row.get("status")
            if status not in ("completed", "cancelled", "diverted"):
                raise ValueError("invalid flight status")
            flights[status] += 1
            if status != "completed":
                continue
            observed = integer(row.get("observed_delay"), "observed_delay") >= 15
            departure = integer(row.get("departure_delay"), "departure_delay")
            duration = integer(row.get("actual_duration"), "actual_duration", 0)
            n = row.get("prior_n")
            if type(n) is not int or n < 0:
                raise ValueError("invalid prior_n")
            if not n:
                flights["no_match"] += 1
                continue
            benchmarks = row.get("benchmarks")
            if not isinstance(benchmarks, dict) or set(benchmarks) != set(BENCHMARKS):
                raise ValueError("invalid benchmarks")
            if benchmarks["prior_median"] is None:
                raise ValueError("matched cell requires prior median")
            tenths = {
                name: benchmark_tenths(value, name) if value is not None else None
                for name, value in benchmarks.items()
            }
            for name, benchmark in (
                ("primary", "prior_median"),
                ("all_cell", "prior_median"),
                *((name, name) for name in BENCHMARKS[1:]),
            ):
                if name != "all_cell" and n < 20:
                    continue
                if benchmarks[benchmark] is None:
                    scenarios[name]["missing_benchmark"] += 1
                    continue
                late = 10 * (departure + duration) >= tenths[benchmark] + 150
                stats = scenarios[name]
                stats["denominator"] += 1
                stats["observed_late"] += observed
                stats["scenario_late"] += late
                stats["became_late"] += late and not observed
                stats["became_on_time"] += observed and not late
                if name == "primary":
                    days[day][2][0] += int(late) - int(observed)
                    days[day][2][1] += 1
    if covered_dates != days.keys():
        raise ValueError("all local dates require calendar markers")
    intervals = simultaneous_intervals(days.items(), draws=draws, seed=seed)
    for cohort, counts in tracking.items():
        counts["eligible_legs"] = sum(counts[status] for status in STATUSES)
        counts["denominator"] = sum(counts[status] for status in MATCHED)
        counts["numerator"] = counts["matched_same" if cohort == "ha" else "matched_suffix"]
    return {
        "status": "synthetic_only_not_confirmation",
        "calendar_dates": len(days),
        "tracking": {k: dict(v) for k, v in tracking.items()},
        "cap": dict(cap),
        "flights": dict(flights),
        "scenarios": {k: dict(v) for k, v in scenarios.items()},
        "primary_intervals": intervals,
        "limitations": [
            "Normalized inputs and complete feasible choices are not independently verified.",
            "2027 layouts and end-to-end evidence are not reviewed; this is not confirmation.",
        ],
    }


def jsonl(path):
    with Path(path).open() as source:
        while line := source.readline(MAX_LINE + 1):
            if len(line) > MAX_LINE:
                raise ValueError("record exceeds size limit")
            yield json.loads(line)


def main():
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("lock", type=Path)
    parser.add_argument("receipts", type=Path)
    parser.add_argument("synthetic_jsonl", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    os.umask(0o077)
    output = args.output.resolve()
    inputs = [p.resolve() for p in (args.lock, args.receipts, args.synthetic_jsonl)]
    if output.exists() or output.is_relative_to(ROOT) or any(p.is_relative_to(output) for p in inputs):
        raise ValueError("fresh separate private output required")
    lock = json.loads(inputs[0].read_text())
    receipts = json.loads(inputs[1].read_text())
    verify_lock(lock)
    gate = eligibility(lock, receipts)
    result = aggregate(jsonl(inputs[2]))
    result["eligibility"] = gate
    output.mkdir(mode=0o700, parents=True)
    (output / "summary.json").write_text(json.dumps(result, indent=2) + "\n")


if __name__ == "__main__":
    main()
