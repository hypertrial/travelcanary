import type { MetadataRoute } from "next";
import { readV2 } from "@/lib/v2";
export const dynamic = "force-dynamic";
export default async function robots(): Promise<MetadataRoute.Robots> {
  const study = await readV2().catch(() => null);
  const allowed =
    process.env.TRAVELCANARY_INDEXABLE === "true" && study?.mode === "official";
  return {
    rules: {
      userAgent: "*",
      ...(allowed ? { allow: "/" } : { disallow: "/" }),
    },
    ...(allowed ? { sitemap: "https://travelcanary.org/sitemap.xml" } : {}),
  };
}
