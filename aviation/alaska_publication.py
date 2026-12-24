"""Build and validate the preliminary Alaska registration publication package.

The committed aggregate counts below are the public claim ledger for the
preliminary investigation. They were derived from the private retained BTS
partitions, dated FAA registry extracts, and tracking indexes documented in
``docs/alaska-registrations.md``. Raw records and private evidence editions
remain outside Git.
"""

import argparse
import csv
import datetime
import hashlib
import io
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUTPUTS = ("publication/alaska-figure.png", "publication/alaska-evidence.csv")
ISSUED = "2026-12-24"

COUNTS = {
    "mainland": {
        "before": {"flagged": 7304, "total": 13257},
        "after": {"flagged": 0, "total": 22955},
    },
    "interislandAdjacent": {
        "2026-04-21": {"AS": 128, "HA": 0},
        "2026-04-22": {"AS": 0, "HA": 133},
    },
    "interislandPeriods": {
        "before": {"AS": 15724, "HA": 1, "missing": 318},
        "after": {"AS": 174, "HA": 27110, "missing": 0},
    },
    "tracking": {"accepted": 1298, "agrees": 1298, "flagged": 649},
    "ambiguity": {"dualPlausible": 678, "dualEligible": 669, "errorLow": 0, "errorHigh": 669},
    "monthlyFiles": {"agree": 27211, "blankComparisons": 11},
    "impact": {
        "predecessorsChanged": 511,
        "thresholdCrossers": 5,
        "evaluableRecords": 4899,
        "modeledExcessMinutes": 5262,
        "recordsChanged": 0,
        "registryCovered": 244,
        "registryTargets": 511,
    },
    "search": {"resolved": 0, "total": 2949},
}

LINKS = {
    "Research index": "research/README.md",
    "Alaska registrations": "docs/alaska-registrations.md",
    "Rotation cutover": "docs/rotation-cutover.md",
    "Publication generator": "aviation/alaska_publication.py",
    "Monthly evidence (CSV)": "publication/alaska-evidence.csv",
}

SOURCES = [
    {
        "label": "Alaska single operating certificate announcement",
        "url": (
            "https://news.alaskaair.com/company/Alaska-Airlines-and-Hawaiian-Airlines-"
            "Reach-Major-Integration-Milestone-A-Single-Operating-Certificate/"
        ),
        "sha256": "342db4b60d9636f070d2d3d043b0e6f0e65ec875326a44786a1f73c7150cef2f",
        "retrieved": ISSUED,
        "note": "SHA-256 of the retrieved HTML page.",
    },
    {
        "label": "Alaska shared passenger service system announcement",
        "url": (
            "https://news.alaskaair.com/company/alaska-airlines-hawaiian-airlines-"
            "transition-to-shared-passenger-service-system-to-deliver-a-more-seamless-guest-experience/"
        ),
        "sha256": "4f772c650dc765680808220cc78fa7240c8f91dfdd2b5ddb28fa2761f48dd20d",
        "retrieved": ISSUED,
        "note": "SHA-256 of the retrieved HTML page.",
    },
]


def _share(numerator, denominator):
    if denominator == 0:
        return ""
    return f"{100 * numerator / denominator:.1f}%"


