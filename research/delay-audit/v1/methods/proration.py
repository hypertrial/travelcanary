"""Reconstruct five cause counts per carrier-month from conserving late records."""
from pathlib import Path
import csv
import io
import sys
from decimal import Decimal as D

base = Path(__file__).resolve().parent / "data"
def read(name):
    with (base / name).open(newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))

dot = {r["unit_ref"]:r for r in read("table7a.csv")}
bts = {(r["month"],r["carrier"]):r for r in read("carrier_month.csv")}
causes = {"carrier_delay":"CarrierDelay", "weather":"WeatherDelay", "nas":"NASDelay",
          "security":"SecurityDelay", "late_aircraft":"LateAircraftDelay"}
result = []
for r in read("comparisons.csv"):
    unit = r["unit"]
    b = bts[unit[:7], r["code"]]
    for name, field in causes.items():
        value = D(b["prorated_" + field])
        count = int(dot[unit][name])
        gap = count - value
        result.append(dict(unit=unit, code=r["code"], cause=name, printed=count,
                           reconstructed=str(value), printed_minus_reconstructed=str(gap),
                           outside_half=int(abs(gap) > D("0.5"))))
if len(result) != 2515 or len({(r["unit"], r["cause"]) for r in result}) != 2515:
    raise ValueError("Unexpected cell universe")
data = io.StringIO(newline="")
writer = csv.DictWriter(data, fieldnames=result[0])
writer.writeheader()
writer.writerows(result)
if len(sys.argv)==2:
    with open(sys.argv[1],"xb") as f:
        f.write(data.getvalue().encode())
elif (base / "proration.csv").read_bytes() != data.getvalue().encode():
    raise ValueError("Proration output differs")
out = [r for r in result if r["outside_half"]]
print(len(out), "of", len(result), "cells outside the half-flight interval")
for r in out:
    print(r["unit"], r["cause"], r["printed"], r["reconstructed"])
print("Nearest absolute distance to a threshold:",
      min(abs(abs(D(r["printed_minus_reconstructed"])) - D("0.5")) for r in result))
