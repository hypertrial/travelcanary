import json

import pytest

from scripts import rotation_inventory as inventory


def test_inventory_routes_sources_and_selection_and_rejects_missing(tmp_path, monkeypatch):
    monkeypatch.setattr(inventory, "INVENTORY", {"0101": (1, 0), "0301": (2, 1)})
    monkeypatch.setattr(inventory.rotation_raw, "population", lambda work: ({"N1"}, set()))
    calls = []

    def completed(source, output, day, tails, broad):
        calls.append((source, day, tails, broad))
        return (output / day).exists()

    def extract(source, output, day, tails, budget, lock, broad):
        folder = output / day
        folder.mkdir()
        selected, unreadable = inventory.INVENTORY[day]
        (folder / "receipt.json").write_text(
            json.dumps({"selected": [None] * selected, "unreadable": [None] * unreadable})
        )

    monkeypatch.setattr(inventory.rotation_raw, "completed", completed)
    monkeypatch.setattr(inventory.rotation_raw, "extract_day", extract)
    adsb, extra, work, output = (tmp_path / p for p in ("adsb", "extra", "work", "output"))
    with pytest.raises(ValueError, match="Missing inventory directory"):
        inventory.run(adsb, extra, work, output)
    inventory.run(adsb, extra, work, output, extract=True)
    assert calls == [
        (extra, "0101", {"N1"}, False),
        (extra, "0101", {"N1"}, False),
        (adsb, "0301", {"N1"}, True),
        (adsb, "0301", {"N1"}, True),
    ]
    calls.clear()
    inventory.run(adsb, extra, work, output)
    assert len(calls) == 2
    (output / "0301" / "receipt.json").write_text('{"selected": [], "unreadable": []}')
    with pytest.raises(ValueError, match="Inventory count mismatch: 0301"):
        inventory.run(adsb, extra, work, output)


def test_inventory_rejects_unexpected_and_missing_dates(tmp_path, monkeypatch):
    monkeypatch.setattr(inventory, "INVENTORY", {"0101": (0, 0)})
    monkeypatch.setattr(inventory.rotation_raw, "population", lambda work: (set(), set()))
    monkeypatch.setattr(inventory.rotation_raw, "completed", lambda *args: False)
    output = tmp_path / "out"
    output.mkdir()
    (output / ".0101-incomplete").mkdir()
    with pytest.raises(ValueError, match="Missing inventory date: 0101"):
        inventory.run(tmp_path, tmp_path, tmp_path, output)
    (output / "unexpected").mkdir()
    with pytest.raises(ValueError, match="Unexpected inventory entries"):
        inventory.run(tmp_path, tmp_path, tmp_path, output)
