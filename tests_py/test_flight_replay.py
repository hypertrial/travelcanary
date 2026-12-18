import pytest

from aviation.archive import canonical, digest
from aviation.flights import CAUSES
from aviation.record import replay_flight


def test_replay_uses_exact_flight_arithmetic_and_checks_seal(tmp_path):
    identity = ["2026-06-01", "WN", "247", "LAS", "SNA", "0700"]
    f = dict(
        zip(
            ("date", "carrier", "flight", "origin", "destination", "scheduledDeparture"),
            identity,
            strict=True,
        )
    )
    f.update(
        recordId=digest("\0".join(identity).encode()),
        sha256="a" * 64,
        arrivalDelay="45",
        causeMinutes=dict.fromkeys(CAUSES, "0"),
    )
    data = dict(
        version="aviation/flight-v1",
        mode="demo",
        flight=f,
        unit="minutes",
        directive=40,
        edition="c" * 64,
        monthlyEvidence="/api/aviation/v2/assets/" + "b" * 64 + ".json",
        arithmetic=dict(arrival=45, assigned=0, difference=45),
    )
    path = tmp_path / "flight.json"

    def save():
        path.write_bytes(canonical({**data, "digest": digest(canonical(data))}))

    save()
    assert replay_flight(path)
    path.write_bytes(path.read_bytes().replace(b'"assigned":0', b'"assigned":5'))
    with pytest.raises(ValueError, match="seal"):
        replay_flight(path)
    f["causeMinutes"][CAUSES[0]] = ""
    save()
    with pytest.raises(ValueError, match="arithmetic"):
        replay_flight(path)
    data["arithmetic"].update(assigned=None, difference=None)
    save()
    assert replay_flight(path)
