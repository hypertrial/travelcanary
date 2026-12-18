import { information, summaryForPage as readSummary } from "@/lib/metadata";
import Link from "next/link";
import { EditionNotice, FlightEvidence } from "@/components/Evidence";
export const dynamic = "force-dynamic";
export const generateMetadata = information(
  "/findings/southwest-delay-attribution",
  "Where Did the Delay Go? The Southwest Finding",
  "Inspect Southwest flight 247 and the March through October 2026 comparison, its reporting assumptions and supporting evidence.",
);
const fmt = new Intl.NumberFormat("en-US");
export default async function FindingPage({
  searchParams,
}: {
  searchParams: Promise<{ edition?: string }>;
}) {
  const { edition } = await searchParams;
  const study = await readSummary(edition).catch(() => null);
  const feature = study?.feature;
  return (
    <main className="shell story-shell">
      <Link
        className="story-back"
        href={edition ? `/?edition=${encodeURIComponent(edition)}` : "/"}
      >
        ← TravelCanary
      </Link>
      {study && <EditionNotice mode={study.mode} />}
      {feature && study ? (
        <>
          <header className="story-intro">
            <p className="eyebrow">The Investigation</p>
            <h1>Where Did the Delay Go?</h1>
            <p className="hero-lede">
              One flight’s delay and the pattern behind it.
            </p>
            <p>
              From March through October 2026, {fmt.format(feature.zero)} of{" "}
              {fmt.format(feature.late)} late Southwest arrivals had explicit
              zeros in all five delay-cause fields. Together, those records show{" "}
              {fmt.format(feature.minutes)} delay minutes, with a median delay
              of {fmt.format(feature.median)} minutes.
            </p>
            <p>
              In the comparison carriers, {fmt.format(feature.peerZero)} of{" "}
              {fmt.format(feature.peerLate)} late arrivals had all-zero cause
              fields. We counted {fmt.format(feature.peerMissing)} incomplete
              cause records separately. Monthly totals agree across the two
              sources. That does not establish that they include exactly the
              same flights.
            </p>
          </header>
          <FlightEvidence flight={feature.flight} edition={study.edition} />
          <section className="evidence-card">
            <p className="eyebrow">The Monthly Reports</p>
            <h2>Two Different Measurements</h2>
            <p>
              Subtracting on-time, canceled and diverted flights from scheduled
              operations gives the number of late arrivals. The five cause
              counts together fall short by {fmt.format(feature.gap)} flight
              equivalents. The archive contains {fmt.format(feature.zero)}{" "}
              flights with five zeros.
            </p>
            <p>
              For each complete record, we divided the minutes in each cause by
              the arrival delay. Adding these shares by month and rounding each
              cause total once reproduces {fmt.format(feature.fits)} of{" "}
              {feature.months * 5} displayed counts.{" "}
              {feature.fits === feature.months * 5 &&
                feature.gap - feature.zero === 1 &&
                "Rounding accounts for the remaining flight equivalent in this reconstruction."}{" "}
              This calculation cannot establish how DOT produced the tables.
            </p>
            <Link
              href={`/airlines/${feature.flight.carrier}/${feature.flight.date.slice(0, 7)}?edition=${study.edition}`}
            >
              Inspect the Featured Airline Month →
            </Link>
          </section>
          <section className="evidence-card">
            <h2>What Could Explain the Fields?</h2>
            <p>
              The flight record shows a landing back at the origin, another
              takeoff and a final arrival. That sequence suggests the flight
              continued. Under BTS guidance, a completed air return would
              normally be a diversion. If the reporting exemption applied, it
              could explain the zeros. The record marks neither a diversion nor
              a cancellation, so we cannot establish whether it applied. The
              original airline submission and the history of
              transformations in the public export are unavailable.
            </p>
            {feature.scenario && (
              <p>
                A separate sensitivity test considers a hypothetical change to
                cancellation counts. The recomputed cancellation ranks are{" "}
                {feature.scenario.rank} and {feature.scenario.rivalRank}. At
                least {feature.scenario.threshold} of{" "}
                {feature.scenario.affected} affected flights would need to be
                reclassified as canceled to change the order of Southwest and
                United. The source fields suggest continuation, so the scenario
                does not establish cancellations.
              </p>
            )}
            <Link href={`/?edition=${study.edition}&section=evidence#evidence`}>
              Explore the Sensitivity Test →
            </Link>
          </section>
          <div className="source-box">
            <span>Edition {study.edition}</span>
            <Link
              href={`/flights/${feature.flight.date}/${feature.flight.carrier}/${feature.flight.flight}/${feature.flight.recordId}?edition=${study.edition}`}
            >
              Permanent Flight Link
            </Link>
            <a href={study.kit}>Download Replay Kit</a>
          </div>
        </>
      ) : (
        <section className="hero-v2">
          <h1>Finding Unavailable</h1>
          <p>The requested finding or edition could not be found.</p>
        </section>
      )}
    </main>
  );
}
