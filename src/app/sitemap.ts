import type { MetadataRoute } from "next";
import { readV2 } from "@/lib/v2";
export const dynamic = "force-dynamic";
export default async function sitemap(): Promise<MetadataRoute.Sitemap> {
  const study = await readV2().catch(() => null);
  if (
    process.env.TRAVELCANARY_INDEXABLE !== "true" ||
    study?.mode !== "official"
  )
    return [];
  return [
    "",
    "/findings/southwest-delay-attribution",
    "/coverage",
    "/methodology",
    "/about",
    "/privacy",
  ].map((path) => ({ url: `https://travelcanary.org${path}` }));
}