def evidence_rows(counts=COUNTS):
    mainland = counts["mainland"]
    adjacent = counts["interislandAdjacent"]
    periods = counts["interislandPeriods"]
    tracking = counts["tracking"]
    ambiguity = counts["ambiguity"]
    monthly = counts["monthlyFiles"]
    impact = counts["impact"]
    search = counts["search"]
    rows = [
        (
            "mainland_flagged",
            "before_2026-04-22",
            "Flagged after AS-to-HA correction",
            mainland["before"]["flagged"],
            mainland["before"]["total"],
        ),
        (
            "mainland_flagged",
            "from_2026-04-22",
            "Flagged after AS-to-HA correction",
            mainland["after"]["flagged"],
            mainland["after"]["total"],
        ),
        ("interisland_adjacent", "2026-04-21", "AS suffix", adjacent["2026-04-21"]["AS"], 128),
        ("interisland_adjacent", "2026-04-21", "HA suffix", adjacent["2026-04-21"]["HA"], 128),
        ("interisland_adjacent", "2026-04-22", "AS suffix", adjacent["2026-04-22"]["AS"], 133),
        ("interisland_adjacent", "2026-04-22", "HA suffix", adjacent["2026-04-22"]["HA"], 133),
        (
            "interisland_period",
            "2026-01-01_to_2026-04-21",
            "AS suffix",
            periods["before"]["AS"],
            sum(periods["before"].values()),
        ),
        (
            "interisland_period",
            "2026-01-01_to_2026-04-21",
            "HA suffix",
            periods["before"]["HA"],
            sum(periods["before"].values()),
        ),
        (
            "interisland_period",
            "2026-01-01_to_2026-04-21",
            "Missing tail",
            periods["before"]["missing"],
            sum(periods["before"].values()),
        ),
        (
            "interisland_period",
            "2026-04-22_to_2026-10-31",
            "AS suffix",
            periods["after"]["AS"],
            sum(periods["after"].values()),
        ),
        (
            "interisland_period",
            "2026-04-22_to_2026-10-31",
            "HA suffix",
            periods["after"]["HA"],
            sum(periods["after"].values()),
        ),
        (
            "tracking_agreement",
            "2026-01-01_to_2026-10-31",
            "Accepted associations agreeing after flagged-prefix correction",
            tracking["agrees"],
            tracking["accepted"],
        ),
        (
            "tracking_agreement",
            "2026-01-01_to_2026-10-31",
            "Flagged accepted associations",
            tracking["flagged"],
            tracking["accepted"],
        ),
        ("ambiguity", "2026-01-01_to_2026-10-31", "Dual-plausible records", ambiguity["dualPlausible"], ""),
        ("ambiguity", "2026-01-01_to_2026-10-31", "Eligible dual candidates", ambiguity["dualEligible"], ""),
        (
            "ambiguity",
            "2026-01-01_to_2026-10-31",
            "Minimum possible assignment errors",
            ambiguity["errorLow"],
            ambiguity["dualEligible"],
        ),
        (
            "ambiguity",
            "2026-01-01_to_2026-10-31",
            "Maximum possible assignment errors",
            ambiguity["errorHigh"],
            ambiguity["dualEligible"],
        ),
        ("monthly_files", "2026-04", "Agreeing nonblank registrations", monthly["agree"], ""),
        ("monthly_files", "2026-04", "Blank comparisons", monthly["blankComparisons"], ""),
        (
            "impact",
            "2026-01-01_to_2026-10-31",
            "Changed predecessor relationships",
            impact["predecessorsChanged"],
            "",
        ),
        (
            "impact",
            "2026-01-01_to_2026-10-31",
            "Threshold crossers",
            impact["thresholdCrossers"],
            impact["predecessorsChanged"],
        ),
        (
            "impact",
            "2026-01-01_to_2026-10-31",
            "Consistently evaluable records",
            impact["evaluableRecords"],
            "",
        ),
        (
            "impact",
            "2026-01-01_to_2026-10-31",
            "Modeled excess minutes, each scenario",
            impact["modeledExcessMinutes"],
            "",
        ),
        (
            "impact",
            "2026-01-01_to_2026-10-31",
            "Records with changed modeled excess",
            impact["recordsChanged"],
            impact["evaluableRecords"],
        ),
        (
            "impact",
            "2026-01-01_to_2026-10-31",
            "Dated-registry-covered targets",
            impact["registryCovered"],
            impact["registryTargets"],
        ),
        (
            "search",
            "2026-01-01_to_2026-10-31",
            "Records with qualifying independent decisions",
            search["resolved"],
            search["total"],
        ),
    ]
    return [
        {
            "section": section,
            "period": period,
            "label": label,
            "count": count,
            "denominator": denominator,
            "share": _share(count, denominator) if isinstance(denominator, int) and denominator else "",
        }
        for section, period, label, count, denominator in rows
    ]


def validate_counts(counts=COUNTS):
    mainland = counts["mainland"]
    for period in ("before", "after"):
        row = mainland[period]
        if not (isinstance(row["flagged"], int) and isinstance(row["total"], int)):
            raise ValueError("Mainland counts must be integers")
        if not 0 <= row["flagged"] <= row["total"]:
            raise ValueError("Mainland flagged count out of range")
    if mainland["after"]["flagged"] != 0:
        raise ValueError("Post-transition mainland flagged count must be zero in the claim ledger")
    adjacent = counts["interislandAdjacent"]
    if adjacent["2026-04-21"] != {"AS": 128, "HA": 0} or adjacent["2026-04-22"] != {"AS": 0, "HA": 133}:
        raise ValueError("Adjacent-day interisland claim mismatch")
    tracking = counts["tracking"]
    if tracking["agrees"] != tracking["accepted"] or not 0 <= tracking["flagged"] <= tracking["accepted"]:
        raise ValueError("Tracking agreement claim mismatch")
    ambiguity = counts["ambiguity"]
    if not (0 <= ambiguity["errorLow"] <= ambiguity["errorHigh"] <= ambiguity["dualEligible"]):
        raise ValueError("Ambiguity bounds out of range")
    impact = counts["impact"]
    if not 0 <= impact["registryCovered"] <= impact["registryTargets"]:
        raise ValueError("Registry coverage out of range")
    if impact["recordsChanged"] != 0:
        raise ValueError("Impact claim must retain zero changed records in the modeled screen")
    if counts["search"]["resolved"] < 0 or counts["search"]["resolved"] > counts["search"]["total"]:
        raise ValueError("Search decision count out of range")


