"use client";
import {
  useEffect,
  useMemo,
  useRef,
  useState,
  useSyncExternalStore,
} from "react";
import type { Study, MonthRow } from "@/lib/v2";
import { FlightEvidence } from "@/components/Evidence";
import {
  flightCsv,
  matchesFlight,
  resultPage,
  flightLink,
  type Filters,
} from "@/lib/explore";
import styles from "./Explorer.module.css";

const keys = [
  "q",
  "rule",
  "carrier",
  "month",
  "origin",
  "destination",
  "date",
  "flight",
  "verification",
  "source",
] as const;
const labels = [
  "Date, Airline, Flight, or Route",
  "Rule",
  "Airline",
  "Month",
  "Departure Airport",
  "Arrival Airport",
  "Date",
  "Flight Number",
  "Verification Outcome",
  "Source Availability",
];
const blank = Object.fromEntries(keys.map((k) => [k, ""])) as Filters;
const compactChart = () => window.matchMedia("(max-width: 680px)").matches;
function onResize(notify: () => void) {
  const media = window.matchMedia("(max-width: 680px)");
  media.addEventListener("change", notify);
  return () => media.removeEventListener("change", notify);
}
type TrendRow = MonthRow & {
  eligibleLate?: number | null;
  possibleReturns?: number | null;
  missingCauses?: number | null;
  directive?: number;
};
export default function Explorer({ study }: { study: Study }) {
  const search = useRef<HTMLInputElement>(null);
  const [copied, setCopied] = useState(false);
  const [data, setData] = useState<Study | null>(null);
  const [error, setError] = useState(false);
  const [attempt, setAttempt] = useState(0);
  const [params, setParams] = useState(new URLSearchParams());
  useEffect(() => {
    const restore = () =>
      setParams(new URLSearchParams(window.location.search));
    restore();
    window.addEventListener("popstate", restore);
    return () => window.removeEventListener("popstate", restore);
  }, []);
  useEffect(() => {
    const controller = new AbortController();
    fetch("/api/aviation/v2/latest?edition=" + study.edition, {
      signal: controller.signal,
    })
      .then((r) => {
        if (!r.ok) throw Error("Unavailable");
        return r.json() as Promise<Study>;
      })
      .then((d) => {
        if (d.edition !== study.edition) throw Error("Wrong edition");
        setData(d);
      })
      .catch(() => {
        if (!controller.signal.aborted) setError(true);
      });
    return () => controller.abort();
  }, [study.edition, attempt]);
  function update(changes: Record<string, string>) {
    setCopied(false);
    const next = new URLSearchParams(window.location.search);
    next.set("edition", study.edition);
    next.set("section", "explore");
    for (const [key, value] of Object.entries(changes)) {
      if (value) next.set(key, value);
      else next.delete(key);
    }
    window.history.replaceState(null, "", "?" + next.toString() + "#explore");
    setParams(next);
  }
  const filters = useMemo(
    () =>
      Object.fromEntries(keys.map((k) => [k, params.get(k) || ""])) as Filters,
    [params],
  );
  const rows = useMemo(() => data?.rows ?? [], [data]);
  const lookup = useMemo(
    () => new Map(rows.map((r) => [r.month + r.code, r])),
    [rows],
  );
  const flights = useMemo(
    () =>
      (data?.flights ?? []).filter((f) =>
        matchesFlight(
          f,
          lookup.get(f.date.slice(0, 7) + f.carrier),
          filters,
          study.coverage.find((c) => c.month === f.date.slice(0, 7))?.flights,
        ),
      ),
    [data, lookup, filters, study.coverage],
  );
  const page = resultPage(params.get("page"), flights.length);
  const selected = flights.find((f) => f.recordId === params.get("selected"));
  const index = selected ? flights.indexOf(selected) : -1;
  const carrier =
    filters.carrier || data?.feature?.flight.carrier || rows[0]?.code;
  const trend = study.coverage.map((c) => ({
    coverage: c,
    row: rows.find(
      (r) =>
        r.month === c.month && (r.code === carrier || r.carrier === carrier),
    ) as TrendRow | undefined,
  }));
  const compact = useSyncExternalStore(onResize, compactChart, () => false);
  const width = compact ? 342 : 880;
  const span = width - 66;
  const count = compact ? 10 : 36;
  const endIndex = trend.findIndex(
    (x) => x.coverage.month === params.get("through"),
  );
  const selectedMonth = trend.findIndex(
    (x) => x.coverage.month === filters.month,
  );
  const restoreWindow =
    endIndex >= 0 &&
    (selectedMonth < 0 ||
      (selectedMonth <= endIndex && selectedMonth > endIndex - count));
  const right = restoreWindow
    ? endIndex + 1
    : selectedMonth >= 0 && selectedMonth < trend.length - count
      ? Math.min(trend.length, selectedMonth + count)
      : trend.length;
  const start = Math.max(0, right - count);
  const chart = trend.slice(start, right);
  const maximum =
    Math.max(
      0.01,
      ...trend.map(({ row }) => {
        const n = row?.eligibleLate ?? (row?.matched ? row.impliedLate : null);
        return row?.matched && row.zero !== null && n
          ? (100 * row.zero) / n
          : 0;
      }),
    ) * 1.1;
  const currentCarrier = rows.find(
    (r) => r.code === carrier || r.carrier === carrier,
  );
  function selectMonth(month: string) {
    update({
      month,
      through: chart.some((x) => x.coverage.month === month)
        ? (chart.at(-1)?.coverage.month ?? "")
        : "",
      selected: "",
      page: "",
      carrier: currentCarrier?.carrier ?? carrier ?? "",
    });
  }
  function selectFlight(id: string) {
    update({
      selected: id,
      page: String(
        Math.floor(flights.findIndex((f) => f.recordId === id) / 10),
      ),
    });
    requestAnimationFrame(() =>
      document.getElementById("selected-flight")?.focus(),
    );
  }
  function changePage(next: number) {
    update({ page: String(next) });
    requestAnimationFrame(() =>
      document.getElementById("flight-results")?.focus(),
    );
  }
  function download() {
    const url = URL.createObjectURL(
      new Blob([flightCsv(flights, study.edition)], {
        type: "text/csv;charset=utf-8",
      }),
    );
    const a = document.createElement("a");
    a.href = url;
    a.download = "travelcanary-filtered-flights.csv";
    a.click();
    URL.revokeObjectURL(url);
  }
  if (error)
    return (
      <div role="alert">
        Explorer data could not be loaded.{" "}
        <button
          onClick={() => {
            document.getElementById("explore")?.focus();
            setError(false);
            setAttempt((x) => x + 1);
          }}
        >
          Try Again
        </button>
      </div>
    );
  if (!data) return <p role="status">Loading explorer…</p>;
  const monthlyParams = new URLSearchParams(params);
  monthlyParams.set("edition", study.edition);
  monthlyParams.set("section", "explore");
  return (
    <div className={styles.explorer}>
      <section>
        <h2>Monthly Zero-Cause Rate</h2>
        <p className={styles.airline}>
          {currentCarrier?.carrier ?? carrier} · {chart[0]?.coverage.month} –{" "}
          {chart.at(-1)?.coverage.month}
        </p>
        <p>
          Recorded late arrivals with five explicit zeros. Possible reporting
          exemptions remain included and are shown separately. Missing periods
          are unavailable. Choose a month to see its counts and filter the
          flights below.
        </p>
        <div className={styles.chartScroll}>
          <svg
            viewBox={`0 0 ${width} 202`}
            role="group"
            aria-label="Monthly zero-cause rate chart"
            className={styles.chart}
          >
            {[0, 25, 50, 75, 100].map((y) => (
              <g key={y}>
                <line
                  x1="52"
                  x2={width - 14}
                  y1={170 - y * 1.4}
                  y2={170 - y * 1.4}
                />
                <text x="3" y={174 - y * 1.4}>
                  {((y / 100) * maximum).toFixed(2)}%
                </text>
              </g>
            ))}
            {chart.map(({ coverage, row }, i) => {
              const n =
                row?.eligibleLate ?? (row?.matched ? row.impliedLate : null);
              const rate =
                row?.matched && row.zero !== null && n
                  ? (100 * row.zero) / n
                  : null;
              const x = 52 + (i * span) / Math.max(1, chart.length - 1);
              const previous = chart[i - 1]?.row;
              const pn =
                previous?.eligibleLate ??
                (previous?.matched ? previous.impliedLate : null);
              const pr =
                previous?.matched && previous.zero !== null && pn
                  ? (100 * previous.zero) / pn
                  : null;
              return (
                <g key={coverage.month}>
                  {rate !== null && pr !== null && (
                    <line
                      className={styles.series}
                      x1={52 + ((i - 1) * span) / Math.max(1, chart.length - 1)}
                      y1={170 - Math.min((pr / maximum) * 100, 100) * 1.4}
                      x2={x}
                      y2={170 - Math.min((rate / maximum) * 100, 100) * 1.4}
                    />
                  )}
                  <g
                    role="button"
                    tabIndex={0}
                    aria-label={
                      coverage.month +
                      " " +
                      (rate === null
                        ? "unavailable"
                        : rate.toFixed(3) + " percent")
                    }
                    aria-pressed={filters.month === coverage.month}
                    onClick={() => selectMonth(coverage.month)}
                    onKeyDown={(e) => {
                      if (e.key === "Enter" || e.key === " ") {
                        e.preventDefault();
                        selectMonth(coverage.month);
                      }
                      if (e.key === "ArrowRight" || e.key === "ArrowLeft") {
                        e.preventDefault();
                        const next = Math.max(
                          0,
                          Math.min(
                            chart.length - 1,
                            i + (e.key === "ArrowRight" ? 1 : -1),
                          ),
                        );
                        selectMonth(chart[next].coverage.month);
                        e.currentTarget.parentElement?.parentElement
                          ?.querySelectorAll<SVGGElement>("[role=button]")
                          [next]?.focus();
                      }
                    }}
                  >
                    <title>
                      {coverage.month +
                        " · " +
                        (rate === null
                          ? "Unavailable"
                          : rate.toFixed(3) +
                            "% · " +
                            row?.zero +
                            " of " +
                            n +
                            " recorded late arrivals")}
                    </title>
                    <line
                      className={styles.target}
                      x1={x}
                      x2={x}
                      y1="20"
                      y2="170"
                    />
                    {rate !== null && (
                      <circle
                        cx={x}
                        cy={170 - Math.min((rate / maximum) * 100, 100) * 1.4}
                        r={filters.month === coverage.month ? 5 : 3}
                      />
                    )}
                  </g>
                  {(i === 0 ||
                    i === chart.length - 1 ||
                    (i % (compact ? 4 : 6) === 0 &&
                      i < chart.length - (compact ? 3 : 4))) && (
                    <text
                      x={x}
                      y="192"
                      textAnchor={i === chart.length - 1 ? "end" : "middle"}
                    >
                      {coverage.month}
                    </text>
                  )}
                </g>
              );
            })}
          </svg>
        </div>
        {trend.length > count && (
          <div className={styles.steps}>
            <button
              disabled={start === 0}
              onClick={() =>
                update({
                  through: trend[Math.max(count, start) - 1].coverage.month,
                  month: "",
                  page: "",
                  selected: "",
                })
              }
            >
              ← Earlier Months
            </button>
            <button
              disabled={right >= trend.length}
              onClick={() =>
                update({
                  through:
                    trend[Math.min(trend.length, right + count) - 1].coverage
                      .month,
                  month: "",
                  page: "",
                  selected: "",
                })
              }
            >
              Later Months →
            </button>
          </div>
        )}
        <p role="status">
          {filters.month
            ? (() => {
                const item = trend.find(
                  (x) => x.coverage.month === filters.month,
                );
                const r = item?.row;
                const n =
                  r?.eligibleLate ?? (r?.matched ? r.impliedLate : null);
                return (
                  filters.month +
                  " · " +
                  (r?.matched && n && r.zero !== null
                    ? ((100 * r.zero) / n).toFixed(3) +
                      "% · " +
                      r.zero +
                      " of " +
                      n.toLocaleString("en-US") +
                      " recorded late arrivals"
                    : "Unavailable")
                );
              })()
            : "Select a month to inspect its evidence."}
        </p>
        <div role="region" aria-label="Monthly Count Gaps" tabIndex={0}>
          <details>
            <summary>Monthly Rates and Coverage Table</summary>
            <div className={styles.scroll}>
              <table
                className={styles.monthly}
                aria-label="Monthly Rates and Coverage"
              >
                <thead>
                  <tr>
                    <th>Month</th>
                    <th>Zeros</th>
                    <th>Recorded Late Arrivals</th>
                    <th>Rate</th>
                    <th>Excluded from Late Arrivals</th>
                    <th>Possible Returns</th>
                    <th>Missing Causes</th>
                    <th>Rules</th>
                    <th>Coverage</th>
                    <th>Monthly Count Gap</th>
                  </tr>
                </thead>
                <tbody>
                  {trend.map(({ coverage, row }) => {
                    const n =
                      row?.eligibleLate ??
                      (row?.matched ? row.impliedLate : null);
                    return (
                      <tr key={coverage.month}>
                        <td data-label="Month">
                          <button
                            aria-pressed={filters.month === coverage.month}
                            onClick={() => selectMonth(coverage.month)}
                          >
                            {coverage.month}
                          </button>
                          {filters.month === coverage.month && (
                            <button
                              className={styles.jump}
                              onClick={() => {
                                const results =
                                  document.getElementById("flight-results");
                                const panel = results?.closest("details");
                                if (panel) panel.open = true;
                                results?.focus();
                              }}
                            >
                              View results
                            </button>
                          )}
                        </td>
                        <td data-label="Zeros">{row?.zero ?? "—"}</td>
                        <td data-label="Recorded Late Arrivals">{n ?? "—"}</td>
                        <td data-label="Rate">
                          {row?.matched && n && row.zero !== null
                            ? ((100 * row.zero) / n).toFixed(3) + "%"
                            : "Unavailable"}
                        </td>
                        <td data-label="Excluded from Late Arrivals">
                          {row && n != null ? row.scheduled - n : "Unavailable"}
                        </td>
                        <td data-label="Possible Returns">
                          {row?.possibleReturns ?? "Unavailable"}
                        </td>
                        <td data-label="Missing Causes">
                          {row?.missingCauses ?? "Unavailable"}
                        </td>
                        <td data-label="Rules">
                          {row?.directive ?? "Unavailable"}
                        </td>
                        <td data-label="Coverage">
                          {coverage.report} / {coverage.flights}
                        </td>
                        <td data-label="Monthly Count Gap">
                          {row?.gap ?? "Unavailable"}
                        </td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>
          </details>
        </div>
        {filters.month &&
          (() => {
            const row = trend.find(
              (x) => x.coverage.month === filters.month,
            )?.row;
            return (
              <section aria-label="Selected Airline Month">
                <h3>Selected Airline Month</h3>
                {row ? (
                  <>
                    <dl className={styles.monthDetails}>
                      <div>
                        <dt>Scheduled</dt>
                        <dd>{row.scheduled}</dd>
                      </div>
                      <div>
                        <dt>Recorded Late Arrivals</dt>
                        <dd>
                          {row.eligibleLate ??
                            (row.matched ? row.impliedLate : "Unavailable")}
                        </dd>
                      </div>
                      <div>
                        <dt>Zero-Cause Arrivals</dt>
                        <dd>{row.zero ?? "Unavailable"}</dd>
                      </div>
                      <div>
                        <dt>On Time</dt>
                        <dd>{row.on_time}</dd>
                      </div>
                      <div>
                        <dt>Canceled</dt>
                        <dd>{row.cancelled}</dd>
                      </div>
                      <div>
                        <dt>Diverted</dt>
                        <dd>{row.diverted}</dd>
                      </div>
                      <div>
                        <dt>Possible Returns</dt>
                        <dd>{row.possibleReturns ?? "Unavailable"}</dd>
                      </div>
                      <div>
                        <dt>Missing Causes</dt>
                        <dd>{row.missingCauses ?? "Unavailable"}</dd>
                      </div>
                      <div>
                        <dt>Monthly Count Gap</dt>
                        <dd>{row.gap} flight equivalents</dd>
                      </div>
                      <div>
                        <dt>Report Coverage</dt>
                        <dd>
                          {trend.find((x) => x.coverage.month === filters.month)
                            ?.coverage.report ?? "Unavailable"}
                        </dd>
                      </div>
                      <div>
                        <dt>Flight Coverage</dt>
                        <dd>
                          {trend.find((x) => x.coverage.month === filters.month)
                            ?.coverage.flights ?? "Unavailable"}
                        </dd>
                      </div>
                    </dl>
                    <a
                      href={`/airlines/${row.code}/${row.month}?${monthlyParams}`}
                    >
                      Open Monthly Evidence
                    </a>{" "}
                    · <a href={row.evidence}>Download Monthly JSON</a>
                  </>
                ) : (
                  <p>Evidence unavailable for this month.</p>
                )}
              </section>
            );
          })()}
      </section>
      <details open>
        <summary>Search Flagged Flights</summary>
        <p>
          Search published flagged records. Full population search is available
          locally.
        </p>
        <div className={styles.filters}>
          {keys.slice(0, 4).map((key, i) => (
            <label key={key}>
              {labels[i]}
              {["rule", "carrier", "month", "verification", "source"].includes(
                key,
              ) ? (
                <select
                  aria-label={labels[i]}
                  value={
                    key === "carrier" && filters.carrier
                      ? (currentCarrier?.carrier ?? filters.carrier)
                      : filters[key]
                  }
                  onChange={(e) =>
                    update({
                      [key]: e.target.value,
                      page: "",
                      selected: "",
                      ...(key === "month" ? { through: "" } : {}),
                    })
                  }
                >
                  <option value="">
                    All{" "}
                    {key === "rule"
                      ? "Rules"
                      : key === "carrier"
                        ? "Airlines"
                        : "Months"}
                  </option>
                  {[
                    ...new Set(
                      key === "rule"
                        ? data.flights.flatMap((f) => f.issues)
                        : key === "carrier"
                          ? rows.map((r) => r.carrier)
                          : key === "month"
                            ? study.coverage.map((c) => c.month)
                            : key === "verification"
                              ? rows.map((r) => r.flightStatus)
                              : study.coverage.map((c) => c.flights),
                    ),
                  ]
                    .sort()
                    .map((v) => (
                      <option key={v} value={v}>
                        {v.replaceAll("_", " ")}
                      </option>
                    ))}
                </select>
              ) : (
                <input
                  ref={key === "q" ? search : undefined}
                  type={
                    key === "q" ? "search" : key === "date" ? "date" : "text"
                  }
                  value={filters[key]}
                  onChange={(e) =>
                    update({ [key]: e.target.value, page: "", selected: "" })
                  }
                />
              )}
            </label>
          ))}
        </div>
        <details>
          <summary>More Filters</summary>
          <div className={styles.filters}>
            {keys.slice(4).map((key) => (
              <label key={key}>
                {labels[keys.indexOf(key)]}
                {key === "verification" || key === "source" ? (
                  <select
                    value={filters[key]}
                    onChange={(e) =>
                      update({ [key]: e.target.value, page: "", selected: "" })
                    }
                  >
                    <option value="">All</option>
                    {[
                      ...new Set(
                        key === "verification"
                          ? rows.map((r) => r.flightStatus)
                          : study.coverage.map((c) => c.flights),
                      ),
                    ]
                      .sort()
                      .map((v) => (
                        <option key={v}>{v}</option>
                      ))}
                  </select>
                ) : (
                  <input
                    type={key === "date" ? "date" : "text"}
                    value={filters[key]}
                    onChange={(e) =>
                      update({ [key]: e.target.value, page: "", selected: "" })
                    }
                  />
                )}
              </label>
            ))}
          </div>
        </details>
        <button
          onClick={() => {
            update({ ...blank, page: "", selected: "", through: "" });
            search.current?.focus();
          }}
        >
          Clear Filters
        </button>{" "}
        <button onClick={download}>Download Filtered CSV</button>
        <p role="status" id="flight-results" tabIndex={-1}>
          {flights.length.toLocaleString("en-US")} matching records
        </p>
        <div className={styles.scroll}>
          <table className={styles.results}>
            <thead>
              <tr>
                <th>Date</th>
                <th>Flight</th>
                <th>Route</th>
                <th>Delay (min)</th>
                <th>Evidence</th>
              </tr>
            </thead>
            <tbody>
              {flights.slice(page * 10, (page + 1) * 10).map((f) => (
                <tr key={f.recordId}>
                  <td>{f.date}</td>
                  <td>
                    {f.carrier} {f.flight || "Number missing"}
                  </td>
                  <td>
                    {f.origin} → {f.destination}
                  </td>
                  <td>
                    {f.arrivalDelay ? (
                      <>
                        {f.arrivalDelay}
                        <span className={styles.unit}> min</span>
                      </>
                    ) : (
                      "Unavailable"
                    )}
                  </td>
                  <td>
                    <button onClick={() => selectFlight(f.recordId)}>
                      Select
                    </button>{" "}
                    <a href={flightLink(f, params, study.edition)}>
                      View Record
                    </a>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        {flights.length > 10 && (
          <p>
            <button disabled={page === 0} onClick={() => changePage(page - 1)}>
              Previous
            </button>{" "}
            Page {page + 1} of {Math.ceil(flights.length / 10)}{" "}
            <button
              disabled={(page + 1) * 10 >= flights.length}
              onClick={() => changePage(page + 1)}
            >
              Next
            </button>
          </p>
        )}
        {selected && (
          <section
            aria-label="Selected Flight"
            id="selected-flight"
            tabIndex={-1}
          >
            <h3>Selected Flight</h3>
            <p>
              {selected.carrier} {selected.flight} · {selected.date}
            </p>
            <button
              disabled={index === 0}
              onClick={() => selectFlight(flights[index - 1].recordId)}
            >
              Previous Flight
            </button>{" "}
            <button
              disabled={index === flights.length - 1}
              onClick={() => selectFlight(flights[index + 1].recordId)}
            >
              Next Flight
            </button>{" "}
            <button
              onClick={() => {
                if (!navigator.clipboard?.writeText) {
                  setCopied(false);
                  document.getElementById("share-url")?.focus();
                  return;
                }
                void navigator.clipboard
                  .writeText(window.location.href)
                  .then(() => setCopied(true))
                  .catch(() => setCopied(false));
              }}
            >
              Copy Link
            </button>{" "}
            <a href={flightLink(selected, params, study.edition)}>
              Permanent Evidence Page
            </a>
            {copied && <span role="status"> Link copied.</span>}
            <label>
              {" "}
              Share URL{" "}
              <input
                id="share-url"
                readOnly
                value={
                  typeof window === "undefined" ? "" : window.location.href
                }
                onFocus={(e) => e.currentTarget.select()}
              />
            </label>
            <FlightEvidence flight={selected} edition={study.edition} />
          </section>
        )}
      </details>
    </div>
  );
}
