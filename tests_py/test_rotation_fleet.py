import io
import zipfile

import pytest

from scripts.rotation_expansion import extract
from scripts.rotation_fetch import choose
from scripts.rotation_fleet import records
from scripts.rotation_fleet_proof import parse, reconcile

URL = "https://registry.faa.gov/aircraftinquiry/Search/NNumberResult?NNumberTxt=123AS"
TEXT = f"""Aircraft Inquiry ({URL})
N-Number Entered: 123AS
Manufacturer Name | Boeing
Serial Number | 43210
Model | 737-900ER | Expiration Date | 01/31/2028
Certificate Issue Date | 01/01/2022
Mode S Code (Base 16 / Hex) | ABCDEF
Registered Owner
Expiration Date | 01/01/2019
"""


def test_inquiry_and_annual_inventory():
    r = parse(TEXT, "N123AS", URL)
    assert r["expiry"] == "2028-01-31"
    assert r["icao"] == "abcdef"
    row = dict(
        TAIL_NUMBER="N123AS", MANUFACTURER="TheBoeingCompany", MODEL="B737-990ERALLPAX", SERIAL_NUMBER="43210"
    )
    assert reconcile([row], "N123AS", r) == "43210"
    assert reconcile([], "N123AS", r) is None
    with pytest.raises(ValueError, match="duplicate"):
        reconcile([row, row], "N123AS", r)
    for k, v in [("MODEL", "717-200"), ("SERIAL_NUMBER", "43211"), ("MANUFACTURER", "other")]:
        with pytest.raises(ValueError, match="disagreement"):
            reconcile([{**row, k: v}], "N123AS", r)


def test_wrong_aircraft_or_ambiguous_inquiry():
    with pytest.raises(ValueError, match="URL"):
        parse(TEXT, "N123AS", URL.replace("faa.gov", "example.org"))
    with pytest.raises(ValueError, match="registration"):
        parse(TEXT.replace("Entered: 123AS", "Entered: 123HA"), "N123AS", URL)
    with pytest.raises(ValueError, match="Serial Number"):
        parse(TEXT.replace("Serial Number", "Serial Number | 9999\nSerial Number"), "N123AS", URL)


def test_inventory_edition_and_archive():
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as archive:
        archive.writestr("T_F41SCHEDULE_B43.csv", "YEAR,MODEL\n2024,737\n")
    assert records(buf.getvalue(), 2024)[0]["MODEL"] == "737"
    with pytest.raises(ValueError, match="year"):
        records(buf.getvalue(), 2023)


def test_supplement_selection(tmp_path):
    a = dict(tag_name="v2026.01.05-planes-readsb-prod-0", assets=[dict(size=10)])
    b = dict(tag_name="v2026.01.05-planes-readsb-staging-0", assets=[dict(size=1)])
    assert choose([a, b], "0105") == a
    with pytest.raises(ValueError, match="missing"):
        choose([a, b], "0106")
    with pytest.raises(ValueError, match="designated"):
        extract(tmp_path, tmp_path / "out", ["../"])


def test_supplement_checks_counts_and_replay():
    from collections import Counter

    from scripts.rotation_supplement import reconcile

    replay = dict(status="passed", pairs=1)
    args = [
        dict(pairs=3, certified=1, counts=dict(suffix_pair=2)),
        {"m": Counter(cases=3, suffix=2, certified=1)},
        dict(cases=2, registrations=2, position_witnesses=1),
        dict(cases=2, records=2),
        replay,
        dict(z3="unsat", pairs=1),
    ]
    assert reconcile(*args) == (3, 2, 1)
    replay["status"] = "inconclusive"
    with pytest.raises(ValueError, match="unreconciled"):
        reconcile(*args)


def test_replay_outputs_are_immutable(tmp_path):
    from scripts import rotation_cutover, rotation_replay

    with pytest.raises(FileExistsError):
        rotation_cutover.run(tmp_path, tmp_path, tmp_path)
    with pytest.raises(ValueError, match="private output"):
        rotation_replay.run(*[tmp_path] * 6)
