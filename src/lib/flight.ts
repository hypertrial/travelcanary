import type { Flagged } from "./v2";

export const causes = {
  CarrierDelay: "Air Carrier",
  WeatherDelay: "Weather",
  NASDelay: "National Aviation System",
  SecurityDelay: "Security",
  LateAircraftDelay: "Late Aircraft",
} as const;
export const causeKeys = Object.keys(causes) as (keyof typeof causes)[];
export const directive40 =
  "https://www.bts.gov/explore-topics-and-geography/modes/aviation/number-40-technical-directive-reporting-time";
export const flightPath = (f: Flagged, edition: string) =>
  `/flights/${f.date}/${f.carrier}/${f.flight || "unreported"}/${f.recordId}?edition=${edition}`;
export const recordPath = (f: Flagged, edition: string) =>
  `/api/aviation/v2/records/${f.recordId}?edition=${edition}`;

// The worker accepts decimal fields with at most three places. Use integer
// thousandths, including for historical normalized Fraction strings.
function scaled(value: string): number | null {
  const m = /^([+-]?\d+)(?:\.(\d{1,3})|\/(\d+))?$/.exec(value.trim());
  if (!m) return null;
  const n = m[3]
    ? (Number(m[1]) * 1000) / Number(m[3])
    : Number(m[1] + (m[2] || "").padEnd(3, "0"));
  return Number.isSafeInteger(n) && Math.abs(n) <= 1_000_000_000 ? n : null;
}
export function allocation(f: Flagged) {
  const delay = scaled(f.arrivalDelay);
  const parts = causeKeys.map((key) => scaled(f.causeMinutes[key]));
  const sum = parts.every((v) => v !== null && v >= 0)
    ? parts.reduce<number>((a, b) => a + (b ?? 0), 0)
    : null;
  return {
    arrival: delay === null ? null : delay / 1000,
    assigned: sum === null ? null : sum / 1000,
    difference: delay === null || sum === null ? null : (delay - sum) / 1000,
  };
}

export function localTime(value?: string) {
  if (!value?.trim()) return "Not recorded";
  const clock = value.padStart(4, "0");
  if (clock === "2400") return "24:00 (midnight)";
  return /^(?:[01]\d|2[0-3])[0-5]\d$/.test(clock)
    ? clock.slice(0, 2) + ":" + clock.slice(2)
    : "Unrecognized time";
}

export function chronology(f: Flagged) {
  const fields: Record<string, string | undefined> = f.sourceFields;
  const events: {
    field: string;
    label: string;
    airport: string;
    raw: string;
    location: string;
  }[] = [];
  function event(
    field: string,
    label: string,
    airport: string,
    raw = fields[field],
  ) {
    const location =
      airport === f.origin
        ? fields.OriginCityName
        : airport === f.destination
          ? fields.DestCityName
          : undefined;
    events.push({
      field,
      label,
      airport,
      raw: raw ?? "",
      location: location || "",
    });
  }
  event("CRSDepTime", "Scheduled Departure", f.origin, f.scheduledDeparture);
  event("DepTime", "Recorded Departure", f.origin);
  if (fields.WheelsOff) event("WheelsOff", "Wheels Off", f.origin);
  for (let i = 1; i <= 5; i++) {
    const prefix = "Div" + i;
    const airport = fields[prefix + "Airport"] || "";
    if (fields[prefix + "WheelsOn"])
      event(prefix + "WheelsOn", "Intermediate Landing", airport);
    if (fields[prefix + "WheelsOff"])
      event(prefix + "WheelsOff", "Intermediate Takeoff", airport);
  }
  event("WheelsOn", "Recorded Landing", f.destination);
  event("ArrTime", "Recorded Arrival", f.destination);
  return events;
}
