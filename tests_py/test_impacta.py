import pytest

from scripts.impacta import assignment_conflict, run


def test_assignment_disagreement_and_missing_values():
    assert not assignment_conflict(
        [{"registration": " n1ha "}, {"registration": "N1HA"}, {"status": "no_archive"}]
    )
    assert assignment_conflict([{"registration": "N1HA"}, {"registration": "N1AS"}])
    assert not assignment_conflict([])


def test_existing_output_is_rejected(tmp_path):
    output = tmp_path / "output"
    output.mkdir()
    with pytest.raises(ValueError, match="fresh private output"):
        run(tmp_path, output)
