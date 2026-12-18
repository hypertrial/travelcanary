import { ReaderFrame } from "@/components/ReaderFrame";
import Link from "next/link";
import { EditionNotice } from "@/components/Evidence";
import { readV2 } from "@/lib/v2";
export const dynamic = "force-dynamic";
const verdict = {
  SAT: "Compatible under the stated assumptions",
  UNSAT: "Incompatible under the stated assumptions",
  UNKNOWN: "Inconclusive",
  UNAVAILABLE: "Insufficient applicable evidence",
  TIMEOUT: "Verification did not complete",
  ERROR: "Verification failed",
};
export async function generateMetadata({
  params,
}: {
  params: Promise<{ carrier: string; month: string }>;
}) {
  const { carrier, month } = await params;
  return {
    title: carrier + " · " + month,
    description:
      "Review this airline’s monthly counts, reconciliation and solver evidence.",
  };
}
export default async function AirlinePage({
  params,
  searchParams,
}: {
  params: Promise<{ carrier: string; month: string }>;
  searchParams: Promise<{ edition?: string }>;
}) {
  const key = await params;
  const query = await searchParams;
  const { edition } = query;
  const back = new URLSearchParams(query);
  // An omitted carrier in Explore means All Airlines, even on a single-airline chart.
  if (back.get("section") !== "explore" && !back.has("carrier")) {
    back.set("carrier", key.carrier);
  }
  back.set("section", "explore");
  if (!back.has("month")) back.set("month", key.month);
  const study = await readV2(edition).catch(() => null);
  const row = study?.rows.find(
    (r) => r.code === key.carrier && r.month === key.month,
  );
  return (
    <ReaderFrame edition={edition} story>
      <Link className="story-back" href={`/?${back}#explore`}>
        ← Back to Explore
      </Link>
      {study && <EditionNotice mode={study.mode} />}
      <section className="hero-v2">
        {row ? (
          <>
            <p className="eyebrow">Airline Month</p>
            <h1>{row.carrier}</h1>
            <p className="hero-lede">{row.month}</p>
            <div className="hero-metrics">
              <div>
                <strong>{row.scheduled.toLocaleString("en-US")}</strong>
                <span>Scheduled Operations</span>
              </div>
              <div>
                <strong>{row.impliedLate.toLocaleString("en-US")}</strong>
                <span>Implied Late Arrivals</span>
              </div>
              <div>
                <strong>{row.gap}</strong>
                <span>Flight-Equivalent Gap</span>
              </div>
            </div>
            <p>
              The five reported causes add up to{" "}
              {row.causeSum.toLocaleString("en-US")} flight equivalents.{" "}
              {row.checks.counts === "UNSAT"
                ? "Allowing half a flight per rounded cause cannot close this gap."
                : "The count check allows half a flight per cause."}
            </p>
            <div className="table-scroll">
              <table>
                <thead>
                  <tr>
                    <th>Reported Cause</th>
                    <th>Flight Equivalents</th>
                    <th>Scheduled Share</th>
                  </tr>
                </thead>
                <tbody>
                  {[
                    "Air carrier",
                    "Extreme weather",
                    "National aviation system",
                    "Security",
                    "Late aircraft",
                  ].map((label, i) => (
                    <tr key={label}>
                      <td>{label}</td>
                      <td>{row.causes[i].toLocaleString("en-US")}</td>
                      <td>{row.causePcts[i]}%</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            <p>
              Half-unit allowance · {verdict[row.checks.counts]} (
              {row.checks.counts}) <br />
              One-unit allowance · {verdict[row.checks.wide]} ({row.checks.wide}
              ) <br />
              Percentage allowance · {verdict[row.checks.percentages]} (
              {row.checks.percentages})
            </p>
            <p>
              {row.matched ? (
                <>
                  The four population totals agree with the flight archive. That
                  does not prove the same individual flights were counted.{" "}
                  {row.zero} late arrivals have all-zero cause fields. Using
                  complete records, {row.fits} of {row.causes.length} cause
                  totals fit within half a flight equivalent.
                </>
              ) : (
                "A complete flight comparison is unavailable for this population."
              )}{" "}
              Full attribution result · {verdict[row.flightStatus]} (
              {row.flightStatus})
            </p>
            <p>
              Reported on time {row.on_time.toLocaleString("en-US")} · Canceled{" "}
              {row.cancelled.toLocaleString("en-US")} · Diverted{" "}
              {row.diverted.toLocaleString("en-US")}
            </p>
            <p>
              Cancellation rank {row.cancellationRank ?? "unavailable"} ·
              On-time rank {row.onTimeRank ?? "unavailable"}. Ranks compare the
              reporting carriers in this month.
            </p>
            <a href={row.evidence}>Download Monthly JSON and Solver Queries</a>
            {" · "}
            <a href={study?.kit}>Replay Kit with SMT-LIB Files</a>
            {" · "}
            <Link href={`/methodology?edition=${study?.edition}`}>
              How to Read These Checks
            </Link>
            {row.url && (
              <>
                {" "}
                · <a href={row.url}>Read the Source Report ↗</a>
              </>
            )}
          </>
        ) : (
          <>
            <h1>Airline Month Unavailable</h1>
            <p>The requested observation or edition could not be found.</p>
          </>
        )}
      </section>
    </ReaderFrame>
  );
}
