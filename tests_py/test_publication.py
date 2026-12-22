import datetime
import io
import json
from pathlib import Path
from unittest.mock import patch

import pytest
from PIL import Image

from aviation import publication


class Store:
    def editions(self, month, kind):
        return [{"sha": "a" * 64, "url": "https://example.org/source"}]


def test_draft_rejects_claims(tmp_path):
    manifest = dict(
        schema=1,
        status="draft",
        title="Title",
        period="Period",
        interpretation="Meaning",
        limitation="Air return caveat",
        links={},
    )
    publication.validate(manifest, tmp_path)
    with pytest.raises(ValueError):
        publication.validate(dict(manifest, result="unverified"), tmp_path)


def test_candidate_approval_and_tamper(tmp_path):
    for name in (*publication.INPUTS, "research/README.md", "docs/study.md"):
        path = tmp_path / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(name)
    metadata = dict(
        title="Title",
        period="Period",
        interpretation="Meaning",
        limitation="Air return caveat",
        links={"Evidence": "research/README.md", "Methods": "docs/study.md"},
    )
    study = dict(
        coverage=[dict(month="2026-03")],
        feature={
            "flight": dict(
                carrier="WN",
                flight="247",
                origin="LAS",
                destination="SNA",
                date="2026-06-01",
                arrivalDelay="127",
            )
        },
        rows=[
            {
                "month": f"2026-{m:02d}",
                "code": c,
                "matched": True,
                "zero": z,
                "impliedLate": 100,
                "missingCauses": int(c == "AA" and m == 7),
            }
            for m in range(3, 11)
            for c, z in (("WN", 2), ("AA", 1))
        ],
    )
    totals = dict(zero=16, peerMissing=1)
    with (
        patch("aviation.study.qualify") as qualify,
        patch("aviation.independent.crosscheck", return_value=totals),
    ):
        publication.export(Store(), study, metadata, tmp_path)
        manifest_path = tmp_path / "publication/manifest.json"
        candidate = json.loads(manifest_path.read_text())
        assert candidate["status"] == "candidate"
        publication.validate(candidate, tmp_path)
        figure = tmp_path / "publication/figure.png"
        original = figure.read_bytes()
        encoded = io.BytesIO()
        with Image.open(figure) as image:
            image.save(encoded, format="PNG", compress_level=1)
            image.putpixel((0, 0), (255, 0, 0))
            changed = io.BytesIO()
            image.save(changed, format="PNG")
        assert original != encoded.getvalue()
        with (
            patch.object(publication, "_figure", return_value=changed.getvalue()),
            pytest.raises(ValueError, match="figure differs"),
        ):
            publication.validate(candidate, tmp_path)
        with patch.object(publication, "_figure", return_value=encoded.getvalue()):
            publication.export(Store(), study, metadata, tmp_path, approve=datetime.date.today().isoformat())
        assert figure.read_bytes() == original
        reviewed = json.loads(manifest_path.read_text())
        assert reviewed["status"] == "reviewed"
        assert qualify.call_count == 2
        publication.validate(reviewed, tmp_path)
        reviewed["interpretation"] = "Changed"
        with pytest.raises(ValueError, match="Claim digest"):
            publication.validate(reviewed, tmp_path)
        with pytest.raises(ValueError, match="Candidate changed"):
            publication.export(Store(), study, metadata, tmp_path, approve=datetime.date.today().isoformat())
        (tmp_path / "publication/evidence.csv").write_text("changed")
        with pytest.raises(ValueError, match="digest mismatch"):
            publication.validate(json.loads(manifest_path.read_text()), tmp_path)


def test_qualification_failure_writes_nothing(tmp_path):
    with (
        patch("aviation.study.qualify", side_effect=ValueError("unqualified")),
        pytest.raises(ValueError, match="unqualified"),
    ):
        publication.export(object(), {}, {}, tmp_path)
    assert not (tmp_path / "publication").exists()


def test_rejects_escaping_link():
    with pytest.raises(ValueError):
        publication._path(Path("/tmp"), "../secret")


def test_supplement_matches_evidence_and_rejects_resealed_edits():
    import copy
    import csv

    from aviation import investigation
    from aviation.adsb.publication import EXPECTED

    with (publication.ROOT / "publication/evidence.csv").open(newline="") as stream:
        rows = list(csv.DictReader(stream))
    valid = dict(
        tracking=EXPECTED,
        comparison=investigation.comparison(rows),
        investigation=investigation.narrative(EXPECTED),
        links=investigation.LINKS,
        files=dict.fromkeys(investigation.INPUTS),
    )
    investigation.validate(valid, rows)
    assert valid["comparison"]["southwest"] == [165, 268927, "0.0614%"]
    assert valid["investigation"]["hours"] == "563h 26m"
    for change in (
        lambda m: m["tracking"].update(version=True),
        lambda m: m["tracking"]["examples"][0].update(registration="private"),
        lambda m: m["tracking"]["returns"].reverse(),
        lambda m: m["comparison"]["months"].reverse(),
        lambda m: m.pop("investigation"),
        lambda m: m["files"].pop("aviation/adsb/archive.py"),
        lambda m: m["links"].pop("Aircraft tracking investigation"),
    ):
        altered = copy.deepcopy(valid)
        change(altered)
        altered["claimDigest"] = publication._claim_digest(altered)
        with pytest.raises(ValueError, match="supplement"):
            investigation.validate(altered, rows)
