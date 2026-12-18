import type { MetadataRoute } from "next";
import { approved, summaryForPage } from "@/lib/metadata";
export const dynamic = "force-dynamic";
export default async function robots(): Promise<MetadataRoute.Robots> {
  const study = await summaryForPage().catch(() => null);
  const allowed = approved(study);
  return {
    rules: {
      userAgent: "*",
      ...(allowed ? { allow: "/" } : { disallow: "/" }),
    },
    ...(allowed ? { sitemap: "https://travelcanary.org/sitemap.xml" } : {}),
  };
}
