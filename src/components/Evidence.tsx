"use client";
import { useEffect, useState } from "react";
import type { Flagged, Study } from "@/lib/v2";
import {
  allocation,
  causeKeys,
  causes,
  chronology,
  localTime,
  directive40,
  recordPath,
} from "@/lib/flight";
export function EditionNotice({ mode }: { mode: Study["mode"] }) {
  if (mode === "official") return null;
  return (
    <p className="edition-label" role="status">
      {mode === "demo" ? (
        <>
          <strong>Synthetic Demo</strong> · These examples are invented. They do
          not describe real flights.
        </>
      ) : (
        <>
          <strong>Research Edition</strong> · DOT report figures include
          transcriptions. Original PDF verification is incomplete.
        </>
      )}
    </p>
  );
}
export function CopyLink({ path }: { path: string }) {
  const [status, setStatus] = useState("");
  async function copy() {
    const url = new URL(path, location.origin).href;
    try {
      await navigator.clipboard.writeText(url);
      setStatus("Link copied.");
    } catch {
      setStatus(url);
    }
  }
  return (
    <>
      <button type="button" onClick={copy}>
        Copy Link
      </button>
      {status && (
        <span role="status">
          {status.startsWith("http") ? (
            <input
              aria-label="Permanent Link"
              readOnly
              value={status}
              onFocus={(e) => e.target.select()}
            />
          ) : (
            status
          )}
        </span>
      )}
    </>
  );
}

