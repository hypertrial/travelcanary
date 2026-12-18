import pytest

from aviation.publish import kit
from aviation.study import validate_kit


def test_replay_kit_binds_exact_investigation_and_coverage(tmp_path):
    path = tmp_path / "kit.zip"
    original = kit([], {}, [], {"feature": None, "flights": []})
    path.write_bytes(original)
    validate_kit(path, original)
    for changed in (
        kit([], {}, [{"month": "2026-05"}], {"feature": None, "flights": []}),
        kit([], {}, [], {"feature": {"zero": 99}, "flights": []}),
    ):
        with pytest.raises(ValueError, match="differs"):
            validate_kit(path, changed)
