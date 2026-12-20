import { blobOrigin, checkStatus, readV2 } from "@/lib/v2";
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
    const { last: lastSuccess, gap } = await checkStatus(study);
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
    // A frozen local study has coverage, but makes no claim of live freshness.
    const snapshot = !blobOrigin() && mode === "official" && !lastSuccess;
    const status =
      mode === "demo"
        ? "demo"
        : snapshot && reports >= 36 && matched >= 12
          ? "snapshot"
        : mode === "research"
          ? "degraded"
          : age >= 72
            ? "critical"
            : age >= 36
              ? "stale"
              : !gap && age >= 0 && matched >= 12 && reports >= 36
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
        gap,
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