def _figure_bytes(counts=COUNTS):
    from PIL import Image, ImageDraw, ImageFont

    image = Image.new("RGB", (1080, 960), "#0d202d")
    draw = ImageDraw.Draw(image)
    ink = "#f4f8f9"
    muted = "#a4bac8"
    orange = "#ff9a3d"
    teal = "#7ed9ed"
    title = ImageFont.load_default(size=44)
    heading = ImageFont.load_default(size=34)
    label = ImageFont.load_default(size=30)
    small = ImageFont.load_default(size=26)

    draw.text((50, 38), "Flagged Alaska-coded mainland records", font=title, fill=ink)
    draw.text((50, 98), "Manufacturer screen as reported, before any correction", font=small, fill=muted)

    mainland = counts["mainland"]
    rows = [
        ("Before 22 Apr", mainland["before"]["flagged"], mainland["before"]["total"], orange),
        ("From 22 Apr", mainland["after"]["flagged"], mainland["after"]["total"], teal),
    ]
    y = 170
    for name, flagged, total, color in rows:
        share = flagged / total if total else 0
        draw.text((50, y), name, font=heading, fill=ink)
        draw.text((970, y), f"{flagged:,} of {total:,}", font=label, fill=ink, anchor="ra")
        draw.rectangle((50, y + 52, 1030, y + 86), outline=muted, width=2)
        if share:
            draw.rectangle((50, y + 52, 50 + int(980 * share), y + 86), fill=color)
        draw.text((50, y + 98), f"{100 * share:.1f}% flagged", font=small, fill=color)
        y += 185

    draw.text((50, 555), "AS-coded interisland records", font=title, fill=ink)
    draw.text((50, 615), "Distinct island endpoints, AS reporting carrier", font=small, fill=muted)
    bars = [
        ("21 Apr · AS", 128, orange),
        ("21 Apr · HA", 0, teal),
        ("22 Apr · AS", 0, orange),
        ("22 Apr · HA", 133, teal),
    ]
    y = 675
    for name, count, color in bars:
        draw.text((50, y), name, font=label, fill=ink)
        draw.text((1025, y), f"{count}", font=label, fill=ink, anchor="ra")
        if count:
            draw.rectangle((430, y + 6, 430 + int(500 * count / 133), y + 30), fill=color)
        y += 48

    draw.text(
        (50, 905),
        "Preliminary investigation · see limitations",
        font=small,
        fill=muted,
    )
    buffer = io.BytesIO()
    image.save(buffer, format="PNG")
    return buffer.getvalue()


def _hash_bytes(data):
    return hashlib.sha256(data).hexdigest()


