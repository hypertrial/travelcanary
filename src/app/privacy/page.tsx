import { information, summaryForPage as readSummary } from "@/lib/metadata";
import Link from "next/link";
import { EditionNotice } from "@/components/Evidence";
export const dynamic = "force-dynamic";
export const generateMetadata = information(
  "/privacy",
  "Privacy",
  "Learn how TravelCanary handles flight searches and network requests.",
);
export default async function Privacy({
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
        <p className="eyebrow">Privacy</p>
        <h1>Privacy</h1>
        <p className="hero-lede">
          Search filters in this interface run in your browser.
        </p>
        <p>
          The hosting provider may process routine network requests. The
          evidence comes from public aviation records.
        </p>
      </section>
    </main>
  );
}
