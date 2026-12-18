import { ReaderFrame } from "@/components/ReaderFrame";
import { information, summaryForPage as readSummary } from "@/lib/metadata";
import { EditionNotice } from "@/components/Evidence";
export const dynamic = "force-dynamic";
export const generateMetadata = information(
  "/about",
  "About",
  "Meet TravelCanary, Hypertrial Labs’ independent study of U.S. aviation statistics.",
);
export default async function About({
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
        <p className="eyebrow">About</p>
        <h1>TravelCanary</h1>
        <p className="hero-lede">
          Independent research into the data behind travel, by Hypertrial Labs.
        </p>
        <p>
          TravelCanary makes calculations and their supporting evidence
          accessible for inspection and replay.
        </p>
      </section>
    </ReaderFrame>
  );
}
