import Link from "next/link";
import { EditionNotice } from "@/components/Evidence";
import { readV2 } from "@/lib/v2";
export const dynamic = "force-dynamic";
export const metadata = { title: "Coverage | TravelCanary" };
export default async function Coverage({
  searchParams,
}: {
  searchParams: Promise<{ edition?: string }>;
}) {
  const { edition } = await searchParams;
  const study = await readV2(edition).catch(() => null);
  return (
    <main className="shell">
      <section className="hero-v2">
        <Link href={edition ? `/?edition=${encodeURIComponent(edition)}` : "/"}>
          ← TravelCanary
        </Link>
        {study && <EditionNotice mode={study.mode} />}
        <p className="eyebrow">Source Coverage</p>
        <h1>Reports and Flight Archives</h1>
        {study ? (
          <div className="table-scroll">
            <table>
              <thead>
                <tr>
                  <th>Month</th>
                  <th>Report</th>
                  <th>Flights</th>
                  <th>Note</th>
                </tr>
              </thead>
              <tbody>
                {study.coverage.map((c) => (
                  <tr key={c.month}>
                    <td>{c.month}</td>
                    <td>{c.report}</td>
                    <td>{c.flights}</td>
                    <td>{c.note}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        ) : (
          <p>Coverage is unavailable for this edition.</p>
        )}
        {study && (
          <>
            <h2>Source Checks and Revisions</h2>
            <p>
              Last successful source check {study.lastSuccess || "unavailable"}.
              Edition generated {study.generatedAt}.
            </p>
            {study.revisions.length ? (
              <ul>
                {study.revisions.map((r, i) => (
                  <li key={`${r.sha256}-${i}`}>
                    {r.month} · {r.kind} · observed {r.observed} ·{" "}
                    <code>{r.sha256}</code>
                  </li>
                ))}
              </ul>
            ) : (
              <p>No source revisions recorded in this edition.</p>
            )}
          </>
        )}
      </section>
    </main>
  );
}
