from scripts.mainland_challenge import endpoint_classify, perturb


def hit(origin, destination):
    return {
        "icao": "a00001",
        "tail": "N1",
        "origin": origin,
        "destination": destination,
        "calls": {"ASA123": 2},
        "source": "0101",
        "sha": "abc",
    }


def test_perturb_preserves_interval_and_original():
    leg = {"takeoff": "100000", "landing": "101000", "flight": "123"}
    shifted = perturb(leg, "shift_-3600", "456")
    assert (shifted["takeoff"], shifted["landing"]) == ("96400", "97400")
    assert perturb(leg, "wrong_callsign", "456")["flight"] == "456"
    assert leg["flight"] == "123" and leg["takeoff"] == "100000"


def test_endpoint_filter_reuses_matcher():
    leg = {"flight": "123", "tail": "N1"}
    only_origin = [hit(True, False)]
    assert endpoint_classify(leg, only_origin, "destination")["status"] == "unresolved"
    assert endpoint_classify(leg, only_origin, "both")["status"] == "unresolved"
    assert endpoint_classify(leg, only_origin, "origin")["status"] != "unresolved"


def test_endpoint_requires_unique_address_before_combining_days():
    from aviation.adsb.source import address

    leg = {"flight": "123", "tail": "N123AS"}
    first = hit(True, False) | {"icao": address("N123AS"), "tail": "N123AS"}
    second = hit(False, True) | {"icao": address("N123AS"), "tail": "N123AS", "source": "0102"}
    assert endpoint_classify(leg, [first, second], "both")["status"] == "same"
    competitor = hit(True, False) | {"icao": address("N124AS"), "tail": "N124AS"}
    assert endpoint_classify(leg, [first, second, competitor], "both")["status"] == "ambiguous"


def test_inventory_keeps_first_matching_trace(tmp_path, monkeypatch):
    import json

    from scripts import mainland_challenge as challenge

    folder = tmp_path / "0101"
    folder.mkdir()
    selected = [{"icao": ident, "sha256": ident} for ident in ("a00001", "a00002")]
    (folder / "receipt.json").write_text(json.dumps({"day": "0101", "selected": selected}))
    for item in selected:
        (folder / (item["icao"] + ".json.gz")).touch()
    monkeypatch.setattr(challenge, "parse_trace", lambda path: ("N123AS", []))

    def points(day, ident, sha):
        return [
            (t, 1, 2, 1000, "ASA123" if ident == "a00001" else "ASA456", "adsb_icao") for t in (100, 101, 102)
        ]

    records = challenge.load_inventory(folder, points)
    assert len(records) == 2
    assert [r[0] for r in records if len(r[5].get("ASA123", [])) >= 2] == ["a00001"]

    leg = {
        "flight": "123",
        "tail": "N123AS",
        "takeoff": "100",
        "landing": "102",
        "Origin": "AAA",
        "Dest": "BBB",
    }
    coords = {"AAA": (1, 2), "BBB": (1, 2)}
    accepted = []
    for ident, sha, registration, ps, _, _ in records:
        result = challenge.assess(ps, leg, coords)
        if result:
            accepted.append({"icao": ident, "tail": registration, "source": "0101", "sha": sha, **result})
    assert [r["icao"] for r in accepted if r["calls"].get("ASA123", 0) >= 2] == ["a00001"]


def test_service_comparisons_preserves_timing_and_identity():
    from collections import defaultdict

    from scripts.mainland_challenge import service_comparisons

    leg = {
        "FlightDate": "2026-01-02",
        "Origin": "AAA",
        "Dest": "BBB",
        "flight": "123",
        "takeoff": "100",
        "landing": "200",
    }
    index = defaultdict(list)
    index["2026-01-02", "AAA", "BBB", "123"] = [{"leg_id": "row1", "takeoff": "160", "landing": "260"}]
    index["2026-01-03", "AAA", "BBB", "123"] = [{"leg_id": "row2", "takeoff": "100", "landing": "200"}]
    assert service_comparisons(leg, index) == [
        {"leg_id": "row1", "takeoff_delta_seconds": 60, "landing_delta_seconds": 60}
    ]
