import copy

import pytest

from aviation import alaska_publication


def test_committed_package_validates():
    manifest = alaska_publication.validate_publication()
    assert manifest["status"] == "preliminary"
    assert manifest["slug"] == "alaska-hawaiian-registrations"
    assert manifest["counts"]["mainland"]["before"] == {"flagged": 7304, "total": 13257}
    assert manifest["counts"]["mainland"]["after"] == {"flagged": 0, "total": 22955}
    assert manifest["mainlandBeforeShare"] == "55.1%"


def test_evidence_rows_reconcile_headline_counts():
    rows = {(r["section"], r["period"], r["label"]): r for r in alaska_publication.evidence_rows()}
    assert (
        rows[("mainland_flagged", "before_2026-04-22", "Flagged after AS-to-HA correction")]["count"] == 7304
    )
    assert rows[("interisland_adjacent", "2026-04-22", "HA suffix")]["count"] == 133
    assert (
        rows[("search", "2026-01-01_to_2026-10-31", "Records with qualifying independent decisions")]["count"]
        == 0
    )


def test_validate_counts_rejects_out_of_range_claims():
    counts = copy.deepcopy(alaska_publication.COUNTS)
    counts["mainland"]["before"]["flagged"] = counts["mainland"]["before"]["total"] + 1
    with pytest.raises(ValueError):
        alaska_publication.validate_counts(counts)

    counts = copy.deepcopy(alaska_publication.COUNTS)
    counts["ambiguity"]["errorHigh"] = counts["ambiguity"]["dualEligible"] + 1
    with pytest.raises(ValueError):
        alaska_publication.validate_counts(counts)


def test_figure_is_png():
    data = alaska_publication._figure_bytes()
    assert data.startswith(b"\x89PNG\r\n\x1a\n")
