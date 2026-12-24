import json

import pytest

from scripts.alaska_proof import POPULATIONS, certify, check_z3, summarize, validate


def sample():
    return {
        "groups": {
            name: {"population": n, "confirmed": n, "wrong": 0, "unresolved": 0}
            for name, n in POPULATIONS.items()
        },
        "old_days": [],
        "new_days": [],
    }


def test_bound_is_strict_and_unresolved_is_adverse():
    data = sample()
    data["groups"]["pairs"].update(confirmed=943, unresolved=9)
    summary = summarize(data, validate(data))
    assert summary["groups"]["pairs"]["worst_case_strictly_below_one_percent"]
    data["groups"]["pairs"].update(confirmed=942, unresolved=10)
    summary = summarize(data, validate(data))
    assert not summary["groups"]["pairs"]["worst_case_strictly_below_one_percent"]
    check_z3(data, summary)


def test_transition_bounds_and_conflicting_observations():
    data = sample()
    assert validate(data) == list(range(1, 32))
    data.update(old_days=[1, 20], new_days=[22, 23])
    assert validate(data) == [21, 22]
    data["old_days"].append(21)
    assert validate(data) == [22]
    data["old_days"].append(22)
    assert validate(data) == []
    check_z3(data, summarize(data, []))


def test_invalid_accounting_and_types():
    data = sample()
    data["groups"]["before"]["confirmed"] -= 1
    with pytest.raises(ValueError, match="accounting"):
        validate(data)
    data = sample()
    data["groups"]["pairs"]["wrong"] = True
    with pytest.raises(ValueError, match="Invalid count"):
        validate(data)
    data = sample()
    data["old_days"] = [0]
    with pytest.raises(ValueError, match="Invalid observation"):
        validate(data)


def test_lean_and_z3_certificate(tmp_path):
    data = sample()
    data.update(old_days=[21], new_days=[22])
    path = tmp_path / "input.json"
    path.write_text(json.dumps(data))
    result = certify(path, tmp_path / "result")
    assert result["unique_transition_day"] == 22
    assert result["lean"] == result["z3"] == "checked"
    assert (tmp_path / "result" / "AlaskaCertificate.lean").is_file()
    assert "source correctness" in result["scope"]
    with pytest.raises(FileExistsError):
        certify(path, tmp_path / "result")


def test_infeasible_transition_is_checked_by_lean_and_z3(tmp_path):
    data = sample()
    data.update(old_days=[22], new_days=[22])
    path = tmp_path / "input.json"
    path.write_text(json.dumps(data))
    result = certify(path, tmp_path / "result")
    assert result["possible_transition_days"] == []
    assert result["unique_transition_day"] is None
    assert result["lean"] == result["z3"] == "checked"


def test_after_april_is_a_candidate_only():
    data = sample()
    data["old_days"] = [30]
    assert validate(data) == [31]
    for field in ("old_days", "new_days"):
        with pytest.raises(ValueError, match="Invalid observation"):
            validate({**data, field: [31]})
