"""Negative controls, as bettong.regression.NegativeControl (docs/API.md). Data in controls.json."""

import json
from pathlib import Path

from bettong.regression import NegativeControl
from bettong.solver import Verdict

CONTROLS = [
    NegativeControl(c["name"], c["claim_id"], c["unit_ref"], c["rows"], Verdict[c["expected"]])
    for c in json.loads(Path(__file__).with_name("controls.json").read_text())
]
