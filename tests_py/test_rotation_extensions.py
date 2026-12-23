import gzip
import json
from fractions import Fraction

import pytest

from scripts.rotation_envelopes import mapping
from scripts.rotation_other_match import match, parse_trace
from scripts.rotation_standardize import paired, weighted


def test_compression_preserves_changed_positions():
    rows = [(10, 20, "x", 1, False), (12, 23, "x", 2, False), (21, 30, "x", 3, True)]
    assert [r[-1] for r in mapping(rows, [(10, 23, False), (21, 30, True)])] == [0, 0, 1]
    with pytest.raises(ValueError):
        list(mapping(rows, [(10, 22, False), (21, 30, True)]))
    with pytest.raises(ValueError):
        list(mapping(rows, [(10, 30, False)]))


def test_equal_weighted_population_and_day_pairing():
    assert weighted([(1, 2, 1, 1, 0, 1), (3, 1, 0, 1, 3, 0)]) == [
        Fraction(3, 7),
        Fraction(11, 14),
        Fraction(4, 7),
        Fraction(3, 14),
    ]
    assert paired([(10, 1, 2), (20, 2, 4)])["paired_date_cluster_se"] == 0
    with pytest.raises(ValueError):
        weighted([(1, 0, 0, 0, 0, 0)])


def test_non_alaska_trace(tmp_path):
    p = tmp_path / "abcdef.json.gz"
    points = [[n, 20, 30, 800, 0, 0, 0, 0, {"flight": "FFT0123 "}, "adsb_icao"] for n in range(3)]
    p.write_bytes(gzip.compress(json.dumps(dict(icao="abcdef", timestamp=1, trace=points)).encode()))
    _, trace = parse_trace(p)
    leg = dict(
        Origin="A",
        Dest="B",
        olat=20,
        olon=30,
        dlat=21,
        dlon=30,
        call="FFT123",
        flight="123",
        takeoff=1,
        landing=600,
    )
    assert len(match(leg, trace)) == 3
    assert match(dict(leg, call="FFT125"), trace) is None
