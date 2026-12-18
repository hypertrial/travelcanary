import { information, summaryForPage as readSummary } from "@/lib/metadata";
import Link from "next/link";
import { EditionNotice } from "@/components/Evidence";
export const dynamic = "force-dynamic";
export const generateMetadata = information(
  "/methodology",
  "Methodology",
  "Read the assumptions behind the flight, rounding and reconciliation checks and how to replay them.",
);
export default async function Methodology({
  searchParams,
}: {
  searchParams: Promise<{ edition?: string }>;
}) {
  const { edition } = await searchParams;
  const study = await readSummary(edition).catch(() => null);
  return (
    <main className="shell info-shell">
      <section className="hero-v2">
        <Link
          className="story-back"
          href={edition ? `/?edition=${encodeURIComponent(edition)}` : "/"}
        >
          ← TravelCanary
        </Link>
        {study && <EditionNotice mode={study.mode} />}
        <p className="eyebrow">Methodology</p>
        <h1>How the Checks Work</h1>
        <p className="hero-lede">
          TravelCanary checks the relationships between reported counts,
          percentages and flight records.
        </p>
        <p>
          For each carrier month, scheduled operations minus on-time arrivals,
          cancellations and diversions gives implied late arrivals. The count
          model asks whether nonnegative cause allocations fit the displayed
          figures within a rounding allowance and add to that implied total.
        </p>
        <p>
          Exact rational arithmetic, Z3 and Lean must agree for conclusive model
          results. Missing sources, incomplete fields and mismatched populations
          remain distinct from compatible and incompatible results.
        </p>
        <h2>What the Results Mean</h2>
        <p>
          SAT means the displayed figures can fit together under the stated
          allowance. UNSAT means they cannot. UNKNOWN means the available
          evidence is inconclusive. UNAVAILABLE indicates missing evidence. A
          timeout or checker error stops publication.
        </p>
        <p>
          Each cause count can vary by half a flight equivalent. A separate
          sensitivity check allows a full equivalent per cause. The percentage
          model allows 0.005 percentage points on either side of each displayed
          percentage. Each test includes both endpoints.
        </p>
        <p>
          A late arrival is at least 15 minutes behind schedule. Canceled and
          diverted flights are excluded from cause allocation. For each complete
          record, TravelCanary divides each cause by the reported arrival delay,
          sums these shares and tests the rounded results. Missing minutes stay
          separate from recorded zeros.
        </p>
        <p>
          <a href="https://www.transportation.gov/airconsumer/air-travel-consumer-reports">
            DOT Consumer Reports
          </a>
          {" · "}
          <a href="https://www.transtats.bts.gov/OT_Delay/OT_DelayCause1.asp">
            BTS Delay Attribution
          </a>
        </p>
        <p>
          These checks depend on the reporting rules, source extraction and
          assumptions. They cannot by themselves establish what happened to a
          flight or assign responsibility.
        </p>
      </section>
    </main>
  );
}
