import hashlib
import json

import pytest

from scripts.alaska4_checks import cuts, schedule
from scripts.alaska4_report import files, review_signals, reviews


def test_adjudication_requires_independent_review_and_operation_keys(tmp_path):
    def source(family):
        h = hashlib.sha256(family.encode()).hexdigest()
        (tmp_path / h).write_text(family)
        return dict(
            path=h,
            sha256=h,
            url="https://" + family + ".example",
            family=family,
            registration="N123HA",
            icao="abcdef",
        )

    flight = dict(
        FlightDate="2026-04-21",
        flight="11",
        Origin="AAA",
        Dest="BBB",
        takeoff="1000",
        landing="4000",
        both_endpoints="True",
    )
    op = dict(
        source("airport"),
        date=flight["FlightDate"],
        origin="AAA",
        destination="BBB",
        flight="11",
        independent_of=["adsb", "bts", "registry"],
        operating_carrier="AS",
        takeoff_utc=1000,
        landing_utc=4000,
        unique_movement=True,
    )
    packet = dict(
        leg_id="x",
        reviewer="first",
        blinded=True,
        lineage_reviewed=True,
        registry=dict(source("FAA"), valid_from="2025-01-01", valid_through="2027-01-01"),
        operation=op,
    )

    def result():
        return reviews(tmp_path, {"x": dict(tracked="N123HA", icao="abcdef")}, {"x": flight})["x"]

    (tmp_path / "a.json").write_text(json.dumps(packet))
    assert result() == "pending"
    other = tmp_path / "b.json"
    other.write_text(json.dumps(packet))
    with pytest.raises(ValueError, match="duplicate"):
        result()
    packet["reviewer"] = "second"
    other.write_text(json.dumps(packet))
    assert result() == "confirmed"
    op["landing_utc"] = 4001
    other.write_text(json.dumps(packet))
    assert result() == "disputed"
    op["landing_utc"] = 5000
    other.write_text(json.dumps(packet))
    with pytest.raises(ValueError, match="time conflict"):
        result()
    op.pop("operating_carrier")
    other.write_text(json.dumps(packet))
    with pytest.raises(ValueError, match="carrier"):
        result()


def test_linked_inputs_blocked(tmp_path):
    (tmp_path / "link").symlink_to(tmp_path / "file")
    with pytest.raises(ValueError, match="linked"):
        files(tmp_path)


def test_adjacent_vs_staggered():
    a = dict(day="21", route="a", tracked="x", review="confirmed", label="old")
    b = dict(a, day="22", label="new")
    c = dict(a, day="25", review="pending", route="b", tracked="y", label="new")
    assert review_signals([a, b, c]) == {"old_days": [21], "new_days": [22]}
    assert [r["possible"] for r in cuts([a, b, c])] == [1, 25, 1, 25]
    assert cuts([a, dict(b, day="20")])[0]["possible"] == 0


def test_route_counts_cannot_hide_duplicates():
    rows = [
        dict(date="2026-10-03", tail="T", origin=a, destination=b, flight=str(i))
        for a, b in [("HNL", "OGG"), ("OGG", "HNL")]
        for i in range(3)
    ]
    assert schedule(rows)[0]["fits"]
    rows[-1] = rows[-2]
    assert not schedule(rows)[0]["fits"]


def test_restart_requires_prior_packet_bytes(tmp_path):
    from scripts.alaska4_report import packet_history

    inbox = tmp_path / "incoming"
    inbox.mkdir()
    packet = inbox / "review.json"
    packet.write_text("{}")
    prior = files(inbox)
    edition = tmp_path / "report-original"
    edition.mkdir()
    (edition / "manifest.json").write_text(json.dumps({"inputs": "pins", "packets": prior}))
    (tmp_path / "report-interrupted").mkdir()
    (tmp_path / "report-interrupted/manifest.json.tmp").write_text("{")
    (inbox / "next.json").write_text("{}")
    assert len(packet_history(tmp_path, "pins")) == 2
    packet.write_text("changed")
    with pytest.raises(ValueError, match="append-only"):
        packet_history(tmp_path, "pins")
    packet.unlink()
    with pytest.raises(ValueError, match="append-only"):
        packet_history(tmp_path, "pins")


def test_schedule_claim_needs_both_registry_snapshots():
    from scripts.alaska4_report import check_schedule

    evidence = dict(days=29, fits=29, first="2026-10-03", last="2026-10-31", models={"737-890": 40}, tails=20)
    check_schedule(evidence)
    for change in (dict(fits=28), dict(models={"737-890": 39, "missing": 1})):
        with pytest.raises(ValueError, match="October"):
            check_schedule(evidence | change)
