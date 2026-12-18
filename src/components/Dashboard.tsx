"use client";

import { useEffect, useMemo, useRef, useState } from "react";
import Image from "next/image";
import Link from "next/link";
import type { Publication, Row } from "@/lib/contract";

const number = new Intl.NumberFormat("en-US");
const monthName = (value: string) => {
  const [year, month] = value.split("-").map(Number);
  return new Date(Date.UTC(year, month - 1)).toLocaleDateString("en-US", {
    month: "short",
    year: "numeric",
    timeZone: "UTC",
  });
};
const pretty = (name: string) =>
  name.toLowerCase().replace(/\b\w/g, (c) => c.toUpperCase());
const badge = (status: string) =>
  status === "UNSAT"
    ? "Contradiction"
    : status === "SAT"
      ? "Compatible"
      : status === "UNAVAILABLE"
        ? "Unavailable"
        : status === "UNKNOWN"
          ? "Inconclusive"
          : status;

export default function Dashboard() {
  const [data, setData] = useState<Publication | null>(null);
  const [loading, setLoading] = useState(true);
  const [carrier, setCarrier] = useState("");
  const [month, setMonth] = useState("");
  const [sort, setSort] = useState("gap");
  useEffect(() => {
    const restoreSelection = () => {
      const params = new URLSearchParams(window.location.search);
      setCarrier(params.get("carrier") || "");
      setMonth(params.get("month") || "");
    };
    window.addEventListener("popstate", restoreSelection);
    fetch("/api/aviation/v1/latest")
      .then((r) => (r.ok ? r.json() : null))
      .then((publication) => {
        const params = new URLSearchParams(window.location.search);
        setCarrier(params.get("carrier") || "");
        setMonth(params.get("month") || "");
        setData(publication);
      })
      .catch(() => setData(null))
      .finally(() => setLoading(false));
    return () => window.removeEventListener("popstate", restoreSelection);
  }, []);
  const rows = useMemo(() => data?.rows || [], [data]);
  const airlines = useMemo(
    () => [...new Set(rows.map((r) => r.carrier))].sort(),
    [rows],
  );
  const ranked = useMemo(
    () =>
      airlines
        .map((name) => {
          const records = rows.filter((r) => r.carrier === name);
          const tested = records.filter(
            (r) => r.checks.counts === "UNSAT" || r.checks.counts === "SAT",
          );
          const scheduled = records.reduce((n, r) => n + r.scheduled, 0);
          return {
            name,
            count: tested.filter((r) => r.checks.counts === "UNSAT").length,
            total: tested.length,
            untested: records.length - tested.length,
            gap: tested.reduce(
              (n, r) => n + (r.checks.counts === "UNSAT" ? r.gap : 0),
              0,
            ),
            scheduled,
            onTime: records.reduce((n, r) => n + r.on_time, 0),
            canceled: records.reduce((n, r) => n + r.cancelled, 0),
          };
        })
        .sort((a, b) => b.count - a.count || a.name.localeCompare(b.name)),
    [rows, airlines],
  );
  const leader = ranked[0];
  const chosenCarrier = airlines.includes(carrier)
    ? carrier
    : leader?.name || "";
  const history = useMemo(
    () =>
      rows
        .filter((r) => r.carrier === chosenCarrier)
        .sort((a, b) => a.month.localeCompare(b.month)),
    [rows, chosenCarrier],
  );
  const selected =
    history.find((r) => r.month === month) ||
    [...history].reverse().find((r) => r.checks.counts === "UNSAT") ||
    history.at(-1);
  const failureGroups = useMemo(
    () =>
      [...ranked].sort((a, b) => {
        if (sort === "name") return a.name.localeCompare(b.name);
        if (sort === "onTime" || sort === "canceled") {
          if (!a.scheduled || !b.scheduled) return b.scheduled - a.scheduled;
          const av =
            sort === "onTime"
              ? a.onTime / a.scheduled
              : a.canceled / a.scheduled;
          const bv =
            sort === "onTime"
              ? b.onTime / b.scheduled
              : b.canceled / b.scheduled;
          return bv - av || a.name.localeCompare(b.name);
        }
        return b.count - a.count || a.name.localeCompare(b.name);
      }),
    [ranked, sort],
  );
  const conclusive = ranked.reduce((n, a) => n + a.total, 0);
  const dateRange = rows.length
    ? [...new Set(rows.map((r) => r.month))].sort()
    : [];
  const percent = (n: number, denominator: number) =>
    denominator ? ((100 * n) / denominator).toFixed(1) + "%" : "Unavailable";
  const choose = (nextCarrier: string, nextMonth = "") => {
    setCarrier(nextCarrier);
    setMonth(nextMonth);
    const params = new URLSearchParams();
    if (nextCarrier) params.set("carrier", nextCarrier);
    if (nextMonth) params.set("month", nextMonth);
    window.history.pushState(null, "", "?" + params.toString());
  };
  const months = useMemo(
    () => (data?.coverage ?? []).map((c) => c.month).sort(),
    [data],
  );
  const chartWidth = months.length > 36 ? months.length * 32 : undefined;
  const chart = useRef<HTMLDivElement>(null);
  useEffect(() => {
    const container = chart.current;
    const active = container?.querySelector<HTMLElement>(
      "button[aria-pressed=true]",
    );
    if (container && active) {
      const target = active.getBoundingClientRect();
      const frame = container.getBoundingClientRect();
      if (target.left < frame.left || target.right > frame.right)
        container.scrollLeft +=
          target.left - frame.left - (frame.width - target.width) / 2;
    }
  }, [selected]);
  const maxGap = Math.max(3, ...history.map((r) => Math.abs(r.gap)));
  const floor = (100 * 2.5) / maxGap;
  return (
    <main>
      <header className="topbar">
        <Link className="brand" href="/">
          <Image src="/brand/logo-icon.png" alt="" width={31} height={31} />
          <span>
            travelcanary<small className="brand-by">by Hypertrial Labs</small>
          </span>
        </Link>
        {rows.length > 0 && (
          <nav aria-label="Main navigation">
            <a href="#investigation">Investigation</a>
            <a href="#airlines">Airlines</a>
            <a href="#coverage">Coverage</a>
            <a href="#methodology">Methodology</a>
          </nav>
        )}
        <span className="local">Local research edition</span>
      </header>
      <div className="shell">
        {loading ? (
          <section className="empty" aria-live="polite">
            <h1 className="load-title">Loading the latest investigation…</h1>
          </section>
        ) : !data || rows.length === 0 ? (
          <section className="empty" aria-live="polite">
            <div>
              <p className="eyebrow">Your local workspace</p>
              <h1>Start with the source.</h1>
              {data && (
                <p>
                  No observations in {data.coverage.length} study months. Run{" "}
                  <code>bin/travelcanary status</code> to inspect each source
                  attempt.
                </p>
              )}
              <p>
                No aviation publication is available yet. Run the local audit to
                create the first research publication, then refresh this page.
              </p>
              <code>bin/travelcanary backfill --months 36</code>
            </div>
          </section>
        ) : (
          <>
            <section className="finding" id="investigation">
              <div className="finding-top">
                <div>
                  <p className="eyebrow">Current investigation</p>
                  <h1>
                    {leader?.count ? (
                      <>
                        {pretty(leader.name)} has {leader.count}{" "}
                        {leader.count === 1 ? "month" : "months"} with delay
                        totals outside the rounding limit.
                      </>
                    ) : conclusive ? (
                      <>No contradictions among the conclusive count checks.</>
                    ) : (
                      <>No conclusive count checks are available.</>
                    )}
                  </h1>
                  <p>
                    {leader?.count ? (
                      <>
                        Across those months, the five reported causes add up to{" "}
                        {leader.gap ? (
                          <>
                            <strong>
                              {number.format(Math.abs(leader.gap))}{" "}
                              {leader.gap > 0 ? "fewer" : "more"} flight
                              equivalents
                            </strong>{" "}
                            than the arrival totals imply.
                          </>
                        ) : (
                          <>
                            the expected total overall, with offsetting monthly
                            differences.
                          </>
                        )}{" "}
                      </>
                    ) : null}
                    We allow half a flight equivalent of rounding for each
                    cause.
                  </p>
                </div>
                <div className="finding-stat">
                  <strong>
                    {dateRange.length}
                    <span> / {data.coverage.length}</span>
                  </strong>
                  <p>Study months with observations</p>
                  <small>
                    {monthName(dateRange[0])} – {monthName(dateRange.at(-1)!)}
                  </small>
                  {rows.some((r) => r.source === "baseline") && (
                    <a href="#coverage" className="source-label">
                      {rows.every((r) => r.source === "baseline")
                        ? "Research baseline only"
                        : "Includes baseline data"}
                    </a>
                  )}
                </div>
              </div>
              <div className="study-note">
                <strong>What this means</strong>
                <span>
                  The model assumes every delay is fully attributed. A
                  discrepancy does not identify missing flights or establish
                  responsibility.
                </span>
              </div>
            </section>
            <section className="history-section" id="history">
              <div className="section-head">
                <div>
                  <p className="eyebrow">Explore the evidence</p>
                  <h2>Delay attribution by month</h2>
                  <p>
                    Select a month to inspect the calculation and its source.
                  </p>
                </div>
                <label className="select-label">
                  Airline
                  <select
                    aria-label="Airline"
                    value={chosenCarrier}
                    onChange={(e) => choose(e.target.value)}
                  >
                    {airlines.map((a) => (
                      <option key={a} value={a}>
                        {pretty(a)}
                      </option>
                    ))}
                  </select>
                </label>
              </div>
              <div className="chart-wrap">
                <div className="chart-title">
                  <span>Gap in flight equivalents · bars show magnitude</span>
                  <span className="threshold">2.5 rounding limit</span>
                </div>
                <div className="chart-scroll" ref={chart}>
                  <div
                    className="chart"
                    style={{ minWidth: chartWidth }}
                    role="group"
                    aria-label="Monthly differences in flight equivalents"
                  >
                    <div
                      className="chart-bound"
                      style={{ bottom: floor + "%" }}
                      aria-hidden="true"
                    />
                    {months.map((m) => {
                      const r = history.find((item) => item.month === m);
                      return r ? (
                        <button
                          key={m}
                          className={
                            "bar-cell " +
                            (selected?.month === m ? "selected" : "")
                          }
                          onClick={() => choose(chosenCarrier, m)}
                          title={
                            monthName(m) +
                            ": " +
                            r.gap +
                            " flight equivalents, " +
                            badge(r.checks.counts)
                          }
                          aria-label={
                            monthName(m) +
                            ", difference " +
                            r.gap +
                            ", " +
                            badge(r.checks.counts)
                          }
                          aria-pressed={selected?.month === m}
                        >
                          <span className="bar-value">{r.gap}</span>
                          <span
                            className={
                              "bar " +
                              (r.checks.counts === "UNSAT"
                                ? "bar-fail"
                                : r.checks.counts !== "SAT"
                                  ? "bar-unknown"
                                  : "")
                            }
                            style={{
                              height: (Math.abs(r.gap) / maxGap) * 100 + "%",
                            }}
                          />
                          <span className="bar-month">
                            {m.endsWith("-01")
                              ? "’" + m.slice(2, 4)
                              : m.slice(5)}
                          </span>
                        </button>
                      ) : (
                        <span
                          key={m}
                          className="bar-cell missing"
                          aria-label={monthName(m) + ", no observation"}
                          title={monthName(m) + ": no observation"}
                        >
                          <span aria-hidden="true" className="missing-mark">
                            —
                          </span>
                          <span className="bar-month">
                            {m.endsWith("-01")
                              ? "’" + m.slice(2, 4)
                              : m.slice(5)}
                          </span>
                        </span>
                      );
                    })}
                  </div>
                  <div
                    className="chart-foot"
                    style={{ minWidth: chartWidth && chartWidth + 10 }}
                  >
                    <span>{months[0] && monthName(months[0])}</span>
                    <span>Flight month · dash means no observation</span>
                    <span>{months.at(-1) && monthName(months.at(-1)!)}</span>
                  </div>
                </div>
              </div>
              {selected && <Detail row={selected} />}
            </section>
            <section id="airlines" className="airlines">
              <div className="section-head">
                <div>
                  <p className="eyebrow">All operating carriers</p>
                  <h2>Airline comparison</h2>
                  <p>
                    Percentages use summed reported counts over scheduled
                    operations in the available records. Contradiction counts
                    exclude inconclusive checks.
                  </p>
                </div>
                <label className="select-label">
                  Sort by
                  <select
                    value={sort}
                    onChange={(e) => setSort(e.target.value)}
                  >
                    <option value="gap">Contradictions</option>
                    <option value="name">Airline name</option>
                    <option value="onTime">On-time percentage</option>
                    <option value="canceled">Cancellation percentage</option>
                  </select>
                </label>
              </div>
              <div className="table-scroll">
                <table>
                  <thead>
                    <tr>
                      <th scope="col">Operating airline</th>
                      <th scope="col">Contradictions</th>
                      <th scope="col">Conclusive months</th>
                      <th scope="col">Not conclusive</th>
                      <th scope="col">On time</th>
                      <th scope="col">Canceled</th>
                      <th scope="col">Gap in flagged months</th>
                    </tr>
                  </thead>
                  <tbody>
                    {failureGroups.map((a) => (
                      <tr key={a.name}>
                        <th scope="row">
                          <button
                            className="table-link"
                            onClick={() => {
                              choose(a.name);
                              document
                                .getElementById("history")
                                ?.scrollIntoView();
                            }}
                          >
                            {pretty(a.name)}
                          </button>
                        </th>
                        <td>{a.count}</td>
                        <td>{a.total}</td>
                        <td>{a.untested}</td>
                        <td>{percent(a.onTime, a.scheduled)}</td>
                        <td>{percent(a.canceled, a.scheduled)}</td>
                        <td>{number.format(a.gap)}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </section>
            <section id="coverage" className="coverage">
              <div>
                <p className="eyebrow">Study coverage</p>
                <h2>Available data</h2>
                <p>
                  Historical coverage depends on the reports and flight files
                  available to this local study. A baseline is a supplied
                  research extract and does not independently establish source
                  coverage.
                </p>
                <a className="download" href={data.kit}>
                  Download replay kit
                </a>
              </div>
              <div className="coverage-list">
                <div>
                  <strong>
                    {
                      data.coverage.filter((c) => c.report === "available")
                        .length
                    }
                  </strong>
                  <span>Months with source reports</span>
                </div>
                <div>
                  <strong>
                    {
                      data.coverage.filter((c) => c.report === "baseline")
                        .length
                    }
                  </strong>
                  <span>Months from baseline</span>
                </div>
                <div>
                  <strong>
                    {
                      data.coverage.filter((c) => c.flights === "available")
                        .length
                    }
                  </strong>
                  <span>Months with flight records</span>
                </div>
                <details>
                  <summary>View month-by-month coverage</summary>
                  <ul>
                    {data.coverage.map((c) => (
                      <li key={c.month}>
                        <b>{monthName(c.month)}</b>
                        <span>
                          Report {c.report} · flights {c.flights}
                          {c.note ? " · " + c.note : ""}
                        </span>
                      </li>
                    ))}
                  </ul>
                </details>
              </div>
            </section>
            <section id="methodology" className="methodology">
              <div>
                <p className="eyebrow">Our methodology</p>
                <h2>How the checks work</h2>
              </div>
              <div>
                <p>
                  Each late arrival contributes one unit across five causes.
                  Five rounding allowances of 0.5 give a maximum total
                  difference of 2.5 flight equivalents. The exact test also
                  requires each cause to be nonnegative.
                </p>
                <p>
                  For a conclusive result, three checks must agree. Python uses
                  fractions, Z3 solves the simultaneous constraints, and a Lean
                  checker tests whether the target fits within the combined
                  intervals.
                </p>
                <p>
                  Compatibility means the checked figures can agree under the
                  model. It does not establish that a flight occurred as
                  reported or explain a discrepancy.
                </p>
                <p>
                  Generated {new Date(data.generatedAt).toLocaleString()} ·
                  Revision {data.revision.slice(0, 12)}
                </p>
              </div>
            </section>
          </>
        )}
        <footer>
          <Link className="brand" href="/">
            <Image src="/brand/logo-icon.png" alt="" width={31} height={31} />
            <span>
              travelcanary<small className="brand-by">by Hypertrial Labs</small>
            </span>
          </Link>
          <p>Independent research into the data behind travel.</p>
          <span>Local research edition</span>
        </footer>
      </div>
    </main>
  );
}

function Detail({ row }: { row: Row }) {
  return (
    <div className="detail">
      <div className="detail-head">
        <div>
          <p className="eyebrow">Selected observation</p>
          <h3>
            {pretty(row.carrier)} <span> / {monthName(row.month)}</span>
          </h3>
        </div>
        <span
          className={
            "status " + (row.checks.counts === "UNSAT" ? "status-fail" : "")
          }
        >
          {badge(row.checks.counts)}
        </span>
      </div>
      <div className="detail-grid">
        <div>
          <span>Scheduled operations</span>
          <strong>{number.format(row.scheduled)}</strong>
        </div>
        <div>
          <span>Implied late arrivals</span>
          <strong>{number.format(row.impliedLate)}</strong>
        </div>
        <div>
          <span>Sum of causes</span>
          <strong>{number.format(row.causeSum)}</strong>
        </div>
        <div>
          <span>Difference</span>
          <strong>{number.format(row.gap)}</strong>
        </div>
      </div>
      <div className="check-list" aria-label="Verification outcomes">
        <span>
          Count model <b>{badge(row.checks.counts)}</b>
        </span>
        <span>
          Wider allowance <b>{badge(row.checks.wide)}</b>
        </span>
        <span>
          Percentage model <b>{badge(row.checks.percentages)}</b>
        </span>
        <span>
          Reliability checks <b>{badge(row.reliability)}</b>
        </span>
        <span>
          Flight attribution <b>{badge(row.flightStatus)}</b>
        </span>
      </div>
      <p className="detail-note">
        Subtract {number.format(row.on_time)} on-time arrivals,{" "}
        {number.format(row.cancelled)} cancellations and{" "}
        {number.format(row.diverted)} diversions from{" "}
        {number.format(row.scheduled)} scheduled operations. This leaves{" "}
        {number.format(row.impliedLate)} implied late arrivals. The five
        displayed cause totals add to {number.format(row.causeSum)}.
      </p>
      <details className="calculation">
        <summary>View published cause totals</summary>
        <dl>
          {[
            "Air carrier",
            "Weather",
            "National Aviation System",
            "Security",
            "Late aircraft",
          ].map((name, i) => (
            <div key={name}>
              <dt>{name}</dt>
              <dd>
                {number.format(row.causes[i])}{" "}
                <span>({row.causePcts[i]}%)</span>
              </dd>
            </div>
          ))}
        </dl>
        <p>
          The count model allows half a flight equivalent per displayed
          category. The wider check allows one. The percentage model allows
          0.005 percentage points per displayed category.
        </p>
      </details>
      <div className="detail-links">
        <a href={row.evidence}>Download evidence</a>
        {row.url && (
          <a href={row.url} target="_blank" rel="noreferrer">
            View source report
          </a>
        )}
        <span>
          {row.source === "baseline"
            ? "Supplied research baseline"
            : "Source report"}{" "}
          · Page {row.page} · {row.revisions} earlier editions
        </span>
      </div>
    </div>
  );
}
