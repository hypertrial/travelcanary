import type { Flagged, MonthRow } from "./v2";

export type Filters = {
  q: string;
  rule: string;
  carrier: string;
  month: string;
  origin: string;
  destination: string;
  date: string;
  flight: string;
  verification: string;
  source: string;
};
export function matchesFlight(
  f: Flagged,
  row: MonthRow | undefined,
  filters: Filters,
  sourceAvailability?: string,
) {
  const tokens = filters.q
    .trim()
    .toUpperCase()
    .split(/[\s→/]+/)
    .filter(Boolean);
  const airline = row?.carrier.toUpperCase() ?? "";
  const query = tokens.every((token) => {
    if (/^\d+$/.test(token)) return token === f.flight;
    if (/^[A-Z0-9]{2}\d+$/.test(token)) return token === f.carrier + f.flight;
    return (
      f.date.includes(token) ||
      airline.includes(token) ||
      f.carrier === token ||
      f.origin.includes(token) ||
      f.destination.includes(token) ||
      token === f.origin + "-" + f.destination
    );
  });
  return (
    query &&
    (!filters.rule || f.issues.includes(filters.rule)) &&
    (!filters.carrier ||
      filters.carrier === f.carrier ||
      filters.carrier === row?.carrier) &&
    (!filters.month || f.date.startsWith(filters.month)) &&
    (!filters.origin || f.origin.includes(filters.origin.toUpperCase())) &&
    (!filters.destination ||
      f.destination.includes(filters.destination.toUpperCase())) &&
    (!filters.date || f.date === filters.date) &&
    (!filters.flight || f.flight === filters.flight) &&
    (!filters.verification || row?.flightStatus === filters.verification) &&
    (!filters.source || sourceAvailability === filters.source)
  );
}
export function csvCell(value: unknown) {
  const s = String(value ?? "");
  const safe = /^[=+\-@\t\r]/.test(s) ? "'" + s : s;
  return '"' + safe.replaceAll('"', '""') + '"';
}
export function flightCsv(flights: Flagged[], edition: string) {
  const header = [
    "edition",
    "date",
    "carrier",
    "flight",
    "origin",
    "destination",
    "arrival_delay_minutes",
    "unit",
    "carrier_delay",
    "weather_delay",
    "nas_delay",
    "security_delay",
    "late_aircraft_delay",
    "directive",
    "issues",
    "source_url",
    "source_sha256",
    "csv_row",
    "record_id",
  ];
  return (
    [
      header,
      ...flights.map((f) => [
        edition,
        f.date,
        f.carrier,
        f.flight,
        f.origin,
        f.destination,
        f.arrivalDelay,
        "minutes",
        f.causeMinutes.CarrierDelay,
        f.causeMinutes.WeatherDelay,
        f.causeMinutes.NASDelay,
        f.causeMinutes.SecurityDelay,
        f.causeMinutes.LateAircraftDelay,
        f.date >= "2023-01-01" && f.date < "2027-01-01"
          ? Number(f.date.slice(0, 4)) - 1986
          : "Unavailable",
        f.issues.join("; "),
        f.url,
        f.sha256,
        f.csvRow,
        f.recordId,
      ]),
    ]
      .map((row) => row.map(csvCell).join(","))
      .join("\r\n") + "\r\n"
  );
}

export function resultPage(value: string | null, count: number) {
  const parsed = Number(value);
  return Math.max(
    0,
    Math.min(
      Number.isFinite(parsed) ? Math.floor(parsed) : 0,
      Math.max(0, Math.ceil(count / 10) - 1),
    ),
  );
}
export function flightLink(
  f: Flagged,
  state: URLSearchParams,
  edition: string,
) {
  const params = new URLSearchParams(state);
  params.set("edition", edition);
  params.set("section", "explore");
  params.set("selected", f.recordId);
  return `/flights/${f.date}/${f.carrier}/${f.flight || "unreported"}/${f.recordId}?${params}`;
}
