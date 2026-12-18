"""Frozen discovery regression. Reread originals and stage results without moving the live pointer."""

from .archive import REGISTRY, months
from .publish import publish
from .study import qualify


def regression(study):
    rows = [r for r in study["rows"] if r["month"] in REGISTRY]
    feature = study["feature"]
    latest = months("2026-10", 12)
    target = [r for r in rows if r["month"] in latest]
    if (
        len(rows) != 503
        or sum(r["scheduled"] for r in rows) != 21136906
        or not all(r["matched"] for r in target)
        or sum(r["scheduled"] for r in target) != 7074889
        or [sum(r["checks"][model] == "UNSAT" for r in rows) for model in ("counts", "wide", "percentages")]
        != [10, 10, 1]
        or not any(r["code"] == "B6" and r["month"] == "2025-11" and r["gap"] == 37 for r in rows)
        or not feature
        or not feature["scenario"]
        or [
            feature[k]
            for k in (
                "zero",
                "late",
                "minutes",
                "median",
                "gap",
                "fits",
                "peerLate",
                "peerZero",
                "peerMissing",
            )
        ]
        != [165, 268927, 33806, 193, 166, 40, 862818, 0, 1]
        or [feature["scenario"][k] for k in ("threshold", "affected", "rank", "rivalRank")] != [7, 19, 2, 3]
        or [feature["flight"][k] for k in ("csvRow", "arrivalDelay")] != [310914, "127"]
    ):
        raise ValueError("Launch study changed. Inspect source editions and review claims.")
    print("Matched 503 carrier-months and 7,074,889 flights. All frozen launch comparisons reproduced.")


def reproduce(store):
    missing = [
        m + " " + kind
        for m in sorted(REGISTRY)
        for kind in ["report", "flights"]
        if (kind == "report" or m >= "2025-11") and not store.editions(m, kind)
    ]
    if missing:
        raise ValueError(
            "Originals required. Missing " + str(len(missing)) + " editions: " + ", ".join(missing)
        )
    study = publish(store, v2=True, stage=True, reparse=True)
    regression(study)
    from .independent import crosscheck

    crosscheck(store, study)
    qualify(store, study)
