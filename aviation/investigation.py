"""Public text and comparison tables for the exploratory tracking supplement."""

import json
from decimal import Decimal

LINKS = {
    "Aircraft tracking investigation": "research/tracking.md",
    "Tracking sources and replay": "aviation/adsb/README.md",
    "Tracking calculations": "aviation/adsb/publication.py",
}
INPUTS = {"aviation/investigation.py"} | {
    f"aviation/adsb/{name}.py"
    for name in ("__init__", "__main__", "archive", "source", "reconstruct", "summary", "publication")
}


def comparison(rows):
    def group(key):
        n = sum(int(r[f"{key}_zero"]) for r in rows)
        total = sum(int(r[f"{key}_late"]) for r in rows)
        return [n, total, f"{Decimal(n) * 100 / total:.4f}%"]

    return {
        "southwest": group("wn"),
        "peers": group("peer"),
        "months": [
            [month, *[int(r[k]) for k in ("wn_zero", "wn_late", "peer_zero", "peer_late")]]
            for month, r in zip("Mar Apr May Jun Jul Aug Sep Oct".split(), rows, strict=True)
        ],
    }


def narrative(t):
    """Derive copy, percentages and local labels in research, never in the site build."""
    n = t["flights"]
    strong = t["returns"][0]
    provisional = t["provisional"]
    return {
        "lead": (
            f"We found {n} Southwest flights that arrived at least 15 minutes late. "
            "Each record listed zero minutes in all five delay categories. "
            "We checked aircraft broadcasts to see what happened."
        ),
        "hours": f"{t['minutes'] // 60}h {t['minutes'] % 60}m",
        "delayNote": f"These flights accumulated {t['minutes']:,} minutes of arrival delay. "
        "The total counts each flight once, regardless of how many passengers were aboard.",
        "provisionalNote": f"Two of the {strong} matches used unexpected callsigns. "
        f"Excluding those provisional matches leaves {strong - provisional}.",
        "returns": [
            [label, f"{Decimal(count) * 100 / n:.1f}%"]
            for label, count in zip(
                (
                    "Airborne, then on the ground near the origin",
                    "Seen on the ground only later in the stop",
                    "Track found, but ground observations missing",
                    "No matching track for the first departure",
                ),
                t["returns"],
                strict=True,
            )
        ],
        "method": "We looked for a change from airborne to ground status within 5 km of the "
        "departure airport and within 10 minutes of the reported return. Gaps in coverage "
        "leave some returns unresolved.",
        "aircraftNote": "We used the reported aircraft registrations and radio callsigns to find "
        "the tracks. Agreement with the registrations is a consistency check.",
        "examples": [
            ["Las Vegas", "Santa Ana", "LAS", "SNA", "All times Pacific daylight time."],
            [
                "Oakland",
                "Honolulu",
                "OAK",
                "HNL",
                "Oakland times are Pacific daylight time. "
                "The landing is in Hawaii standard time. Tracking has a long gap over the Pacific.",
            ],
        ],
        "checks": [
            "We examined 36 monthly government reports and 12 months of individual flight records. "
            "Three mathematical checks agreed on which monthly totals could fit each rounding rule.",
            f"We checked {t['candidates']} candidate aircraft traces across {t['releases']} archive "
            f"releases, including alternate releases. The indexes logged {t['unreadable']} unreadable entries.",
            f"Replaying the indexed data reproduced all {n} flight summaries and {t['events']} event "
            "comparisons, including records with missing observations. This checks repeatability. "
            "It cannot establish that the archive captured every flight.",
        ],
    }


def validate(manifest, rows):
    from .adsb.publication import EXPECTED

    # Compare JSON types too. Python alone equates True with 1 and False with 0.
    expected = dict(tracking=EXPECTED, comparison=comparison(rows), investigation=narrative(EXPECTED))
    actual = {k: manifest.get(k) for k in expected}
    if (
        json.dumps(actual, sort_keys=True) != json.dumps(expected, sort_keys=True)
        or expected["comparison"]["southwest"][0] != EXPECTED["flights"]
        or not INPUTS.issubset(manifest["files"])
        or not LINKS.items() <= manifest["links"].items()
    ):
        raise ValueError("Tracking supplement differs from checked evidence")
