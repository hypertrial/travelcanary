import json
from pathlib import Path
from unittest.mock import patch

import pytest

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
        publication.export(Store(), study, metadata, tmp_path, approve="2026-12-20")
        reviewed = json.loads(manifest_path.read_text())
        assert reviewed["status"] == "reviewed"
        assert qualify.call_count == 2
        publication.validate(reviewed, tmp_path)
        reviewed["interpretation"] = "Changed"
        with pytest.raises(ValueError, match="Claim digest"):
            publication.validate(reviewed, tmp_path)
        with pytest.raises(ValueError, match="Candidate changed"):
            publication.export(Store(), study, metadata, tmp_path, approve="2026-12-20")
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
