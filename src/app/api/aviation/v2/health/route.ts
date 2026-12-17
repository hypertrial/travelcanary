import { lastDiscovery, readV2 } from "@/lib/v2";
import { offline } from "@/lib/reader";
export const dynamic = "force-dynamic";
export async function GET() {
  try {
    const study = await readV2();
    if (!study) return offline();
    const {
      edition,
      revision,
      generatedAt,
      lastSuccess: lastVerifiedSourceCheck,
      coverage,
      rows,
      mode,
    } = study;
    const lastSuccess = (await lastDiscovery(study)) ?? lastVerifiedSourceCheck;
    const age = lastSuccess
      ? (Date.now() - Date.parse(lastSuccess)) / 3600000
      : Infinity;
    const reports = coverage.filter((c) => c.report === "available").length;
    const matched = coverage.filter(
      (c) =>
        c.report === "available" &&
        c.flights === "available" &&
        rows.some((r) => r.month === c.month) &&
        rows.every((r) => r.month !== c.month || r.matched),
    ).length;
    const status =
      mode === "demo"
        ? "demo"
        : mode === "research"
          ? "degraded"
          : age >= 72
            ? "critical"
            : age >= 36
              ? "stale"
              : matched >= 12 && reports >= 36
                ? "ok"
                : "degraded";
    return Response.json(
      {
        status,
        mode,
        edition,
        revision,
        generatedAt,
        lastSuccess,
        lastVerifiedSourceCheck,
        latestMonth: coverage.at(-1)?.month,
        reports,
        matched,
        observations: rows.length,
      },
      { headers: { "Cache-Control": "no-store" } },
    );
  } catch {
    return offline();
  }
}
