import hashlib
import json
from unittest.mock import patch

import pytest

from scripts.alaska_collect import transfer
from scripts.alaska_models import compare
from scripts.alaska_study import groups, repeat, signals


def test_grain_and_wrong_pair():
    ids = {
        k: dict(certificate_ids=json.dumps(refs), accepted_mainland=str(k == "b"), identity_status=status)
        for k, refs, status in [
            ("a", ["x", "y"], "confirmed"),
            ("b", ["x"], "wrong"),
            ("c", ["y"], "ambiguous"),
        ]
    }
    pairs = {"x": {"leg_a": "a", "leg_b": "b"}, "y": {"leg_a": "a", "leg_b": "c"}}
    frame = {"b": {"screen": "accepted", "era": "after"}}
    rows, counts = groups(ids, pairs, frame)
    assert [r["status"] for r in rows] == ["wrong", "unresolved"]
    assert counts["pairs"]["population"] == 2 and counts["after"]["wrong"] == 1
    with pytest.raises(ValueError, match="mainland keys"):
        groups(ids, pairs, {})


def test_independent_switch_does_not_borrow_conditional_dates():
    rows = [
        dict(day=d, label=label, tracked="N1HA", icao=i, assignment=a)
        for d, label, i, a in [
            (21, "old", "abc", "confirmed"),
            (22, "new", "abc", "unresolved"),
            (22, "control", "abc", "confirmed"),
        ]
    ]
    assert signals(rows, True) == {"old_days": [21], "new_days": []}
    assert signals(rows)["new_days"] == [22]
    assert repeat(rows, 21, 22) == [("N1HA", "abc")]
    rows[1]["icao"] = "def"
    assert not repeat(rows, 21, 22)


@pytest.mark.parametrize(
    ("first", "second", "restored", "control"),
    [
        ("BELL", "AIRBUS", True, False),
        (None, "BOEING", True, False),
        ("BOEING", "AIRBUS", False, True),
        ("OTHER", "OTHER", False, False),
    ],
)
def test_registry_screen_is_not_an_assignment(first, second, restored, control):
    with patch(
        "scripts.alaska_models.get_record", side_effect=[{"manufacturer": first}, {"manufacturer": second}]
    ):
        outcome = compare(None, dict(leg_id="a", FlightDate="2026-04-21", tail="N123AS"))
    assert outcome["restored"] == restored and outcome["both_listed"] == control


def test_download_resumes_and_rejects_bad_hash(tmp_path):
    tag = "v2026.04.20-planes-readsb-prod-0"
    name = tag + ".tar.aa"
    url = f"https://github.com/adsblol/globe_history_2026/releases/download/{tag}/{name}"
    asset = dict(
        name=name, browser_download_url=url, size=4, digest="sha256:" + hashlib.sha256(b"good").hexdigest()
    )
    tmp = tmp_path / (name + ".partial")
    tmp.write_bytes(b"go")

    def run(cmd, check):
        assert cmd[-1] == url and "-C" in cmd and "--limit-rate" in cmd
        assert tmp.read_bytes() == b"go"
        tmp.write_bytes(b"good")

    with (
        patch("scripts.alaska_collect.shutil.disk_usage") as space,
        patch("scripts.alaska_collect.subprocess.run", side_effect=run),
    ):
        space.return_value.free = 200 * 1024**3
        transfer(tmp_path, tag, asset, 0, True)
    assert (tmp_path / name).read_bytes() == b"good"
    (tmp_path / name).write_bytes(b"oops")
    with pytest.raises(ValueError, match="changed retained"):
        transfer(tmp_path, tag, asset, 0, True)
    with pytest.raises(ValueError, match="invalid asset"):
        transfer(tmp_path, tag, dict(asset, browser_download_url="http://invalid"), 0, True)
