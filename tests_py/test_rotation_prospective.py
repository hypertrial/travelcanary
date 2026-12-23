import calendar
from datetime import date, timedelta

import pytest

from scripts.rotation_prospective import MONTHS, eligibility, freeze, simultaneous_intervals, verify_lock


def receipts():
    result = []
    for i, month in enumerate(MONTHS):
        y, m = map(int, month.split("-"))
        result.append(
            dict(
                month=month,
                dates=[date(y, m, d).isoformat() for d in range(1, calendar.monthrange(y, m)[1] + 1)],
                original_release=True,
                previously_unseen=True,
                receipt_verified=True,
                sha256=f"{i + 1:064x}",
            )
        )
    return result


def test_freeze_is_immutable_and_metadata_gate_fails_closed(tmp_path):
    lock = freeze(tmp_path)
    verify_lock(lock)
    with pytest.raises(FileExistsError):
        freeze(tmp_path)
    assert eligibility(lock, receipts())["eligible"] is False
    with pytest.raises(ValueError, match="12 consecutive"):
        eligibility(lock, receipts()[:-1])
    changed = receipts()
    changed[0]["previously_unseen"] = False
    with pytest.raises(ValueError, match="blindness"):
        eligibility(lock, changed)
    changed = receipts()
    changed[0]["dates"].pop()
    with pytest.raises(ValueError, match="coverage"):
        eligibility(lock, changed)
    with pytest.raises(ValueError, match="differs"):
        verify_lock({**lock, "protocol_sha256": "x"})


def test_paired_resampling_and_simultaneous_intervals():
    start = date(2026, 11, 1)
    rows = [
        ((start + timedelta(days=i)).isoformat(), [(i % 2, 1), (i % 2, 1), (1 if i % 2 else -1, 1)])
        for i in range(40)
    ]
    result = simultaneous_intervals(rows, draws=300, seed=3)
    assert result == simultaneous_intervals(rows, draws=300, seed=3)
    assert result[0]["estimate"] == result[1]["estimate"] == 0.5
    assert result[0]["interval"] == result[1]["interval"]
    assert result[2]["estimate"] == 0
    assert result[2]["interval"][0] < 0 < result[2]["interval"][1]
    assert result[0]["represented_dates"] == 40
    assert (
        simultaneous_intervals(rows[:29], draws=10)[0]["interval_withheld"]
        == "fewer than 30 represented dates"
    )
    constant = [(day, [(1, 1)] * 3) for day, _ in rows]
    assert simultaneous_intervals(constant, draws=10)[0]["interval_withheld"] == "degenerate distribution"
    with pytest.raises(ValueError, match="duplicate"):
        simultaneous_intervals(rows + rows[:1], draws=1)


def test_calendar_alias_and_negative_proportions():
    values = [(0, 1), (1, 1), (-1, 1)]
    with pytest.raises(ValueError, match="duplicate"):
        simultaneous_intervals([("20261101", values), ("2026-11-01", values)], draws=1)
    for k in (0, 1):
        bad = values.copy()
        bad[k] = (-1, 1)
        with pytest.raises(ValueError, match="invalid"):
            simultaneous_intervals([("2026-11-01", bad)], draws=1)
