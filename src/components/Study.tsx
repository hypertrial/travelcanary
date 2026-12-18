"use client";
import { useEffect, useState } from "react";
import Link from "next/link";
import Image from "next/image";
import dynamic from "next/dynamic";
import type { Study, Feature } from "@/lib/v2";
import { EditionNotice, FlightEvidence, CopyLink } from "./Evidence";
import { allocation, directive40, flightPath, recordPath } from "@/lib/flight";

const Explorer = dynamic(() => import("./Explorer"), {
  loading: () => <p role="status">Loading explorer…</p>,
});
const fmt = new Intl.NumberFormat("en-US");
const month = (s: string) =>
  new Date(s + "-01T00:00:00Z").toLocaleDateString("en-US", {
    timeZone: "UTC",
    year: "numeric",
    month: "long",
  });
const github = "https://github.com/hypertrial/travelcanary";
type Section = "explore" | "evidence" | "";
function locationSection(): Section {
  const p = new URLSearchParams(location.search);
  const section = p.get("section") ?? location.hash.slice(1);
  if (section === "evidence" || section === "explore") return section;
  return !p.has("section") &&
    ["carrier", "month", "q", "rule", "selected"].some((key) => p.has(key))
    ? "explore"
    : "";
}
function Sensitivity({
  scenario: s,
  demo,
}: {
  scenario: NonNullable<Feature["scenario"]>;
  demo: boolean;
}) {
  const [count, setCount] = useState(0);
  return (
    <details className="sensitivity">
      <summary>Explore Cancellation Sensitivity</summary>
      <h3>June 2026 · Hypothetical Classifications</h3>
      <p>
        Southwest recorded {fmt.format(s.cancelled)} cancellations in{" "}
        {fmt.format(s.scheduled)} scheduled flights. United recorded{" "}
        {fmt.format(s.rivalCancelled)} in {fmt.format(s.rivalScheduled)}.
        Counting the affected flights as diversions leaves these cancellation
        rates unchanged.
      </p>
      <label>
        Hypothetical Reclassifications
        <input
          type="range"
          min={0}
          max={s.affected}
          value={count}
          onChange={(e) => setCount(Number(e.target.value))}
        />
      </label>
      <p aria-live="polite">
        With {count} additional cancellations ({s.cancelled + count} total),
        Southwest would rank #{count >= s.threshold ? s.rivalRank : s.rank}.
        United would rank #{count >= s.threshold ? s.rank : s.rivalRank}.
      </p>
      <p>
        All scheduled counts and peer totals stay fixed. Comparing exact
        fractions changes the order at {s.threshold} of {s.affected}.{" "}
        {demo
          ? "These are simulated counts."
          : "The Lean proof covers the frozen June counts and every tested reclassification in this range."}{" "}
        The fields suggest continued travel. This exercise does not establish
        any actual cancellation.
      </p>
    </details>
  );
}
export default function StudyView({
  study,
  archived = false,
  status,
}: {
  study: Study;
  archived?: boolean;
  status: { last: string | null; gap: string | null; checkedAt: number };
}) {
  const [section, setSection] = useState<Section>("");
  useEffect(() => {
    const restore = () => setSection(locationSection());
    restore();
    window.addEventListener("popstate", restore);
    window.addEventListener("hashchange", restore);
    return () => {
      window.removeEventListener("popstate", restore);
      window.removeEventListener("hashchange", restore);
    };
  }, []);
  function toggle(key: Section) {
    const next = section === key ? "" : key;
    const url = new URL(location.href);
    url.searchParams.set("edition", study.edition);
    url.searchParams.set("section", next || "closed");
    url.hash = next;
    window.history.pushState(null, "", url);
    setSection(next);
  }
  const f = study.feature;
  const flight = f?.flight;
  const values = flight && allocation(flight);
  const pin = "?edition=" + study.edition;
  const reportCount = study.coverage.filter(
    (c) => c.report === "available",
  ).length;
  const flightCount = study.coverage.filter(
    (c) => c.flights === "available",
  ).length;
  const latest = study.coverage
    .filter((c) => c.report === "available" && c.flights === "available")
    .at(-1)?.month;
  const synthetic = study.mode === "demo";
  const time = status.last;
  const age = time ? (status.checkedAt - Date.parse(time)) / 3600000 : Infinity;
  const accessDenied = study.coverage.some((c) =>
    c.note.includes("report: HTTP 403"),
  );
  const freshness =
    status.gap || accessDenied
      ? "Incomplete"
      : age < 0 || !time
        ? "Status unknown"
        : age >= 72
          ? "Check overdue"
          : age >= 36
            ? "Stale"
            : "Current";
  return (
    <main className="flagship">
      <header className="mast">
        <Link href="/" prefetch={false} className="wordmark">
          <Image
            priority
            src="/brand/logo-icon.png"
            width={38}
            height={38}
            alt=""
          />
          <span>
            TravelCanary<small>by Hypertrial</small>
          </span>
        </Link>
        <nav aria-label="Main Navigation">
          <a href={"/about" + pin}>About</a>
          <a href={github}>
            GitHub <span aria-hidden="true">↗</span>
          </a>
        </nav>
      </header>
      {study.mode === "official" ? (
        <p className="edition-label">
          Official sources · U.S. Department of Transportation and Bureau of
          Transportation Statistics
        </p>
      ) : (
        <EditionNotice mode={study.mode} />
      )}
      {archived && (
        <p className="edition-label">
          Pinned edition · {study.generatedAt.slice(0, 10)} ·{" "}
          <Link href="/">View Current Edition</Link>
        </p>
      )}
      {f && flight && values ? (
        <section className="headline" aria-label="Featured Investigation">
          <div>
            <h1>Where Did the Delay Go?</h1>
            <p className="identity-line">
              Southwest Airlines · WN {flight.flight} ·{" "}
              <span style={{ whiteSpace: "nowrap" }}>
                {new Date(flight.date + "T00:00:00Z").toLocaleDateString(
                  "en-US",
                  {
                    month: "long",
                    day: "numeric",
                    year: "numeric",
                    timeZone: "UTC",
                  },
                )}
              </span>
            </p>
            <dl className="comparison">
              <div>
                <dt>Arrival Delay</dt>
                <dd>
                  {values.arrival ?? "—"} <span>min</span>
                </dd>
              </div>
              <div>
                <dt>Assigned Delay</dt>
                <dd>
                  {values.assigned ?? "—"} <span>min</span>
                </dd>
              </div>
            </dl>
            <p>
              The flight arrived {values.arrival} minutes late. Its{" "}
              {synthetic ? "simulated" : "published"} record assigns zero
              minutes across all five delay causes.
            </p>
          </div>
          <aside>
            <h2>{synthetic ? "Synthetic Sample" : "March–October 2026"}</h2>
            <p>
              <strong>
                {fmt.format(f.zero)} of {fmt.format(f.late)}
              </strong>{" "}
              late Southwest arrivals had five explicit zeros.
            </p>
            <p className="caveat">
              All {fmt.format(f.zero)} also carry return code 9. A return or
              diversion could affect reporting requirements.{" "}
              <a href={directive40}>Read the Rules ↗</a>
            </p>
          </aside>
        </section>
      ) : (
        <section className="headline">
          <div>
            <h1>Follow the Evidence</h1>
            <p>
              This edition has no verified featured comparison. Explore the
              available airline records and coverage below.
            </p>
          </div>
        </section>
      )}
      <div className="actions">
        {(["evidence", "explore"] as const).map((key) => (
          <button
            key={key}
            id={key}
            aria-controls={key + "-panel"}
            aria-expanded={section === key}
            onClick={() => toggle(key)}
          >
            {key === "evidence" ? "Check the Evidence" : "Explore Flights"}
          </button>
        ))}
        {f && (
          <a href={"/findings/southwest-delay-attribution" + pin}>
            Read the Finding
          </a>
        )}
      </div>
      <section
        id="evidence-panel"
        hidden={section !== "evidence"}
        className="disclosure"
        aria-label="Featured Flight Evidence"
      >
        {section === "evidence" && (
          <>
            {flight && (
              <>
                <div className="evidence-links">
                  <a href={flightPath(flight, study.edition)}>
                    Permanent Flight Page
                  </a>
                  <CopyLink path={flightPath(flight, study.edition)} />
                  <a href={recordPath(flight, study.edition)}>
                    Download Flight JSON
                  </a>
                </div>
                <FlightEvidence
                  flight={flight}
                  edition={study.edition}
                  showDownload={false}
                />
              </>
            )}
            {f?.scenario && (
              <Sensitivity scenario={f.scenario} demo={synthetic} />
            )}
            <h2>Reproduce the Study</h2>
            <p>
              Check the kit against its SHA-256 filename, unpack it and follow
              the included instructions. The kit rechecks the supplied
              observations. Reproducing extraction requires the original files.
            </p>
            <div className="evidence-links">
              <a href={study.kit}>Download Replay Kit</a>
              <a href={"/api/aviation/v2/manifest" + pin}>Source Manifest</a>
              <a href={"/methodology" + pin}>Verification Methods</a>
            </div>
          </>
        )}
      </section>
      <section
        id="explore-panel"
        hidden={section !== "explore"}
        className="disclosure"
        aria-label="Explore Flights"
      >
        {section === "explore" && (
          <Explorer key={study.edition} study={study} />
        )}
      </section>
      {status.gap && (
        <p role="status">{status.gap} Showing the last verified edition.</p>
      )}
      <div className="source-line">
        <div>
          <a href={"/coverage" + pin}>Source Coverage</a>
          <span>
            {synthetic
              ? "Simulated records"
              : `${reportCount} DOT reports · ${flightCount} BTS archives`}
            {study.mode === "research" &&
              !latest &&
              flightCount > 0 &&
              " · Flights through " +
                month(
                  study.coverage
                    .filter((c) => c.flights === "available")
                    .at(-1)!.month,
                )}
            {latest && " · Through " + month(latest)}
          </span>
        </div>
        <div>
          <strong>
            {archived
              ? "Checked at Publication"
              : synthetic
                ? "Last Checked"
                : "Last Checked · " + freshness}
          </strong>
          <span>
            {synthetic
              ? "Offline Demo"
              : time
                ? time.slice(0, 16).replace("T", " ") + " UTC"
                : accessDenied
                  ? "DOT reports unavailable (HTTP 403)"
                  : "No successful source check"}
          </span>
        </div>
      </div>
      <footer>
        <nav aria-label="Footer">
          <a href={"/methodology" + pin}>Methodology</a>
          <a href={"/coverage" + pin}>Evidence and Revisions</a>
          <a href={github}>GitHub</a>
          <a href={"/privacy" + pin}>Privacy</a>
        </nav>
        <a href="https://www.hypertrial.ai/">TravelCanary by Hypertrial</a>
      </footer>
    </main>
  );
}
