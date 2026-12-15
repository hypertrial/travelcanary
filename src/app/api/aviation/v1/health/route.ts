import { current, offline, asset } from "@/lib/reader";
export const dynamic = "force-dynamic";
export async function GET() {
  try {
    const p = await current();
    for (const key of [p.kit, ...p.rows.map((r) => r.evidence)])
      await asset(key.split("/").pop()!);
    const complete = p.coverage.filter(
      (c) => c.report === "available" && c.flights === "available",
    ).length;
    const degraded =
      !p.rows.length ||
      complete < p.coverage.length ||
      p.rows.some((r) =>
        [...Object.values(r.checks), r.flightStatus, r.reliability].some(
          (s) => s !== "UNSAT" && s !== "SAT",
        ),
      );
    return Response.json(
      {
        status: degraded ? "degraded" : "ok",
        months: p.coverage.length,
        complete,
        observations: p.rows.length,
        generatedAt: p.generatedAt,
        revision: p.revision,
      },
      { headers: { "Cache-Control": "no-store" } },
    );
  } catch {
    return offline();
  }
}
