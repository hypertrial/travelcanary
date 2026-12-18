"""Replay arithmetic from one public flight record without reading private data."""

import json
import re
from fractions import Fraction

from .archive import canonical, digest
from .flights import CAUSES, number
from .policy import accepted


def replay_flight(path):
    if path.is_symlink() or not path.is_file() or path.stat().st_size > 65536:
        return False
    data = json.loads(path.read_bytes())
    if not isinstance(data, dict) or data.get("version") != "aviation/flight-v1":
        return False
    try:
        seal = data.pop("digest")
        if digest(canonical(data)) != seal:
            raise ValueError("Flight seal mismatch")
        f = data["flight"]
        identity = [
            f[key] for key in ("date", "carrier", "flight", "origin", "destination", "scheduledDeparture")
        ]
        if (
            data["unit"] != "minutes"
            or data["mode"] not in ("demo", "official", "research")
            or data["directive"] != accepted(f["date"][:7]).directive
            or any(not re.fullmatch("[0-9a-f]{64}", key) for key in (data["edition"], f["sha256"]))
            or not re.fullmatch("/api/aviation/v2/assets/[0-9a-f]{64}[.]json", data["monthlyEvidence"])
            or f["recordId"] != digest("\0".join(identity).encode())
        ):
            raise ValueError("Flight identity or policy mismatch")
        raw = f["arrivalDelay"]
        if raw and not re.fullmatch(r"-?\d{1,10}(?:/\d{1,4}|\.\d{1,3})?", raw):
            raise ValueError("Invalid arrival delay")
        arrival = Fraction(raw) if raw else None
        values = [number(f["causeMinutes"][key]) for key in CAUSES]
        assigned = sum(values) if all(v is not None and v >= 0 for v in values) else None
        difference = arrival - assigned if arrival is not None and assigned is not None else None
        for key, expected in (("arrival", arrival), ("assigned", assigned), ("difference", difference)):
            reported = data["arithmetic"][key]
            if (None if reported is None else number(str(reported))) != expected:
                raise ValueError("Flight arithmetic differs")
        print(
            f"Replayed {data['mode']} record {f['recordId']}. Arrival {arrival}, assigned {assigned}, difference {difference} minutes. Original source not reacquired."
        )
        return True
    except (AttributeError, KeyError, TypeError, ZeroDivisionError) as exc:
        raise ValueError("Invalid flight evidence") from exc
