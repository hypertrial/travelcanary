import json

import pytest

from aviation.adsb.source import address
from aviation.archive import canonical, digest
from scripts.rotation_alaska import assess, checked_hits, scan_key
from scripts.rotation_associate import classify, nearest
from scripts.rotation_suffix_proof import compress


def test_changed_leg_and_receipt_fail_closed(tmp_path):
    receipt = tmp_path / "receipt.json"
    receipt.write_text("{}")
    cache = tmp_path / "match.json"
    legs = [dict(takeoff=1)]
    cache.write_text(
        json.dumps(dict(rows=[], inputs=scan_key(tmp_path, legs), checksum=digest(canonical([]))))
    )
    assert checked_hits(tmp_path, legs, cache) == []
    with pytest.raises(ValueError, match="stale"):
        checked_hits(tmp_path, [dict(takeoff=2)], cache)
    receipt.write_text('{"new":true}')
    with pytest.raises(ValueError, match="stale"):
        checked_hits(tmp_path, legs, cache)


def test_competing_addresses_cannot_be_resolved_by_tail():
    leg = dict(flight="77", tail="N100AS")

    def hit(tail):
        return dict(
            icao=address(tail),
            calls={"ASA77": 2},
            tail=tail,
            origin=True,
            destination=False,
            source="0301",
            sha="example",
        )

    assert classify(leg, [hit("N100HA")])["status"] == "suffix"
    assert classify(leg, [hit("N100HA"), hit("N100AS")])["status"] == "ambiguous"
    assert classify(leg, [dict(hit("N100HA"), icao="abcdef")])["status"] == "address_conflict"
    assert classify(leg, [dict(hit("N100AS"), calls={"ASA77": 1})])["status"] == "unresolved"


def test_points_must_be_near_an_endpoint():
    leg = dict(takeoff=1000, landing=2000, Origin="AAA", Dest="BBB", flight="11")
    coords = {"AAA": (20, 30), "BBB": (25, 35)}
    pts = [(x, 20, 30, 2000, "ASA11") for x in (1000, 1400, 1500)]
    assert assess(pts, leg, coords)["origin"]
    assert assess(pts, leg, {"AAA": (40, 40), "BBB": (60, 60)}) is None
    assert nearest([(100,)], [(160,)]) is not None
    assert nearest([(100,)], [(161,)]) is None


def test_unmodified_runs_are_conservatively_enclosed():
    rows = [(10, 40, False), (12, 20, False), (42, 50, True), (55, 60, True), (61, 75, False)]
    assert list(compress(rows)) == [(10, 40, False), *rows[2:]]
