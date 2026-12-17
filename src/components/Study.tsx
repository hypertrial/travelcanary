"use client";

import { useEffect, useMemo, useRef, useState } from "react";
import Image from "next/image";
import Link from "next/link";
import type { Study } from "@/lib/v2";
import { EditionNotice } from "@/components/Evidence";

const fmt = new Intl.NumberFormat("en-US");
const cities: Record<string, string> = {
  LAS: "Las Vegas",
  SNA: "Orange County",
};
const carriers: Record<string, string> = { WN: "Southwest Airlines" };
const dateLabel = (date: string) =>
  new Date(`${date}T00:00:00Z`).toLocaleDateString("en-US", {
    month: "long",
    day: "numeric",
    year: "numeric",
    timeZone: "UTC",
  });
const clockLabel = (value: string) =>
  value
    ? `${value.padStart(4, "0").slice(0, 2)}:${value.padStart(4, "0").slice(2)} local`
    : "Not recorded";
export default function StudyView({
  study,
  rowCount,
  flightCount,
}: {
  study: Study;
  rowCount: number;
  flightCount: number;
}) {
  const [explorer, setExplorer] = useState<Study | null>(null);
  const [loadError, setLoadError] = useState(false);
  const [loadingExplorer, setLoadingExplorer] = useState(false);
  const [flightPage, setFlightPage] = useState(0);
  const [rowPage, setRowPage] = useState(0);
  async function loadExplorer() {
    if (explorer || loadingExplorer) return;
    setLoadingExplorer(true);
    setLoadError(false);
    try {
      const response = await fetch(
        `/api/aviation/v2/latest?edition=${study.edition}`,
      );
      if (!response.ok) throw new Error("Publication unavailable");
      const data = (await response.json()) as Study;
      if (data.edition !== study.edition) throw new Error("Wrong edition");
      setExplorer(data);
    } catch {
      setLoadError(true);
    } finally {
      setLoadingExplorer(false);
    }
  }
  const searchInput = useRef<HTMLInputElement>(null);
  const airlineSelect = useRef<HTMLSelectElement>(null);
  const [query, setQuery] = useState("");
  const [carrier, setCarrier] = useState("");
  const [month, setMonth] = useState("");
  const [rule, setRule] = useState("");
  const [reclassified, setReclassified] = useState(0);
  const [flightsOpen, setFlightsOpen] = useState(false);
  const [monthsOpen, setMonthsOpen] = useState(false);
  useEffect(() => {
    const restore = () => {
      const params = new URLSearchParams(window.location.search);
      if (params.has("q") || params.has("rule")) setFlightsOpen(true);
      if (params.has("carrier") || params.has("month")) setMonthsOpen(true);
      setQuery(params.get("q") || "");
      setCarrier(params.get("carrier") || "");
      setMonth(params.get("month") || "");
      setRule(params.get("rule") || "");
      setFlightPage(0);
      setRowPage(0);
    };
    restore();
    window.addEventListener("popstate", restore);
    return () => window.removeEventListener("popstate", restore);
  }, []);
  function updateFilter(key: string, value: string) {
    const params = new URLSearchParams(window.location.search);
    if (value) params.set(key, value);
    else params.delete(key);
    const url = new URL(window.location.href);
    url.search = params.toString();
    url.hash = "explore";
    window.history.replaceState(null, "", url);
  }
  const flights = useMemo(() => {
    if (!explorer) return [];
    const names = new Map(explorer.rows.map((row) => [row.code, row.carrier]));
    const tokens = query
      .trim()
      .toUpperCase()
      .split(/[\s→/]+/);
    return explorer.flights.filter((flight) => {
      if (rule && !flight.issues.includes(rule)) return false;
      const { carrier, flight: number, date, origin, destination } = flight;
      const airline = names.get(carrier)?.toUpperCase() ?? "";
      return tokens.every((token) => {
        if (/^\d+$/.test(token)) return token === number;
        if (/^[A-Z0-9]{2}\d+$/.test(token)) return token === carrier + number;
        if (names.has(token)) return token === carrier;
        return (
          date.includes(token) ||
          airline.includes(token) ||
          origin.includes(token) ||
          destination.includes(token) ||
          token === origin + "-" + destination
        );
      });
    });
  }, [explorer, query, rule]);
  const rows = (explorer?.rows ?? []).filter(
    (row) =>
      (!carrier || row.carrier === carrier) && (!month || row.month === month),
  );
  const feature = study.feature;
  const trendCarrier =
    carrier ||
    explorer?.rows.find((r) => r.code === feature?.flight.carrier)?.carrier;
  const pending = loadError ? (
    <div role="alert">
      Explorer data could not be loaded.{" "}
      <button
        onClick={(event) => {
          event.currentTarget
            .closest("details")
            ?.querySelector("summary")
            ?.focus();
          void loadExplorer();
        }}
      >
        Try Again
      </button>
    </div>
  ) : (
    <p role="status">Loading explorer…</p>
  );
  function changePage(kind: "flights" | "months", page: number) {
    if (kind === "flights") setFlightPage(page);
    else setRowPage(page);
    const result = document.getElementById(kind + "-results");
    result?.focus({ preventScroll: true });
    result?.scrollIntoView({ block: "start" });
  }
  return (
    <main>
      <header className="topbar">
        <Link className="brand" href="/">
          <Image src="/brand/logo-icon.png" width={31} height={31} alt="" />
          <span>
            travelcanary<small className="brand-by">by Hypertrial</small>
          </span>
        </Link>
        <nav aria-label="Main Navigation">
          <a href="#evidence">Evidence</a>
          <a href="#explore">Explore</a>
          <a href="#coverage">Coverage</a>
          <a href="#methodology">Methodology</a>
        </nav>
        <span className="local">Independent Aviation Research</span>
      </header>
      <div className="shell study-v2">
        <EditionNotice mode={study.mode} />
        {feature ? (
          <section className="hero-v2 hero-feature">
            <div className="hero-main">
              <p className="eyebrow">An Investigation Into Airline Data</p>
              <h1>Where Did the Delay Go?</h1>
              <p className="hero-lede">
                One flight arrived late. Its reported delay causes add up to
                zero.
              </p>
              <p className="hero-flight">
                {carriers[feature.flight.carrier] || feature.flight.carrier} ·
                Flight {feature.flight.flight} ·{" "}
                {dateLabel(feature.flight.date)}
              </p>
              <div className="hero-metrics">
                <div>
                  <strong>
                    {feature.flight.arrivalDelay ? (
                      <>
                        {feature.flight.arrivalDelay} <small>min</small>
                      </>
                    ) : (
                      "Unavailable"
                    )}
                  </strong>
                  <span>Recorded Arrival Delay</span>
                </div>
                <div>
                  <strong>
                    {Object.values(feature.flight.causeMinutes).every(
                      (value) => value !== "",
                    )
                      ? Object.values(feature.flight.causeMinutes).reduce(
                          (total, value) => total + Number(value),
                          0,
                        )
                      : "—"}{" "}
                    <small>min</small>
                  </strong>
                  <span>Assigned to Reported Causes</span>
                </div>
              </div>
              <p className="hero-context">
                {study.mode === "demo"
                  ? "In this synthetic example"
                  : "From March through October 2026"}
                , {fmt.format(feature.zero)} of {fmt.format(feature.late)} late
                Southwest arrivals had zero minutes assigned across all five
                reported causes.
              </p>
              <div className="hero-actions">
                <a href="#evidence" className="primary-link">
                  Check the Evidence ↓
                </a>
                <a href="#explore">Explore Flights</a>
                <a
                  href={`/findings/southwest-delay-attribution?edition=${study.edition}`}
                >
                  Read the Finding
                </a>
              </div>
            </div>
            <aside className="route-card" aria-label="Selected source fields">
              <p className="eyebrow">Selected Source Fields</p>
              <div className="route-place">
                <strong>{feature.flight.origin}</strong>
                <span>{cities[feature.flight.origin] || "Origin"}</span>
              </div>
              <div className="route-connector">
                <i />
                <span>
                  Scheduled departure
                  <br />
                  <b>{clockLabel(feature.flight.scheduledDeparture)}</b>
                </span>
              </div>
              {feature.flight.sourceFields.Div1WheelsOn && (
                <div className="route-connector">
                  <i />
                  <span>
                    First diversion landing ·{" "}
                    {feature.flight.sourceFields.Div1Airport ||
                      "airport unavailable"}
                    <br />
                    <b>
                      {clockLabel(feature.flight.sourceFields.Div1WheelsOn)}
                    </b>
                  </span>
                </div>
              )}
              {feature.flight.sourceFields.Div1WheelsOff && (
                <div className="route-connector">
                  <i />
                  <span>
                    First diversion departure
                    <br />
                    <b>
                      {clockLabel(feature.flight.sourceFields.Div1WheelsOff)}
                    </b>
                  </span>
                </div>
              )}
              <div className="route-place">
                <strong>{feature.flight.destination}</strong>
                <span>
                  {cities[feature.flight.destination] || "Destination"}
                </span>
              </div>
              <p>
                Recorded fields, shown in local time. This is not a flight path.
              </p>
            </aside>
          </section>
        ) : (
          <section className="hero-v2">
            <p className="eyebrow">Independent Aviation Research</p>
            <h1>Follow the Evidence.</h1>
            <p className="hero-lede">
              Explore published airline statistics, source coverage and
              verification results.
            </p>
          </section>
        )}
        <section id="evidence" className="v2-section">
          <div className="section-head">
            <div>
              <p className="eyebrow">From Record to Result</p>
              <h2>Check the Evidence</h2>
              <p>Compare the reported fields and follow the source material.</p>
            </div>
          </div>
          {feature && (
            <details className="v2-panel">
              <summary>Inspect the Featured Flight</summary>
              <div className="v2-body">
                <p>
                  {feature.flight.date} · {feature.flight.carrier}{" "}
                  {feature.flight.flight} · {feature.flight.origin} to{" "}
                  {feature.flight.destination}
                </p>
                <p>
                  The record reports an arrival delay of{" "}
                  {feature.flight.arrivalDelay} minutes and the following delay
                  cause minutes.
                </p>
                <dl>
                  {Object.entries(feature.flight.causeMinutes).map(
                    ([name, value]) => (
                      <div key={name}>
                        <dt>{name}</dt>
                        <dd>{value}</dd>
                      </div>
                    ),
                  )}
                </dl>
                <p>
                  Air return code{" "}
                  {feature.flight.divAirportLandings ?? "unavailable"}. These
                  fields require interpretation under the applicable reporting
                  instructions.
                </p>
                {feature.flight.url && (
                  <>
                    <a href={feature.flight.url}>Download BTS Archive</a> ·{" "}
                  </>
                )}
                <a
                  href={`/flights/${feature.flight.date}/${feature.flight.carrier}/${feature.flight.flight}/${feature.flight.recordId}?edition=${study.edition}`}
                >
                  Inspect the Flight Record
                </a>
                <p>
                  <code>SHA-256 {feature.flight.sha256}</code>
                </p>
              </div>
            </details>
          )}
          {feature?.scenario && (
            <details className="v2-panel">
              <summary>Explore Cancellation Sensitivity</summary>
              <div className="v2-body">
                <p>
                  This hypothetical test changes the classification of up to{" "}
                  {feature.scenario.affected} affected flights. The records
                  suggest these flights continued. It does not establish that
                  they were canceled.
                </p>
                <label className="v2-label">
                  Hypothetical Reclassifications{" "}
                  <input
                    type="range"
                    min="0"
                    max={feature.scenario.affected}
                    value={reclassified}
                    onChange={(event) =>
                      setReclassified(Number(event.target.value))
                    }
                  />
                </label>
                <p aria-live="polite">
                  If {reclassified} were counted as cancellations, Southwest
                  would rank{" "}
                  <strong>
                    #
                    {reclassified >= feature.scenario.threshold
                      ? feature.scenario.rivalRank
                      : feature.scenario.rank}
                  </strong>{" "}
                  at{" "}
                  {(
                    ((feature.scenario.cancelled + reclassified) * 100) /
                    feature.scenario.scheduled
                  ).toFixed(6)}
                  %. United would rank{" "}
                  <strong>
                    #
                    {reclassified >= feature.scenario.threshold
                      ? feature.scenario.rank
                      : feature.scenario.rivalRank}
                  </strong>{" "}
                  at{" "}
                  {(
                    (feature.scenario.rivalCancelled * 100) /
                    feature.scenario.rivalScheduled
                  ).toFixed(6)}
                  %. The original June 2026 ranks, recomputed from the recorded
                  cancellation counts, are {feature.scenario.rank} and{" "}
                  {feature.scenario.rivalRank}. At least{" "}
                  {feature.scenario.threshold} reclassifications would change
                  their order. Diversion reclassification leaves cancellation
                  counts unchanged.
                </p>
              </div>
            </details>
          )}
          <details className="v2-panel">
            <summary>How We Check the Numbers</summary>
            <div className="v2-body">
              <p>
                Reported totals are checked with exact arithmetic, Z3 and Lean
                under a stated rounding model. Flight records provide a separate
                comparison when aggregate counts agree. Matching totals alone
                cannot establish that the populations contain the same flights.
                A contradiction is conditional on the model and source
                interpretation.
              </p>
              <a href={`/methodology?edition=${study.edition}`}>
                Read the Methodology
              </a>
            </div>
          </details>
        </section>
        <section id="explore" className="v2-section">
          <div className="section-head">
            <div>
              <p className="eyebrow">The Data Behind the Finding</p>
              <h2>Explore Flights</h2>
              <p>Search flagged records and compare carrier months.</p>
            </div>
          </div>
          <details
            className="v2-panel"
            open={flightsOpen}
            onToggle={(event) => {
              setFlightsOpen(event.currentTarget.open);
              if (event.currentTarget.open) void loadExplorer();
            }}
          >
            <summary>
              Search Flagged Flights{" "}
              <span>{fmt.format(flightCount)} records</span>
            </summary>
            <div className="v2-body">
              {!explorer ? (
                pending
              ) : (
                <>
                  <label className="v2-label">
                    Date, Airline, Flight, or Route
                    <input
                      ref={searchInput}
                      type="search"
                      value={query}
                      onChange={(event) => {
                        setQuery(event.target.value);
                        setFlightPage(0);
                        updateFilter("q", event.target.value);
                      }}
                      placeholder="e.g. WN 247 or LAS"
                    />
                  </label>
                  <label className="v2-label">
                    Rule
                    <select
                      value={rule}
                      onChange={(event) => {
                        setRule(event.target.value);
                        setFlightPage(0);
                        updateFilter("rule", event.target.value);
                      }}
                    >
                      <option value="">All Rules</option>
                      {[
                        ...new Set(
                          (explorer?.flights ?? []).flatMap(
                            (flight) => flight.issues,
                          ),
                        ),
                      ]
                        .sort()
                        .map((issue) => (
                          <option key={issue} value={issue}>
                            {issue.replaceAll("_", " ")}
                          </option>
                        ))}
                    </select>
                  </label>
                  <p
                    className="result-count"
                    id="flights-results"
                    tabIndex={-1}
                    role="status"
                  >
                    {fmt.format(flights.length)} matching records
                  </p>
                  {flights.length === 0 ? (
                    <p>
                      Try another date, flight or route.{" "}
                      <button
                        onClick={() => {
                          searchInput.current?.focus();
                          setQuery("");
                          setRule("");
                          updateFilter("q", "");
                          updateFilter("rule", "");
                        }}
                      >
                        Clear Filters
                      </button>
                    </p>
                  ) : (
                    <div className="table-scroll responsive-table flights-table">
                      <table>
                        <thead>
                          <tr>
                            <th>Date</th>
                            <th>Flight</th>
                            <th>Route</th>
                            <th>Delay</th>
                            <th>Evidence</th>
                          </tr>
                        </thead>
                        <tbody>
                          {flights
                            .slice(flightPage * 50, (flightPage + 1) * 50)
                            .map((flight) => (
                              <tr key={flight.recordId}>
                                <td data-label="Date">{flight.date}</td>
                                <td data-label="Flight">
                                  {flight.carrier}{" "}
                                  {flight.flight || "· Number missing"}
                                </td>
                                <td data-label="Route">
                                  {flight.origin} → {flight.destination}
                                </td>
                                <td data-label="Delay">
                                  {flight.arrivalDelay
                                    ? `${flight.arrivalDelay} min`
                                    : "Unavailable"}
                                </td>
                                <td data-label="Evidence">
                                  <a
                                    href={`/flights/${flight.date}/${flight.carrier}/${flight.flight || "unreported"}/${flight.recordId}?edition=${study.edition}`}
                                  >
                                    View Record
                                  </a>
                                </td>
                              </tr>
                            ))}
                        </tbody>
                      </table>
                    </div>
                  )}
                  {flights.length > 50 && (
                    <p>
                      <button
                        disabled={flightPage === 0}
                        onClick={() => changePage("flights", flightPage - 1)}
                      >
                        Previous
                      </button>{" "}
                      Page {flightPage + 1} of {Math.ceil(flights.length / 50)}{" "}
                      <button
                        disabled={(flightPage + 1) * 50 >= flights.length}
                        onClick={() => changePage("flights", flightPage + 1)}
                      >
                        Next
                      </button>
                    </p>
                  )}
                </>
              )}
            </div>
          </details>
          <details
            className="v2-panel"
            open={monthsOpen}
            onToggle={(event) => {
              setMonthsOpen(event.currentTarget.open);
              if (event.currentTarget.open) void loadExplorer();
            }}
          >
            <summary>
              Compare Airline Months{" "}
              <span>{fmt.format(rowCount)} observations</span>
            </summary>
            <div className="v2-body">
              {!explorer ? (
                pending
              ) : (
                <>
                  <div className="v2-filters">
                    <label className="v2-label">
                      Airline
                      <select
                        ref={airlineSelect}
                        value={carrier}
                        onChange={(event) => {
                          setCarrier(event.target.value);
                          setRowPage(0);
                          updateFilter("carrier", event.target.value);
                        }}
                      >
                        <option value="">All Airlines</option>
                        {[
                          ...new Set(
                            (explorer?.rows ?? []).map((row) => row.carrier),
                          ),
                        ]
                          .sort()
                          .map((name) => (
                            <option key={name}>{name}</option>
                          ))}
                      </select>
                    </label>
                    <label className="v2-label">
                      Month
                      <select
                        value={month}
                        onChange={(event) => {
                          setMonth(event.target.value);
                          setRowPage(0);
                          updateFilter("month", event.target.value);
                        }}
                      >
                        <option value="">All Months</option>
                        {[
                          ...new Set(
                            (explorer?.rows ?? []).map((row) => row.month),
                          ),
                        ]
                          .sort()
                          .reverse()
                          .map((value) => (
                            <option key={value}>{value}</option>
                          ))}
                      </select>
                    </label>
                  </div>
                  {trendCarrier && (
                    <div className="trend">
                      <h3>Monthly Count Gaps · {trendCarrier}</h3>
                      <p>
                        Implied late arrivals minus displayed cause totals.
                        Missing months appear as a dash.
                      </p>
                      <div
                        className="trend-scroll"
                        role="region"
                        tabIndex={0}
                        aria-label="Monthly Count Gaps"
                      >
                        {study.coverage.slice(-36).map((c) => {
                          const item = (explorer?.rows ?? []).find(
                            (r) =>
                              r.month === c.month && r.carrier === trendCarrier,
                          );
                          return (
                            <div
                              className="trend-cell"
                              key={c.month}
                              title={`${c.month}: ${item ? item.gap : "unavailable"}`}
                            >
                              <strong>{item?.gap ?? "—"}</strong>
                              <span>{c.month.slice(2)}</span>
                            </div>
                          );
                        })}
                      </div>
                    </div>
                  )}
                  <p
                    className="result-count"
                    id="months-results"
                    tabIndex={-1}
                    role="status"
                  >
                    {fmt.format(rows.length)} matching airline months
                  </p>
                  {rows.length === 0 ? (
                    <p>
                      No observations for this selection.{" "}
                      <button
                        onClick={() => {
                          airlineSelect.current?.focus();
                          setCarrier("");
                          setMonth("");
                          updateFilter("carrier", "");
                          updateFilter("month", "");
                        }}
                      >
                        Clear Filters
                      </button>
                    </p>
                  ) : (
                    <div className="table-scroll responsive-table months-table">
                      <table>
                        <thead>
                          <tr>
                            <th>Month</th>
                            <th>Airline</th>
                            <th>Scheduled</th>
                            <th>Gap</th>
                            <th>Count Check</th>
                            <th>Evidence</th>
                          </tr>
                        </thead>
                        <tbody>
                          {rows
                            .slice(rowPage * 50, (rowPage + 1) * 50)
                            .map((row) => (
                              <tr key={`${row.month}-${row.carrier}`}>
                                <td data-label="Month">{row.month}</td>
                                <td data-label="Airline">
                                  <a
                                    href={`/airlines/${row.code}/${row.month}?edition=${study.edition}`}
                                  >
                                    {row.carrier}
                                  </a>
                                </td>
                                <td data-label="Scheduled">
                                  {fmt.format(row.scheduled)}
                                </td>
                                <td data-label="Gap">{row.gap}</td>
                                <td data-label="Count Check">
                                  {row.checks.counts}
                                </td>
                                <td data-label="Evidence">
                                  <a href={row.evidence}>Download JSON</a>
                                </td>
                              </tr>
                            ))}
                        </tbody>
                      </table>
                    </div>
                  )}
                  {rows.length > 50 && (
                    <p>
                      <button
                        disabled={rowPage === 0}
                        onClick={() => changePage("months", rowPage - 1)}
                      >
                        Previous
                      </button>{" "}
                      Page {rowPage + 1} of {Math.ceil(rows.length / 50)}{" "}
                      <button
                        disabled={(rowPage + 1) * 50 >= rows.length}
                        onClick={() => changePage("months", rowPage + 1)}
                      >
                        Next
                      </button>
                    </p>
                  )}
                </>
              )}
            </div>
          </details>
        </section>
        <section id="coverage" className="coverage">
          <div>
            <p className="eyebrow">Source Coverage</p>
            <h2>What Is Available</h2>
            <p>
              Source reports and flight archives are tracked separately. Missing
              or invalid inputs remain visible.
            </p>
            <a href={study.kit} className="download">
              Download Replay Kit
            </a>
          </div>
          <div className="coverage-list">
            <div>
              <strong>
                {study.coverage.filter((c) => c.report === "available").length}
              </strong>
              <span>Months With Source Reports</span>
            </div>
            <div>
              <strong>
                {study.coverage.filter((c) => c.flights === "available").length}
              </strong>
              <span>Months With Flight Records</span>
            </div>
            <details>
              <summary>View Month-by-Month Coverage</summary>
              <ul>
                {study.coverage.map((c) => (
                  <li key={c.month}>
                    <b>{c.month}</b>
                    <span>
                      Report{" "}
                      {c.report === "baseline" ? "transcribed" : c.report} ·
                      Flights {c.flights} {c.note}
                    </span>
                  </li>
                ))}
              </ul>
            </details>
          </div>
        </section>
        <section id="methodology" className="methodology">
          <div>
            <p className="eyebrow">Methodology</p>
            <h2>What the Checks Establish</h2>
          </div>
          <div>
            <p>
              Each test states its assumptions and preserves inconclusive
              outcomes. A matching calculation does not authenticate source
              records or establish actual events. A discrepancy does not assign
              responsibility.
            </p>
            <p>
              Generated {study.generatedAt} · Last successful source check{" "}
              {study.lastSuccess || "unavailable"} · Edition{" "}
              {study.edition.slice(0, 12)}
            </p>
            <p>
              {study.revisions.length} recorded source revisions.{" "}
              <a href={`/coverage?edition=${study.edition}`}>
                See Coverage and Revisions
              </a>
            </p>
            <a href={`/?edition=${study.edition}`}>Link to This Edition</a>
          </div>
        </section>
        <footer>
          <span>TravelCanary by Hypertrial</span>
          <p>Independent research into the data behind travel.</p>
          <a href={`/coverage?edition=${study.edition}`}>Coverage</a>
          <a href={`/methodology?edition=${study.edition}`}>Methodology</a>
          <a href={`/about?edition=${study.edition}`}>About</a>
          <a href={`/privacy?edition=${study.edition}`}>Privacy</a>
        </footer>
      </div>
    </main>
  );
}
