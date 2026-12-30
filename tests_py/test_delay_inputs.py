import csv
import io
import zipfile

import pytest

from aviation import delay_inputs as inputs


def archive(tmp_path, rows):
    buffer = io.StringIO(newline="")
    writer = csv.writer(buffer)
    writer.writerow(["FlightDate", "Reporting_Airline", *inputs.NUMERIC])
    writer.writerows(rows)
    path = tmp_path / "source.zip"
    with zipfile.ZipFile(path, "w") as z:
        z.writestr("source.csv", buffer.getvalue())
    return path


def flight(*values):
    return ["2024-01-03", "AA", *values]


def test_recount_partitions_missing_negative_and_nonconserving(tmp_path):
    path = archive(
        tmp_path,
        [
            flight(0, 0, 15, 1, 0, 10, 5, 0, 0, 0),
            flight(0, 0, 18, 1, 9, 0, 0, 0, 0, 0),
            flight(0, 0, 20, 1, 0, None, -1, 0, 0, 0),
            flight(0, 0, 20, 1, 0, -1, 21, 0, 0, 0),
            flight(0, 0, 15, 1, 0, 1, 0, 0, 0, 0),
            flight(0, 0, 14, 0, 0, 0, 0, 0, 0, 0),
            flight(0, 0, 15, 0, 0, 15, 0, 0, 0, 0),
            flight(0, 0, None, None, 0, None, None, None, None, None),
            flight(1, 0, None, None, 9, None, None, None, None, None),
            flight(0, 1, None, None, 0, None, None, None, None, None),
        ],
    )
    (row,) = inputs.recount(path, "2024-01")
    assert row["rows"] == 10 and row["late_arrivals"] == 5
    assert row["cancelled"] == row["diverted"] == 1
    assert row["ambiguous_outcome"] == 2
    assert row["late_five_zero"] == row["late_five_zero_code_9"] == row["late_code_9"] == 1
    assert row["five_zero_arrival_delay_minutes"] == 18
    assert row["late_missing_any_cause"] == row["late_negative_cause"] == 1
    assert row["late_cause_conserving"] == 1 and row["late_cause_nonconserving"] == 2
    assert row["prorated_CarrierDelay"] == pytest.approx(2 / 3)
    assert row["prorated_WeatherDelay"] == pytest.approx(1 / 3)


@pytest.mark.parametrize("delay", ["NaN", "Inf", "15.5", "bad"])
def test_invalid_minutes_rejected(tmp_path, delay):
    path = archive(tmp_path, [flight(0, 0, delay, 1, 0, 1, 0, 0, 0, 0)])
    with pytest.raises(ValueError, match="Invalid BTS"):
        inputs.recount(path, "2024-01")


def test_out_of_window_month_and_archive_layout(tmp_path):
    path = archive(tmp_path, [flight(0, 0, 15, 1, 0, 1, 0, 0, 0, 0)])
    with pytest.raises(ValueError, match="month"):
        inputs.recount(path, "2024-02")
    with pytest.raises(ValueError, match="Unreviewed"):
        inputs.recount(path, "2027-01")
    with zipfile.ZipFile(path, "a") as z:
        z.writestr("extra.csv", "bad")
    with pytest.raises(ValueError, match="one monthly"):
        inputs.recount(path, "2024-01")


def test_export_requires_matching_keys_and_conclusive_agreement(monkeypatch):
    row = dict(
        month="2024-01",
        carrier="AMERICAN AIRLINES",
        page=3,
        scheduled=100,
        on_time=80,
        cancelled=0,
        diverted=0,
        on_time_pct="80.00",
        cancelled_pct="0.00",
        diverted_pct="0.00",
    )
    for c in inputs.CAUSES:
        row[c] = 4
        row[c + "_pct"] = "4.00"
    group = dict(month="2024-01", carrier="AA", rows=99)
    for groups in ([], [group, group], [dict(group, carrier="WN")]):
        with pytest.raises(ValueError, match="carrier-month"):
            inputs.tables([row], groups)
    operands, checks = inputs.tables([row], [group])
    assert operands[0]["unit_ref"] == "2024-01-american-airlines"
    assert operands[0]["weather_pct"] == "4.00"
    assert [checks[0][p] for p in inputs.verify.POLICIES] == ["SAT"] * 3
    monkeypatch.setattr(inputs.verify, "lean_batch", lambda q: ["UNSAT"] * len(q))
    with pytest.raises(ValueError, match="Unresolved"):
        inputs.tables([row], [group])


def test_existing_destination_rejected_before_source_reads(tmp_path):
    with pytest.raises(ValueError, match="fresh"):
        inputs.export(tmp_path / "missing", tmp_path)
