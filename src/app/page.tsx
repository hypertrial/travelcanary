import Link from "next/link";
import Dashboard from "@/components/Dashboard";
import StudyView from "@/components/Study";
import { readV2 } from "@/lib/v2";

export const dynamic = "force-dynamic";
export default async function Home({
  searchParams,
}: {
  searchParams: Promise<{ edition?: string }>;
}) {
  const { edition } = await searchParams;
  let study;
  try {
    study = await readV2(edition);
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
      <StudyView
        study={{ ...study, rows: [], flights: [] }}
        rowCount={study.rows.length}
        flightCount={study.flights.length}
      />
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
  return <Dashboard />;
}
