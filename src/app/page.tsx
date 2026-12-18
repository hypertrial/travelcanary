import {
  information,
  summaryForPage as readSummary,
  approved,
} from "@/lib/metadata";
import Link from "next/link";

import StudyView from "@/components/Study";
import { checkStatus } from "@/lib/v2";

export const dynamic = "force-dynamic";
export const generateMetadata = information(
  "/",
  "TravelCanary by Hypertrial Labs",
  "Compare a flight’s recorded arrival delay with the minutes assigned to five causes. Examine the source fields and explore monthly patterns.",
);
export default async function Home({
  searchParams,
}: {
  searchParams: Promise<{ edition?: string }>;
}) {
  const query = await searchParams;
  const { edition } = query;
  let study;
  try {
    study = await readSummary(edition);
  } catch {
    return (
      <main className="shell">
        <section className="empty">
          <div>
            <h1>Publication Unavailable</h1>
            <p>
              The publication could not be validated or loaded. Please try again
              later.
            </p>
            {edition ? (
              <Link href="/">View the Current Edition</Link>
            ) : (
              <form action="/" method="get">
                <button type="submit" className="primary-link">
                  Try Again
                </button>
              </form>
            )}
          </div>
        </section>
      </main>
    );
  }
  if (study)
    return (
      <>
        {!Object.keys(query).length && approved(study) && (
          <script
            type="application/ld+json"
            dangerouslySetInnerHTML={{
              __html: JSON.stringify({
                "@context": "https://schema.org",
                "@type": "Dataset",
                name: "TravelCanary aviation study",
                description:
                  "Cross-checks of US airline reports and flight records",
                url: "https://travelcanary.org/",
                creator: { "@type": "Organization", name: "Hypertrial Labs" },
                dateModified: study.generatedAt,
                version: study.edition,
              }),
            }}
          />
        )}
        <StudyView
          study={study}
          archived={!!edition}
          status={await checkStatus(study, !!edition)}
        />
      </>
    );
  if (edition)
    return (
      <main className="shell">
        <section className="empty">
          <div>
            <h1>Edition Unavailable</h1>
            <p>This cited edition could not be loaded.</p>
            <Link href="/">View the Current Edition</Link>
          </div>
        </section>
      </main>
    );
  return (
    <main className="shell">
      <section className="empty">
        <div>
          <h1>No Aviation Edition Yet</h1>
          <p>
            Run <code>make demo</code> to explore synthetic records or{" "}
            <code>bin/travelcanary backfill --months 36</code> for a research
            study.
          </p>
          <Link href="/legacy">View Earlier Local Publications</Link>
        </div>
      </section>
    </main>
  );
}
