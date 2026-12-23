import gzip
import json

import pytest

from scripts.rotation_island_replay import check_trace, distance_km


@pytest.fixture
def trace():
    return {
        "icao": "a5d814",
        "r": "N476HA",
        "timestamp": 1000,
        "trace": [
            [0, 21.3, -157.9, 1000, None, None, None, None, {"flight": "ASA0123 "}],
            [300, 21.0, -157.0, 2000, None, None, None, None, {"flight": "ASA123"}],
            [600, 20.9, -156.4, 1000, None, None, None, None, {"flight": "ASA123"}],
        ],
    }


def run(trace):
    data = gzip.compress(json.dumps(trace).encode())
    check_trace(
        data,
        "a5d814",
        "N476HA",
        "123",
        1000,
        1600,
        "HNL",
        "OGG",
        {"HNL": (21.3, -157.9), "OGG": (20.9, -156.4)},
    )


def test_witness(trace):
    run(trace)
    assert distance_km(21.3, -157.9, (21.3, -157.9)) == 0


@pytest.mark.parametrize(
    "mutation, message",
    [
        (lambda t: t.update(r="N477HA"), "trace identity"),
        (lambda t: t["trace"][0][8].update(flight="ASA124"), "insufficient callsign points"),
        (lambda t: t["trace"][0].__setitem__(1, 19.0), "missing airport endpoint"),
        (lambda t: t["trace"][-1].__setitem__(1, 19.0), "missing airport endpoint"),
        (lambda t: t["trace"][0].__setitem__(3, "ground"), "insufficient callsign points"),
    ],
)
def test_rejects_bad_witness(trace, mutation, message):
    mutation(trace)
    with pytest.raises(ValueError, match=message):
        run(trace)
