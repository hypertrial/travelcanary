"""Build and check a reviewed, offline publication from qualified source data."""

import argparse
import csv
import datetime
import hashlib
import io
import json
import re
from decimal import Decimal
from pathlib import Path

from . import investigation

ROOT = Path(__file__).resolve().parents[1]
INPUTS = tuple(
    f"aviation/{name}.py"
    for name in (
        "frozen",
        "study",
        "independent",
        "verify",
        "analysis",
        "archive",
        "flights",
        "record",
        "reproduce",
        "reports",
        "sources",
        "policy",
        "publish",
        "gap",
        "publication",
        "cli",
        "demo",
        "search",
        "probe",
    )
) + (
    "docs/protocol.md",
    "docs/protocol.sha256",
    "proofs/TravelCanary.lean",
    "proofs/Main.lean",
    "proofs/lakefile.lean",
    "proofs/lake-manifest.json",
    "proofs/lean-toolchain",
    "pyproject.toml",
    "uv.lock",
    "aviation/releases.json",
)
OUTPUTS = ("publication/figure.png", "publication/evidence.csv")
TEXT = ("title", "period", "interpretation", "limitation")
REVIEW = ("result", "example", "reviewedDate", "figureAlt")


def _path(root, name):
    if (
        not isinstance(name, str)
        or not name
        or Path(name).is_absolute()
        or any(p in ("", ".", "..") for p in name.split("/"))
    ):
        raise ValueError("Invalid publication path")
    path = root / name
    if not path.resolve().is_relative_to(root.resolve()) or path.is_symlink():
        raise ValueError("Publication path escapes repository")
    return path


