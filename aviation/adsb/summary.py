"""Build the combined flight and event evidence from the reconstructed legs."""

from .archive import rows
from .reconstruct import distance, traces, utc, write
from .source import events, gate_anchor


def key(r):
    return r["date"], r["flight"]


def summarize(cohort, archives, airports, out):
    allf = sorted(rows(out / "flights.csv"), key=key)
    bts = {(r["FlightDate"], "WN" + r["Flight_Number_Reporting_Airline"]): r for r in cohort}
    if set(bts) != set(map(key, allf)) or len(bts) != len(allf):
        raise ValueError("Flight coverage mismatch")
    alle = rows(out / "events.csv")
    output = []
    unified = []
    for f in allf:
        date, flight = key(f)
        r = bts[key(f)]
        ts = events(r)
        es = [e for e in alle if key(e) == key(f)]
        if len(es) not in [0, 2, 4]:
            raise ValueError("Unpaired events")
        keys = {t.strftime("%m%d") for t in ts}
        a, b = f["first_aircraft"], f["second_aircraft"]
        first = next((e for e in es if e["leg"] == "1" and e["event"] == "landing"), None)
        state = "Missing first track" if not first else "Transition" if first["observed_utc"] else "Gap"
        gs = []
        if first:
            pts = traces(keys, archives)[(first["aircraft"], first["icao"])]
            gs = [
                p[0]
                for p in pts
                if p[3] == "ground"
                and ts[1].timestamp() - 600 <= p[0] <= ts[2].timestamp()
                and distance(p, airports[r["Origin"]]) < 5
            ]
            if state == "Gap" and gs:
                state = "Later ground"
            if state == "Transition" and not gs:
                raise ValueError("No matching ground observation")
        ident = (
            "Both callsigns"
            if len(es) == 4 and all(int(e["callsign_samples"]) for e in es)
            else "Partial track"
            if len(es) == 2
            else "No track"
            if not es
            else "Other callsign"
        )
        for i in [1, 2]:
            for j, kind in enumerate(["takeoff", "landing"]):
                e = next((e for e in es if e["leg"] == str(i) and e["event"] == kind), None)
                anchor = "First gate departure" if gate_anchor(r) and i == 1 and j == 0 else "Wheels"
                unified.append(
                    [date, flight, i, kind, anchor, utc(ts[2 * i - 2 + j].timestamp())]
                    + [
                        e[k] if e else ""
                        for k in [
                            "aircraft",
                            "icao",
                            "airport",
                            "previous_utc",
                            "observed_utc",
                            "bracket_seconds",
                            "airport_km",
                            "callsign_samples",
                            "peak_ft",
                            "max_gap_seconds",
                        ]
                    ]
                )
        swap = "Unknown" if "?" in (a, b) else "Changed" if a != b else "Same"
        output.append(
            [
                date,
                flight,
                f["origin"],
                f["destination"],
                f["delay_minutes"],
                a,
                b,
                swap,
                state,
                utc(min(gs)) if gs else "",
                ident,
                sum(bool(e["observed_utc"]) for e in es),
                first["diff_seconds"] if first else "",
                first["bracket_seconds"] if first else "",
            ]
        )
    write(
        out / "summary",
        "date flight origin destination delay_minutes first_track second_track aircraft_change return_evidence first_ground_utc identity transitions return_offset_seconds return_gap_seconds",
        output,
    )
    write(
        out / "comparison",
        "date flight leg event anchor reference_utc aircraft icao airport previous_utc observed_utc bracket_seconds airport_km callsign_samples peak_ft max_gap_seconds",
        unified,
    )
