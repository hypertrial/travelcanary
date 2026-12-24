import csv

import pytest

from scripts.alaska4_identity import boundary_additions, table


def test_table_rejects_duplicate_and_empty_leg_ids(tmp_path):
    path = tmp_path / "rows.csv"
    for identifiers in (["a", "a"], ["a", ""]):
        with path.open("w", newline="") as f:
            writer = csv.writer(f)
            writer.writerow(["leg_id", "value"])
            writer.writerows((identifier, "x") for identifier in identifiers)
        with pytest.raises(ValueError, match="duplicate or empty"):
            table(path)


def test_table_preserves_distinct_legs(tmp_path):
    path = tmp_path / "rows.csv"
    path.write_text("leg_id,value\na,one\nb,two\n")
    assert table(path)["b"]["value"] == "two"


def test_boundary_requires_unchanged_complete_original_frame():
    original = {"a": {"leg_id": "a", "label": "control"}}
    added = {"leg_id": "b", "label": "new"}
    assert boundary_additions(original, {**original, "b": added}) == {"b": added}
    with pytest.raises(ValueError, match="original frame"):
        boundary_additions(original, {"b": added})
    with pytest.raises(ValueError, match="changed"):
        boundary_additions(original, {"a": {"leg_id": "a", "label": "old"}})
    with pytest.raises(ValueError, match="schema"):
        boundary_additions(original, {**original, "b": {"leg_id": "b"}})