def _hash(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _claim_digest(manifest):
    payload = {k: v for k, v in manifest.items() if k != "claimDigest"}
    return hashlib.sha256(
        json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode()
    ).hexdigest()


def validate(manifest, root=ROOT):
    if manifest.get("schema") != 1 or manifest.get("status") not in ("draft", "candidate", "reviewed"):
        raise ValueError("Invalid publication schema or status")
    if any(not isinstance(manifest.get(k), str) or not manifest[k].strip() for k in TEXT):
        raise ValueError("Missing publication text")
    links = manifest.get("links")
    if not isinstance(links, dict) or any(not isinstance(k, str) or not k.strip() for k in links):
        raise ValueError("Invalid links")
    for name in links.values():
        if not _path(root, name).is_file():
            raise ValueError("Missing link")
    if manifest["status"] == "draft":
        if any(k in manifest for k in (*REVIEW, "files", "tracking", "comparison", "investigation")):
            raise ValueError("Draft cannot contain reviewed claims or files")
        return
    for key in (
        "result",
        "example",
        "figureAlt",
        "subject",
        "figureCaption",
        "limitationHeading",
        "exampleHeading",
        "missingNote",
    ):
        if not isinstance(manifest.get(key), str) or not manifest[key].strip():
            raise ValueError("Missing claim text")
    if manifest["status"] == "candidate" and "reviewedDate" in manifest:
        raise ValueError("Candidate cannot have a review date")
    if manifest["status"] == "reviewed":
        try:
            date = manifest["reviewedDate"]
            datetime.date.fromisoformat(date)
            if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", date):
                raise ValueError
        except (ValueError, KeyError, TypeError):
            raise ValueError("Invalid review date") from None
    if not isinstance(manifest.get("sources"), list) or not manifest["sources"]:
        raise ValueError("Missing source provenance")
    for source in manifest["sources"]:
        if (
            not isinstance(source, dict)
            or not re.fullmatch(r"[0-9a-f]{64}", source.get("sha256", ""))
            or not source.get("url", "").startswith("https://")
        ):
            raise ValueError("Invalid source provenance")
    if manifest.get("claimDigest") != _claim_digest(manifest):
        raise ValueError("Claim digest mismatch")
    files = manifest.get("files")
    required = set(INPUTS) | set(OUTPUTS) | set(links.values())
    if not isinstance(files, dict) or not required.issubset(files):
        raise ValueError("Missing bound files")
    for name, digest in files.items():
        path = _path(root, name)
        if not re.fullmatch(r"[0-9a-f]{64}", digest or "") or not path.is_file() or _hash(path) != digest:
            raise ValueError(f"Publication digest mismatch: {name}")

    with _path(root, "publication/evidence.csv").open(newline="", encoding="utf-8") as source:
        rows = list(csv.DictReader(source))
    if [r.get("month") for r in rows] != [f"2026-{m:02d}" for m in range(3, 11)]:
        raise ValueError("Invalid evidence period")
    for row in rows:
        for group in ("wn", "peer"):
            late, zero, missing = (int(row[f"{group}_{field}"]) for field in ("late", "zero", "missing"))
            if late <= 0 or min(zero, missing) < 0 or zero + missing > late:
                raise ValueError("Invalid monthly population")
        if row["wn_zero_code9"] != row["wn_zero"]:
            raise ValueError("Unmatched return codes")
    if (manifest["result"], manifest["example"], manifest["figureAlt"]) != _derived_full(rows, manifest):
        raise ValueError("Publication text differs from evidence")
    if {
        "tracking",
        "comparison",
        "investigation",
    } & manifest.keys() or "research/tracking.md" in links.values():
        investigation.validate(manifest, rows)
    if not _same_figure(_path(root, OUTPUTS[0]).read_bytes(), _figure(rows)):
        raise ValueError("Publication figure differs from evidence")


def _same_figure(stored, regenerated):
    """The manifest binds file bytes. Platform PNG compressors may differ."""
    from PIL import Image

    with (
        Image.open(io.BytesIO(stored), formats=["PNG"]) as actual,
        Image.open(io.BytesIO(regenerated), formats=["PNG"]) as expected,
    ):
        return (
            actual.size == expected.size
            and actual.mode == expected.mode == "RGB"
            and actual.n_frames == 1
            and "transparency" not in actual.info
            and actual.tobytes() == expected.tobytes()
        )


def _figure(rows):
    from PIL import Image, ImageDraw, ImageFont

    image = Image.new("RGB", (1080, 900), "#0d202d")
    draw = ImageDraw.Draw(image)
    label = ImageFont.load_default(size=33)
    small = ImageFont.load_default(size=27)
    ink, muted, gold, cyan = "#f4f8f9", "#a4bac8", "#ffda60", "#7ed9ed"
    draw.text(
        (50, 42), "All-zero records per 1,000 late arrivals", font=ImageFont.load_default(size=46), fill=ink
    )
    draw.text((50, 131), "2026", font=small, fill=muted)
    draw.text((853, 131), "Southwest", anchor="ra", font=small, fill=gold)
    draw.text((1020, 131), "Peers", anchor="ra", font=small, fill=cyan)
    rates = [
        Decimal(r[k]) * 1000 / Decimal(r[d])
        for r in rows
        for k, d in (("wn_zero", "wn_late"), ("peer_zero", "peer_late"))
    ]
    scale = max(Decimal(1), max(rates))
    for i, row in enumerate(rows):
        y = 201 + i * 84
        draw.line((50, y - 19, 1025, y - 19), fill="#233642", width=2)
        month = datetime.date.fromisoformat(row["month"] + "-01")
        draw.text((50, y), month.strftime("%b"), font=label, fill=ink)
        for j, color in enumerate((gold, cyan)):
            rate = rates[i * 2 + j]
            extent = round(505 * rate / scale)
            top = y + 5 + j * 20
            if extent:
                draw.rectangle((166, top, 165 + extent, top + 14), fill=color)
            draw.text(((853, 1020)[j], y), f"{rate:.3f}", anchor="ra", font=label, fill=color)
    buffer = io.BytesIO()
    image.save(buffer, format="PNG")
    return buffer.getvalue()


def _derived(rows, example):
    wn_zero = sum(int(r["wn_zero"]) for r in rows)
    wn_late = sum(int(r["wn_late"]) for r in rows)
    peer_zero = sum(int(r["peer_zero"]) for r in rows)
    peer_late = sum(int(r["peer_late"]) for r in rows)
    rate = Decimal(wn_zero) * 100 / wn_late
    result = (
        f"Of {wn_late:,} Southwest arrivals at least 15 minutes late, {wn_zero:,} ({rate:.3f}%) "
        f"had a zero in all five delay-cause fields. Across other reporting airlines, "
        f"{peer_zero:,} of {peer_late:,} eligible late arrivals showed that pattern."
    )
    alt = (
        "Monthly explicit-zero cause records per 1,000 eligible late arrivals, Southwest and reporting peers, March through October 2026. "
        + "; ".join(
            f"{r['month']}: Southwest {Decimal(r['wn_zero']) * 1000 / Decimal(r['wn_late']):.3f}, peers {Decimal(r['peer_zero']) * 1000 / Decimal(r['peer_late']):.3f}"
            for r in rows
        )
        + "."
    )
    return result, example, alt


def _derived_full(rows, manifest):
    result, example, alt = _derived(rows, manifest["example"])

    if manifest["returnCode9"] != sum(int(row["wn_zero"]) for row in rows):
        raise ValueError("Return count differs from evidence")
    if manifest["peerMissing"] != sum(int(row["peer_missing"]) for row in rows):
        raise ValueError("Missing count differs from evidence")
    return result, example, alt


def export(store, publication, metadata, root=ROOT, approve=None, tracking_root=None):
    """Recheck originals and produce a candidate, or approve an unchanged candidate."""
    from . import independent, study

    study.qualify(store, publication)
    totals = independent.crosscheck(store, publication)
    if "tracking" in metadata and tracking_root is None:
        raise ValueError("A tracking edition requires --tracking-root")
    manifest = {k: metadata[k] for k in (*TEXT, "links")}
    manifest["links"] = {k: v for k, v in manifest["links"].items() if v not in OUTPUTS}
    validate(dict(manifest, schema=1, status="draft"), root)
    if (
        not {"research/README.md", "docs/study.md"}.issubset(manifest["links"].values())
        or "return" not in manifest["limitation"].lower()
    ):
        raise ValueError("Evidence links and air-return caveat required")
    sources = []
    for coverage in publication["coverage"]:
        for kind in ("report", "flights"):
            editions = store.editions(coverage["month"], kind)
            if editions:
                entry = editions[0]
                sources.append(
                    dict(month=coverage["month"], kind=kind, sha256=entry["sha"], url=entry["url"])
                )
    rows = []
    for month in independent.PERIOD:
        group = [r for r in publication["rows"] if r["month"] == month]
        wn = [r for r in group if r["code"] == "WN"]
        peers = [r for r in group if r["code"] != "WN"]
        if len(wn) != 1 or not peers or not all(r["matched"] for r in group):
            raise ValueError("Missing matched monthly population")
        row = dict(
            month=month,
            wn_zero=wn[0]["zero"],
            wn_late=wn[0]["impliedLate"],
            peer_zero=sum(r["zero"] for r in peers),
            peer_late=sum(r["impliedLate"] for r in peers),
            wn_missing=wn[0]["missingCauses"],
            peer_missing=sum(r["missingCauses"] for r in peers),
            wn_zero_code9=wn[0]["zero"],  # independent.crosscheck requires every WN zero to carry code 9
        )
        if row["wn_late"] <= 0 or row["peer_late"] <= 0:
            raise ValueError("Empty monthly denominator")
        rows.append(row)
    flight = publication["feature"]["flight"]
    example = (
        f"On {datetime.date.fromisoformat(flight['date']):%B %-d, %Y}, "
        f"{flight['carrier']} {flight['flight']} from {flight['origin']} to {flight['destination']} "
        f"recorded an arrival delay of {flight['arrivalDelay']} minutes. All five cause fields were zero."
    )
    result, example, alt = _derived(rows, example)

    buffer = io.StringIO(newline="")
    writer = csv.DictWriter(buffer, fieldnames=list(rows[0]), lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
    csv_bytes = buffer.getvalue().encode()
    figure = _figure(rows)
    if approve:
        previous = json.loads(_path(root, "publication/manifest.json").read_text())
        validate(previous, root)
        # Keep the exact image that was reviewed, including its compression.
        reviewed_figure = _path(root, OUTPUTS[0]).read_bytes()
        if not _same_figure(reviewed_figure, figure):
            raise ValueError("Candidate figure changed")
        figure = reviewed_figure
    manifest["links"]["Monthly evidence (CSV)"] = OUTPUTS[1]
    manifest.update(
        schema=1,
        status="candidate",
        subject="Southwest Airlines",
        figureCaption="Rates per 1,000 eligible late arrivals. Other reporting airlines are pooled within each month.",
        limitationHeading="Possible air-return exemption",
        exampleHeading="One flight, two measures",
        missingNote=f"Missing cause fields are counted separately. Southwest had {sum(r['wn_missing'] for r in rows):,} such records. Other reporting airlines had {totals['peerMissing']:,}.",
        result=result,
        example=example,
        figureAlt=alt,
        sources=sources,
        peerMissing=totals["peerMissing"],
        returnCode9=totals["zero"],
    )
    names = set(INPUTS) | (set(manifest["links"].values()) - set(OUTPUTS))
    if tracking_root is not None:
        from .adsb.__main__ import run
        from .adsb.publication import project

        if metadata["sources"] != sources:
            raise ValueError("Tracking requires the original study editions")
        tracking = project(run(tracking_root, check=True))
        if (tracking["minutes"], tracking["flights"]) != (publication["feature"]["minutes"], totals["zero"]):
            raise ValueError("Tracking population differs from the study")
        manifest.update(
            title="Where Did the Delay Go?",
            tracking=tracking,
            comparison=investigation.comparison(rows),
            investigation=investigation.narrative(tracking),
        )
        manifest["links"].update(investigation.LINKS)
        names.update(investigation.INPUTS, investigation.LINKS.values())
    manifest["files"] = {name: _hash(_path(root, name)) for name in sorted(names)}
    manifest["files"].update(
        {OUTPUTS[0]: hashlib.sha256(figure).hexdigest(), OUTPUTS[1]: hashlib.sha256(csv_bytes).hexdigest()}
    )
    manifest["claimDigest"] = _claim_digest(manifest)
    out = root / "publication"
    if approve:
        if (
            previous["status"] != "candidate"
            or previous["claimDigest"] != manifest["claimDigest"]
            or previous["files"] != manifest["files"]
        ):
            raise ValueError("Candidate changed; review a new candidate before approval")
        if datetime.date.fromisoformat(approve) > datetime.date.today():
            raise ValueError("Future review date")
        if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", approve):
            raise ValueError("Invalid review date")
        manifest.update(status="reviewed", reviewedDate=approve)
        manifest["claimDigest"] = _claim_digest(manifest)
    out.mkdir(exist_ok=True)
    if not approve:
        (out / "evidence.csv").write_bytes(csv_bytes)
        (out / "figure.png").write_bytes(figure)
    validate(manifest, root)
    (out / "manifest.json").write_text(
        json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )


def main():
    parser = argparse.ArgumentParser(description="Verify the offline publication manifest")
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--candidate", action="store_true")
    group.add_argument("--approve", metavar="YYYY-MM-DD")
    parser.add_argument("--tracking-root", type=Path, help="External study root for a checked ADS-B replay")
    args = parser.parse_args()
    if args.tracking_root and not (args.candidate or args.approve):
        parser.error("--tracking-root requires --candidate or --approve")
    manifest = json.loads((ROOT / "publication/manifest.json").read_text(encoding="utf-8"))
    if args.candidate or args.approve:
        from .archive import Store
        from .study import current

        with Store() as store:
            export(store, current(store), manifest, approve=args.approve, tracking_root=args.tracking_root)
        print("Publication", "reviewed" if args.approve else "candidate")
    else:
        validate(manifest)
        print("Publication manifest valid")


if __name__ == "__main__":
    main()
