from pathlib import Path

import pytest

from aviation.adsb.publication import _rows, _time, project


def test_local_time_rounds_observation_and_changes_day():
    assert _time("2024-01-02T05:10:10.000Z", "Pacific/Honolulu") == "7:10 PM"
    assert _time("2024-07-07T15:02:30Z", "America/Los_Angeles") == "8:03 AM"
    with pytest.raises(ValueError):
        _time("2024-01-02T11:00:00+01:00", "America/Los_Angeles")


def test_invalid_csv_and_incomplete_replay_fail_closed(tmp_path: Path):
    bad = tmp_path / "bad.csv"
    bad.write_text("a,a\n1,2\n")
    with pytest.raises(ValueError):
        _rows(bad)
    (tmp_path / "summary.csv").write_text("date,flight\n")
    for name in ("comparison", "inventory", "candidates"):
        (tmp_path / f"{name}.csv").write_text("date,flight\n")
    with pytest.raises(ValueError):
        project(tmp_path)
