"""Small generated data for exercising the actual CSV parser and three model checkers offline."""

import csv
import io
import zipfile

from . import analysis, flights
from .archive import CAUSES, FIELDS, canonical, digest, filehash, now
from .study import TRANSITION


def samples(store, flagged):
    coverage, observations = [], []
    for month in TRANSITION:
        stream = io.StringIO(newline="")
        writer = csv.DictWriter(
            stream,
            fieldnames=sorted(
                flights.REQUIRED
                | {
                    "DivAirportLandings",
                    "Div1Airport",
                    "Div1WheelsOn",
                    "Div1WheelsOff",
                    "ArrTime",
                    "DepTime",
                    "WheelsOff",
                    "CRSArrTime",
                    "OriginCityName",
                    "DestCityName",
                    "WheelsOn",
                }
            ),
        )
        writer.writeheader()
        reports = []
        for code, cancel in [("AA", 0), ("WN", 1), ("UA", 2)]:
            zeros = 4 if code == "WN" else 0
            for i in range(100):
                delay = 45 if i < 10 else 5
                missing = i < zeros
                writer.writerow(
                    dict(
                        FlightDate=month + "-01",
                        Flight_Number_Reporting_Airline=str(247 + i),
                        Origin="LAS",
                        Dest="SNA",
                        CRSDepTime="0700",
                        Reporting_Airline=code,
                        Cancelled=int(i >= 100 - cancel),
                        Diverted=0,
                        ArrDelay=delay,
                        ArrDel15=int(delay >= 15),
                        DepDelay=delay,
                        CRSElapsedTime=60,
                        ActualElapsedTime=60,
                        TaxiIn=5,
                        TaxiOut=5,
                        AirTime=50,
                        CarrierDelay=0 if missing or i >= 10 else delay,
                        WeatherDelay=0,
                        NASDelay=0,
                        SecurityDelay=0,
                        LateAircraftDelay=0,
                        DivAirportLandings=9 if missing else 0,
                        Div1Airport="LAS" if missing else "",
                        Div1WheelsOn="0800" if missing else "",
                        Div1WheelsOff="0815" if missing else "",
                        DepTime="0745" if delay == 45 else "0705",
                        WheelsOff="0750" if delay == 45 else "0710",
                        ArrTime="0845" if delay == 45 else "0805",
                        WheelsOn="0840" if delay == 45 else "0800",
                        CRSArrTime="0800",
                        OriginCityName="Las Vegas, NV",
                        DestCityName="Santa Ana, CA",
                    )
                )
            r = dict(
                month=month,
                carrier=flights.NAMES[code],
                url="",
                page=1,
                scheduled=100,
                on_time=90 - cancel,
                cancelled=cancel,
                diverted=0,
            )
            r.update(dict.fromkeys(CAUSES, 0))
            r[CAUSES[0]] = 10 - zeros
            for k in (*FIELDS[1:], *CAUSES):
                r[k + "_pct"] = f"{r[k]}.00"
            reports.append(r)
        path = store.cache / "sample.zip"
        with zipfile.ZipFile(path, "w") as archive:
            archive.writestr(zipfile.ZipInfo("synthetic.csv"), stream.getvalue())
        details = flights.parse(path, month)
        sha = filehash(path)
        path.unlink()
        coverage.append(
            dict(month=month, report="baseline", flights="missing", note="Synthetic demonstration only")
        )
        for row in reports:
            name = row["carrier"]
            flagged.extend({**f, "url": "", "sha256": sha} for f in details[name]["flagged"])
            observations.append(
                dict(
                    input=row,
                    flightInput={
                        name: {
                            k: v
                            for k, v in details[name].items()
                            if k not in {"airport_allocations", "flagged"}
                        }
                    },
                    source=dict(
                        type="synthetic",
                        origin="generated",
                        sha256=digest(canonical(reports)),
                        retrieved=now(),
                        url="",
                    ),
                    editions=[{"values": row}],
                    flight=analysis.reconcile(row, details),
                    reliability=analysis.reliability(row, reports),
                    peers=[{k: q[k] for k in ("carrier", *FIELDS)} for q in reports],
                )
            )
    return coverage, observations