def _hash(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def claim_digest(manifest):
    payload = {key: value for key, value in manifest.items() if key != "claimDigest"}
    return hashlib.sha256(
        json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode()
    ).hexdigest()


def build_manifest(counts=COUNTS, file_hashes=None):
    validate_counts(counts)
    mainland = counts["mainland"]
    before_share = _share(mainland["before"]["flagged"], mainland["before"]["total"])
    manifest = {
        "schema": 1,
        "status": "preliminary",
        "slug": "alaska-hawaiian-registrations",
        "title": "Alaska–Hawaiian Aircraft Registrations",
        "period": "January–October 2026",
        "issuedDate": ISSUED,
        "subject": "Alaska and Hawaiian Airlines · Aircraft Registrations",
        "lead": (
            "Hawaiian aircraft repeatedly appeared in BTS records with Alaska-suffix "
            "registrations before 22 April 2026. The manufacturer-screen failures then "
            "disappeared abruptly."
        ),
        "result": (
            "Before 22 April, 7,304 of 13,257 nonblank Alaska-coded mainland records "
            "failed the manufacturer screen as reported and passed after changing AS to HA. "
            "From 22 April, 0 of 22,955 failed. AS-coded interisland records changed from "
            "128 AS and 0 HA on 21 April to 0 AS and 133 HA on 22 April."
        ),
        "interpretation": (
            "A systematic upstream transformation during Alaska–Hawaiian integration is the "
            "leading hypothesis. The available records cannot establish whether it arose in "
            "airline reporting software, a temporary fleet-identification mapping, or later "
            "BTS processing, and they do not establish deliberate manipulation."
        ),
        "limitation": (
            "The change date was selected after inspecting the records. Registry extracts, "
            "selective tracking coverage, dual-plausible suffixes, and possible staggered "
            "switches limit the conclusion. No independent operational labels or prospective "
            "validation results are yet available, and the responsible processing stage is unknown."
        ),
        "limitationHeading": "What Remains Unknown",
        "banner": "Preliminary investigation · Root cause and processing stage under review",
        "figureCaption": (
            "Top: flagged share of nonblank Alaska-coded mainland records. "
            "Bottom: AS and HA suffix counts for AS-coded interisland records on 21–22 April 2026."
        ),
        "figureAlt": (
            "Before 22 April 2026, 7,304 of 13,257 nonblank Alaska-coded mainland records failed "
            "the manufacturer screen as reported (55.1%). From 22 April, 0 of 22,955 failed. "
            "For AS-coded interisland records, 21 April had 128 AS and 0 HA registrations; "
            "22 April had 0 AS and 133 HA registrations."
        ),
        "counts": counts,
        "mainlandBeforeShare": before_share,
        "checks": [
            "Screen every nonblank reported registration against dated Airbus and Boeing manufacturer entries.",
            "Repeat the screen with the 21 April and 22 April registries each held fixed across April.",
            "Compare flagged registrations with accepted ADS-B tracking associations and preserve unmatched cases separately.",
            "Test whether corrected predecessor links change modeled excess delay on consistently evaluable records.",
        ],
        "timeline": [
            {
                "date": "29 October 2025",
                "text": "Alaska and Hawaiian begin operating under a single operating certificate and operational call sign.",
                "url": SOURCES[0]["url"],
            },
            {
                "date": "22 April 2026",
                "text": "Hawaiian moves to the shared Alaska passenger service system.",
                "url": SOURCES[1]["url"],
            },
        ],
        "recordsNeeded": [
            "Alaska’s original monthly BTS submissions and revision history",
            "Registration-mapping specifications before and after 22 April 2026",
            "Historical dispatch and aircraft-assignment records for sampled legs",
            "BTS ingestion, validation, and normalization logs",
        ],
        "links": LINKS,
        "sources": SOURCES,
        "files": file_hashes or {},
    }
    manifest["claimDigest"] = claim_digest(manifest)
    return manifest


def build(root=ROOT):
    validate_counts()
    publication = root / "publication"
    publication.mkdir(exist_ok=True)

    rows = evidence_rows()
    evidence_path = publication / "alaska-evidence.csv"
    with evidence_path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(
            handle, fieldnames=("section", "period", "label", "count", "denominator", "share")
        )
        writer.writeheader()
        writer.writerows(rows)

    figure_path = publication / "alaska-figure.png"
    figure_path.write_bytes(_figure_bytes())

    input_paths = [
        "aviation/alaska_publication.py",
        "docs/alaska-registrations.md",
        "docs/rotation-cutover.md",
        "publication/alaska-evidence.csv",
        "publication/alaska-figure.png",
    ]
    manifest = build_manifest(file_hashes={name: _hash(root / name) for name in input_paths})
    (publication / "alaska-manifest.json").write_text(
        json.dumps(manifest, indent=2, ensure_ascii=False, sort_keys=False) + "\n",
        encoding="utf-8",
    )
    return manifest


def validate_publication(root=ROOT):
    manifest = json.loads((root / "publication/alaska-manifest.json").read_text(encoding="utf-8"))
    if manifest.get("schema") != 1 or manifest.get("status") != "preliminary":
        raise ValueError("Invalid Alaska publication status")
    datetime.date.fromisoformat(manifest["issuedDate"])
    if manifest.get("claimDigest") != claim_digest(manifest):
        raise ValueError("Claim digest mismatch")
    validate_counts(manifest["counts"])
    for path in manifest["links"].values():
        if not (root / path).is_file():
            raise ValueError(f"Missing link {path}")
    for name, digest in manifest["files"].items():
        path = root / name
        if not path.is_file() or _hash(path) != digest:
            raise ValueError(f"Stale evidence {name}")
    with (root / "publication/alaska-evidence.csv").open(newline="", encoding="utf-8") as handle:
        rows = list(csv.DictReader(handle))
    expected = [{key: str(value) for key, value in row.items()} for row in evidence_rows(manifest["counts"])]
    if rows != expected:
        raise ValueError("Alaska evidence table mismatch")
    figure = (root / "publication/alaska-figure.png").read_bytes()
    if not figure.startswith(b"\x89PNG\r\n\x1a\n"):
        raise ValueError("Invalid Alaska figure")
    return manifest


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--check", action="store_true", help="Validate the committed package without rewriting it"
    )
    args = parser.parse_args()
    if args.check:
        validate_publication()
        print("Alaska publication package valid")
    else:
        build()
        print("Built Alaska publication package")
