import { ReaderFrame } from "@/components/ReaderFrame";
import Link from "next/link";
import { EditionNotice, FlightEvidence } from "@/components/Evidence";
import { readV2 } from "@/lib/v2";
export const dynamic = "force-dynamic";
export async function generateMetadata({
  params,
}: {
  params: Promise<{ carrier: string; flight: string; date: string }>;
}) {
  const { carrier, flight, date } = await params;
  return {
    title: carrier + " " + flight + " · " + date,
    description:
      "Review the reported times, delay attribution and checks for this flight record.",
  };
}
export default async function FlightPage({
  params,
  searchParams,
}: {
  params: Promise<{
    date: string;
    carrier: string;
    flight: string;
    recordId: string;
  }>;
  searchParams: Promise<{ edition?: string }>;
}) {
  const key = await params;
  const query = await searchParams;
  const { edition } = query;
  const back = new URLSearchParams(query);
  back.set("section", "explore");
  const study = await readV2(edition).catch(() => null);
  const flight = study?.flights.find(
    (f) =>
      f.recordId === key.recordId &&
      f.date === key.date &&
      f.carrier === key.carrier &&
      (f.flight || "unreported") === key.flight,
  );
  return (
    <ReaderFrame edition={edition} story>
      <Link className="story-back" href={`/?${back}#explore`}>
        ← Back to Explore
      </Link>
      {study && <EditionNotice mode={study.mode} />}
      {flight && study ? (
        <>
          <header className="story-intro">
            <p className="eyebrow">Flagged Flight Record</p>
            <h1>
              {flight.carrier} {flight.flight || "· Flight number missing"}
            </h1>
            <p className="hero-lede">
              {flight.date} · {flight.origin} → {flight.destination}
            </p>
            <p>
              {flight.arrivalDelay
                ? flight.arrivalDelay.startsWith("-")
                  ? `This record reports an arrival ${flight.arrivalDelay.slice(1)} minutes early.`
                  : flight.arrivalDelay === "0"
                    ? "This record reports an on-time arrival."
                    : `This record reports a ${flight.arrivalDelay}-minute arrival delay.`
                : "The arrival delay is not recorded."}{" "}
              The checks below compare fields in the source record and do not
              assign responsibility.
            </p>
            <Link
              href={`/airlines/${flight.carrier}/${flight.date.slice(0, 7)}?edition=${study.edition}`}
            >
              View the Airline Month →
            </Link>
          </header>
          <FlightEvidence flight={flight} edition={study.edition} />
          <p>
            <Link
              href={`/findings/southwest-delay-attribution?edition=${study.edition}`}
            >
              Explore the Wider Finding →
            </Link>
          </p>
        </>
      ) : (
        <section className="hero-v2">
          <h1>Flight Unavailable</h1>
          <p>The requested flight or edition could not be found.</p>
        </section>
      )}
    </ReaderFrame>
  );
}