const issues: Record<string, string> = {
  flight_number_missing:
    "The flight number is blank. Use the row number, route and scheduled departure to identify the record.",
  status_unknown: "Cancellation or diversion status could not be established.",
  arrival_missing: "The arrival delay or classification is missing.",
  arrival_classification:
    "The recorded late flag disagrees with the 15-minute threshold.",
  delay_identity:
    "Departure delay plus the change in elapsed time differs from arrival delay.",
  delay_identity_missing: "The delay calculation lacks one or more inputs.",
  elapsed_identity:
    "Recorded airborne and taxi times do not sum to elapsed time.",
  elapsed_identity_missing:
    "The elapsed-time calculation lacks one or more inputs.",
  air_return_code_9_without_cancellation_or_diversion:
    "The landing count field contains code 9, but neither cancellation nor diversion is marked.",
  cause_minutes_missing:
    "One or more cause values are missing or invalid. The total is unavailable.",
  cause_minutes_zero: "All five delay causes explicitly report zero minutes.",
  cause_minutes_other: "Reported cause minutes do not sum to arrival delay.",
};
let lookup: Promise<Record<string, string | null>> | undefined;
function Timeline({ flight: f }: { flight: Flagged }) {
  const events = chronology(f);
  const [selected, setSelected] = useState(0);
  const [zones, setZones] = useState<Record<string, string | null>>({});
  useEffect(() => {
    let active = true;
    lookup ??= fetch("/api/aviation/v2/zones").then((r) => {
      if (!r.ok) throw Error();
      return r.json();
    });
    lookup
      .then((data) => {
        if (active) setZones(data);
      })
      .catch(() => {
        lookup = undefined;
      });
    return () => {
      active = false;
    };
  }, []);
  const event = events[selected] ?? events[0];
  return (
    <section>
      <h3>Recorded Chronology</h3>
      <p>
        Choose an event to inspect its source field. Each clock shows local
        time. The export may omit calendar days, so earlier clock readings can
        reflect midnight or a time zone change.
      </p>
      <ol className="events">
        {events.map((e, i) => (
          <li key={e.field}>
            <button
              type="button"
              aria-pressed={i === selected}
              onClick={() => setSelected(i)}
            >
              <span>{e.label}</span>
              <strong>{localTime(e.raw)}</strong>
              <span>{e.airport || "Airport unknown"}</span>
            </button>
          </li>
        ))}
      </ol>
      <p className="event-note" aria-live="polite">
        <strong>{event.label}</strong> ·{" "}
        {event.location || event.airport || "Unknown location"} ·{" "}
        {zones[event.airport] || "Time zone unavailable"}
        <br />
        <code>{event.field}</code> = <code>{event.raw || "Not recorded"}</code>{" "}
        ·{" "}
        {event.field === "CRSDepTime"
          ? "Scheduled gate time."
          : event.field === "DepTime"
            ? "Reported gate departure."
            : event.field === "ArrTime"
              ? "Reported gate arrival."
              : event.field.endsWith("WheelsOn")
                ? "Reported touchdown."
                : "Reported takeoff."}{" "}
        {f.url && (
          <a href={f.url}>
            BTS Archive, Row {f.csvRow.toLocaleString("en-US")}
          </a>
        )}
      </p>
      <p className="fine">
        Airport zones use a U.S. and territories subset of{" "}
        <a href="https://github.com/opentraveldata/opentraveldata">
          OpenTravelData
        </a>{" "}
        (
        <a href="https://creativecommons.org/licenses/by/4.0/" rel="license">
          CC BY 4.0
        </a>
        ) via airport-timezone 1.1.1. We omit ambiguous zones. The fields alone
        cannot establish the route flown or the date of an intermediate event.
      </p>
    </section>
  );
}
export function FlightEvidence({
  flight: f,
  edition,
  showDownload = true,
}: {
  flight: Flagged;
  edition: string;
  showDownload?: boolean;
}) {
  const { arrival, assigned, difference } = allocation(f);
  const rows: [string, number | null][] = [
    ["Arrival Delay", arrival],
    ...causeKeys.map((k): [string, number | null] => [
      causes[k],
      f.causeMinutes[k].trim() && Number.isFinite(Number(f.causeMinutes[k]))
        ? Number(f.causeMinutes[k])
        : null,
    ]),
    ["Total Assigned", assigned],
    ["Arithmetic Difference", difference],
  ];
  const max = Math.max(1, ...rows.map(([, n]) => Math.abs(n ?? 0)));
  const fields = {
    FlightDate: f.date,
    Reporting_Airline: f.carrier,
    Flight_Number_Reporting_Airline: f.flight,
    Origin: f.origin,
    Dest: f.destination,
    CRSDepTime: f.scheduledDeparture,
    ArrDelay: f.arrivalDelay,
    DivAirportLandings: f.divAirportLandings,
    ...f.sourceFields,
    ...f.causeMinutes,
  };
  const month = f.date.slice(0, 7);
  return (
    <article className="flight-proof">
      <h2>
        {f.carrier} {f.flight || "Unreported Number"} · {f.origin} →{" "}
        {f.destination} · {f.date}
      </h2>
      <details>
        <summary>Original Flight Fields</summary>
        <dl className="raw-fields">
          {Object.entries(fields).map(([name, value]) => (
            <div key={name}>
              <dt>{name}</dt>
              <dd>{value || "Not recorded"}</dd>
            </div>
          ))}
        </dl>
        <p>
          Earlier editions retain a smaller set of fields and may normalize
          numeric formatting. Check the archived row for the original text.
        </p>
      </details>
      <Timeline flight={f} key={f.recordId} />
      <section>
        <h3>Delay Allocation</h3>
        <dl className="allocation">
          {rows.map(([label, n]) => (
            <div key={label}>
              <dt>{label}</dt>
              <dd>
                <span aria-hidden="true">
                  <i style={{ width: (100 * Math.abs(n ?? 0)) / max + "%" }} />
                </span>
                {n === null ? "Unavailable" : n + " min"}
              </dd>
            </div>
          ))}
        </dl>
        <p>
          {assigned !== null && arrival !== null ? (
            <>
              Arrival delay minus assigned minutes gives {arrival} − {assigned}{" "}
              = <strong>{difference} min</strong>.
            </>
          ) : (
            "Missing or invalid fields prevent a complete comparison."
          )}{" "}
          Cause allocation applies to recorded late arrivals of at least 15
          minutes, excluding cancellations and diversions.
        </p>
      </section>
      <section>
        <h3>Checks and Reporting Conditions</h3>
        <ul>
          {f.issues.map((i) => (
            <li key={i}>{issues[i] ?? i.replaceAll("_", " ")}</li>
          ))}
        </ul>
        {f.divAirportLandings === "9" && (
          <p>
            Under the assumed mapping to field AF, 9 indicates a canceled air
            return. A return followed by continued travel may instead qualify as
            a diversion, for which cause minutes may be exempt. These records
            cannot establish what happened or assign fault.
          </p>
        )}
        {f.date.startsWith("2026-") && (
          <a href={directive40}>BTS Technical Directive No. 40 ↗</a>
        )}
      </section>
      <section>
        <h3>Source and Replay</h3>
        <p>
          CSV row {f.csvRow.toLocaleString("en-US")} including the header ·
          Archive SHA-256 <code>{f.sha256}</code>
        </p>
        <div className="evidence-links">
          {f.url && <a href={f.url}>Download BTS Archive</a>}
          <a href={`/airlines/${f.carrier}/${month}?edition=${edition}`}>
            Airline Month and DOT Report
          </a>
          {showDownload && (
            <a href={recordPath(f, edition)}>Download Flight JSON</a>
          )}
        </div>
        <p>
          Open the JSON to review the fields and arithmetic. After local setup,
          replay the downloaded record offline with{" "}
          <code>bin/travelcanary replay flight-{f.recordId}.json</code>.
        </p>
      </section>
    </article>
  );
}
