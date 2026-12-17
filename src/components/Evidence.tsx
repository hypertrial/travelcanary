import type { Flagged, Study } from "@/lib/v2";

export function EditionNotice({ mode }: { mode: Study["mode"] }) {
  if (mode === "official") return null;
  return (
    <p className="mode-banner" role="status">
      {mode === "demo"
        ? "Synthetic demonstration data. These records do not describe real flights."
        : "Research edition. Monthly report figures were transcribed from DOT Table 7A. The report PDFs have not all been independently ingested and verified."}{" "}
      Check source coverage before interpreting results.
    </p>
  );
}
const fieldNames: Record<string, string> = {
  CarrierDelay: "Air Carrier",
  WeatherDelay: "Weather",
  NASDelay: "National Aviation System",
  SecurityDelay: "Security",
  LateAircraftDelay: "Late Aircraft",
};
const issueNames: Record<string, string> = {
  flight_number_missing:
    "The source leaves the flight number blank. The archive row, date, route and scheduled departure identify this record.",
  arrival_classification:
    "Arrival-delay classification does not agree with the recorded threshold.",
  delay_identity:
    "The recorded departure delay and elapsed times do not reconcile with arrival delay.",
  elapsed_identity:
    "The recorded air and taxi times do not reconcile with elapsed time.",
  air_return_code_9_without_cancellation_or_diversion:
    "The record has air-return code 9 while neither cancellation nor diversion is marked.",
  cause_minutes_missing: "At least one cause-minute field is missing.",
  cause_minutes_zero: "All recorded delay-cause fields are zero.",
  cause_minutes_other:
    "The delay-cause minutes do not add to the recorded arrival delay.",
};
function time(value: string) {
  if (!value) return "Not recorded";
  const v = value.padStart(4, "0");
  return /^\d{4}$/.test(v) ? `${v.slice(0, 2)}:${v.slice(2)} local` : value;
}
export function FlightEvidence({ flight }: { flight: Flagged }) {
  const fields = flight.sourceFields;
  const steps = [
    ["Scheduled departure", flight.origin, flight.scheduledDeparture],
    ...(fields.Div1WheelsOn
      ? [
          [
            "First diversion landing",
            fields.Div1Airport || "Airport not recorded",
            fields.Div1WheelsOn,
          ],
        ]
      : []),
    ...(fields.Div1WheelsOff
      ? [
          [
            "First diversion departure",
            fields.Div1Airport || "Airport not recorded",
            fields.Div1WheelsOff,
          ],
        ]
      : []),
    ...(fields.WheelsOn
      ? [["Wheels on", flight.destination, fields.WheelsOn]]
      : []),
    ...(fields.ArrTime
      ? [["Arrival at gate", flight.destination, fields.ArrTime]]
      : []),
  ];
  const codeNine = flight.divAirportLandings === "9";
  const directiveApplies =
    flight.date >= "2026-01-01" && flight.date < "2027-01-01";
  return (
    <>
      <div className="evidence-timeline">
        <h2>What the Record Says</h2>
        <p>
          The source fields below describe a sequence of reported events. Times
          are local as recorded. They do not independently establish the
          aircraft’s path or what happened.
        </p>
        <ol>
          {steps.map(([label, place, value]) => (
            <li key={label}>
              <span className="timeline-dot" />
              <div>
                <strong>{label}</strong>
                <small>{place}</small>
              </div>
              <b>{time(value)}</b>
            </li>
          ))}
        </ol>
      </div>
      <div className="evidence-grid">
        <div className="evidence-card">
          <p className="eyebrow">Recorded Arrival Delay</p>
          <strong className="evidence-number">
            {flight.arrivalDelay ? (
              <>
                {flight.arrivalDelay} <small>min</small>
              </>
            ) : (
              "Not recorded"
            )}
          </strong>
          <p>
            {flight.arrivalDelay.startsWith("-")
              ? "Negative minutes indicate an early arrival."
              : "Minutes after scheduled arrival, as reported in the flight record."}
          </p>
        </div>
        <div className="evidence-card">
          <p className="eyebrow">Reported Cause Minutes</p>
          <dl>
            {Object.entries(flight.causeMinutes).map(([name, value]) => (
              <div key={name}>
                <dt>{fieldNames[name] || name}</dt>
                <dd>{value || "Not recorded"}</dd>
              </div>
            ))}
          </dl>
        </div>
      </div>
      <div className="evidence-card">
        <h2>Fields That Need Attention</h2>
        <ul>
          {flight.issues.map((issue) => (
            <li key={issue}>
              {issueNames[issue] || issue.replaceAll("_", " ")}
            </li>
          ))}
        </ul>
        <p>
          DivAirportLandings is recorded as{" "}
          <strong>{flight.divAirportLandings || "unavailable"}</strong>.
          {codeNine &&
            directiveApplies &&
            " BTS Technical Directive No. 40 describes code 9 as an air return that is ultimately canceled. The source fields and applicable definitions should be interpreted together."}
        </p>
        {codeNine && directiveApplies && (
          <a href="https://www.bts.gov/explore-topics-and-geography/modes/aviation/number-40-technical-directive-reporting-time">
            Read BTS Technical Directive No. 40 ↗
          </a>
        )}
      </div>
      <div className="source-box">
        <span>Source archive SHA-256</span>
        <code>{flight.sha256}</code>
        <span>
          CSV row {flight.csvRow.toLocaleString("en-US")} including the header
        </span>
        {flight.url && (
          <a href={flight.url}>Download Official Flight Archive ↗</a>
        )}
      </div>
    </>
  );
}
