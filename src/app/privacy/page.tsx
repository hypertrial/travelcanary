import { ReaderFrame } from "@/components/ReaderFrame";
import { information, summaryForPage as readSummary } from "@/lib/metadata";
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
    <ReaderFrame edition={edition}>
      {study && <EditionNotice mode={study.mode} />}
      <section className="hero-v2">
        <h1>Privacy</h1>
        <p className="hero-lede">
          Search filters in this interface run in your browser.
        </p>
        <p>
          The hosting provider may process routine network requests. The
          evidence comes from public aviation records.
        </p>
      </section>
    </ReaderFrame>
  );
}
