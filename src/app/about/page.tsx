import Link from "next/link";
import { readV2 } from "@/lib/v2";
import { EditionNotice } from "@/components/Evidence";
export const dynamic = "force-dynamic";
export const metadata = { title: "About" };
export default async function About({
  searchParams,
}: {
  searchParams: Promise<{ edition?: string }>;
}) {
  const { edition } = await searchParams;
  const study = await readV2(edition).catch(() => null);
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
        <p className="eyebrow">About</p>
        <h1>TravelCanary</h1>
        <p className="hero-lede">
          Independent research into the data behind travel, by Hypertrial.
        </p>
        <p>
          TravelCanary makes calculations and their supporting evidence
          accessible for inspection and replay.
        </p>
      </section>
    </main>
  );
}
