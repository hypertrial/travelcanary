import type { MetadataRoute } from "next";
import { approved, summaryForPage } from "@/lib/metadata";
export const dynamic = "force-dynamic";
export default async function sitemap(): Promise<MetadataRoute.Sitemap> {
  const study = await summaryForPage().catch(() => null);
  if (!approved(study)) return [];
  return [
    "",
    "/findings/southwest-delay-attribution",
    "/coverage",
    "/methodology",
    "/about",
    "/privacy",
  ].map((path) => ({ url: `https://travelcanary.org${path}` }));
}
