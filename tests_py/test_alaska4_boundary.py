import gzip
import json

import pytest

from scripts.alaska4_boundary import compare_hits, independent, reconcile


def test_rebuild_distinguishes_ground_and_window(tmp_path):
    points = [
        [t, 0, x, alt, None, None, None, None, {"flight": "ASA001 "}, None]
        for t, x, alt in [(0, 0, 100), (12, 0, 200), (14, 0, 200), (500, 1, "ground"), (591, 1, 100)]
    ]
    leg = dict(takeoff=1000, landing=1500, flight="1", leg_id="x", Origin="A", Dest="B", tail="T")
    path = tmp_path / "aaaaaa.json.gz"

    def build():
        path.write_bytes(
            gzip.compress(json.dumps(dict(timestamp=1000, icao="aaaaaa", trace=points)).encode())
        )
        return independent(tmp_path, [leg], {"A": (0, 0), "B": (0, 1)})

    a = build()
    assert a[0]["origin"] and a[0]["exact"] and not a[0]["destination"]
    points[-1][0] = 590
    b = build()
    assert b[0]["destination"]
    with pytest.raises(ValueError, match="disagreement"):
        compare_hits(a, b)
    with pytest.raises(ValueError, match="duplicate"):
        compare_hits(a + a, a)


def test_boundary_drift_fails_closed():
    prior = {"a": {"utc_days_required": "0430"}}
    with pytest.raises(ValueError, match="population"):
        reconcile(prior, {}, {}, {})
    with pytest.raises(ValueError, match="unrelated"):
        reconcile(prior, {"a": {}}, {}, {})
    with pytest.raises(ValueError, match="lost"):
        reconcile(prior, prior, prior, {})
    with pytest.raises(ValueError, match="association"):
        reconcile(prior, prior, prior, {"a": {}})
