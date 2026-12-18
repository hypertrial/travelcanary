import type { Metadata } from "next";
import { cache } from "react";
import { readSummary, type Study } from "./v2";

export const summaryForPage = cache((edition?: string) => readSummary(edition));
export function approved(study: Study | null) {
  return (
    process.env.TRAVELCANARY_INDEXABLE === "true" &&
    process.env.VERCEL_ENV === "production" &&
    study?.mode === "official" &&
    !!study.feature
  );
}
export function information(path: string, title: string, description: string) {
  return async ({
    searchParams,
  }: {
    searchParams: Promise<Record<string, string | string[] | undefined>>;
  }): Promise<Metadata> => {
    const params = await searchParams;
    if (
      Object.keys(params).length ||
      !approved(await summaryForPage(undefined).catch(() => null))
    )
      return { title, description, robots: { index: false, follow: false } };
    return {
      title,
      description,
      robots: { index: true, follow: true },
      alternates: { canonical: path },
      openGraph: {
        type: "website",
        title,
        description,
        url: path,
        images: [
          {
            url: "/social",
            width: 1200,
            height: 630,
            alt: "TravelCanary by Hypertrial Labs",
          },
        ],
      },
    };
  };
}
