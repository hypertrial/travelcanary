import pytest

from scripts.rotation_certify import generate
from scripts.rotation_error import solver_check
from scripts.rotation_reader import render, require, unique
from scripts.rotation_suffix_proof import generate as suffix


def test_reject_unsafe_witnesses():
    for field in [0, 1, 4, 7]:
        row = ["2026-01", 2, "2026-01", 3, 1, 10, 3, 12]
        row[field] = "-/\n#eval 0"
        with pytest.raises(ValueError):
            list(generate([row]))
    with pytest.raises(ValueError):
        list(suffix([[("junk", 4, False)]]))


def test_reader_rejects_mixed_inputs(tmp_path):
    with pytest.raises(ValueError):
        unique([{"row": 3}, {"row": 3}], "row")
    p = tmp_path / "proof"
    p.write_text("changed")
    with pytest.raises(ValueError):
        require(p, "x")


def test_offline_render_escapes_payload():
    html = render([["</script><img src=x>"]], "<img src=x>")
    assert "<img" not in html
    assert html.count("</script>") == 1


def test_position_error_model():
    solver_check()
