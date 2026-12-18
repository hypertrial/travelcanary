import { information, summaryForPage as readSummary } from "@/lib/metadata";
import Link from "next/link";
import { EditionNotice } from "@/components/Evidence";
import { readCorrections, checkStatus } from "@/lib/v2";
export const dynamic = "force-dynamic";
export const generateMetadata = information(
  "/coverage",
  "Source Coverage",
  "Check which DOT reports and BTS flight archives are available and inspect the source editions and revisions.",
);
export default async function Coverage({
  searchParams,
}: {
  searchParams: Promise<{ edition?: string }>;
}) {
  const { edition } = await searchParams;
  const study = await readSummary(edition).catch(() => null);
  const corrections =
    study?.mode === "official" ? await readCorrections().catch(() => null) : [];
  const status = study ? await checkStatus(study, !!edition) : null;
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
        <p className="eyebrow">Source Coverage</p>
        <h1>Reports and Flight Archives</h1>
        {study ? (
          <div className="table-scroll responsive-table coverage-table">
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
                    <td data-label="Month">{c.month}</td>
                    <td data-label="Report">
                      {c.report === "baseline" ? "Transcribed" : c.report}
                    </td>
                    <td data-label="Flights">{c.flights}</td>
                    <td data-label="Note">{c.note || "—"}</td>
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
            {status?.gap && (
              <p role="status">
                {status.gap} The previous edition remains available.
              </p>
            )}
            <p>
              Last successful source check{" "}
              {status?.last || study.lastSuccess || "unavailable"}. Edition
              generated {study.generatedAt}.
            </p>
            <p>
              <a href={"/api/aviation/v2/manifest?edition=" + study.edition}>
                Download Source Manifest
              </a>
              {" · "}
              <a href={study.kit}>Download Replay Kit</a>
            </p>
            <h2>Published Corrections</h2>
            {corrections === null ? (
              <p role="alert">Correction history is unavailable.</p>
            ) : corrections.length === 0 ? (
              <p>No published corrections recorded.</p>
            ) : (
              corrections.map((c) => (
                <article key={c.edition}>
                  <h3>{c.sourceChange}</h3>
                  <p>{c.explanation}</p>
                  <p>
                    <a href={"/?edition=" + c.previous}>
                      Original Publication ·{" "}
                      {c.originalPublishedAt.slice(0, 10)}
                    </a>{" "}
                    · {c.previousResult}
                  </p>
                  <p>
                    <a href={"/?edition=" + c.edition}>
                      Revision · {c.revisedAt.slice(0, 10)}
                    </a>{" "}
                    · {c.newResult}
                  </p>
                </article>
              ))
            )}
            <h2>Source Editions</h2>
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
