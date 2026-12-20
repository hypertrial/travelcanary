from unittest.mock import Mock

import pytest

from aviation.frozen import acquire


def test_frozen_inventory_and_retry():
    store = Mock()
    store.setting.side_effect = lambda key, default: default
    store.editions.return_value = []
    store.acquire.side_effect = lambda m, k, urls: (
        "HTTP 403" if (m, k) == ("2026-03", "flights") else "available"
    )
    with pytest.raises(ValueError, match="2026-03 flights"):
        acquire(store)
    assert store.acquire.call_count == 48
    assert [c.args[0] for c in store.acquire.call_args_list if c.args[1] == "flights"] == [
        "2025-11",
        "2025-12",
        *[f"2026-{m:02d}" for m in range(1, 11)],
    ]
    store.editions.side_effect = lambda m, k: [] if (m, k) == ("2026-03", "flights") else [{"sha": "known"}]
    store.acquire.reset_mock(side_effect=True)
    store.acquire.return_value = "available"
    acquire(store)
    assert store.acquire.call_count == 1
    assert store.original.call_count == 47


def test_frozen_rejects_moving_window():
    store = Mock()
    store.setting.return_value = "2026-11"
    with pytest.raises(ValueError, match="separate"):
        acquire(store)
    store.acquire.assert_not_called()
