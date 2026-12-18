import { readV2 } from "@/lib/v2";
import { offline } from "@/lib/reader";
export const dynamic = "force-dynamic";
export async function GET(request: Request) {
  const edition = new URL(request.url).searchParams.get("edition");
  if (!edition || !/^[a-f0-9]{64}$/.test(edition))
    return new Response(null, { status: 400 });
  try {
    const study = await readV2(edition);
    if (!study) return offline();
    const reports = new Map(
      study.rows.map((r) => [
        r.month,
        { month: r.month, type: r.source, sha256: r.sha256, url: r.url },
      ]),
    );
    return Response.json(
      {
        version: "aviation/source-manifest-v1",
        edition,
        mode: study.mode,
        unit: "minutes",
        revision: study.revision,
        generatedAt: study.generatedAt,
        coverage: study.coverage,
        reports: [...reports.values()],
        flightArchives: study.archives ?? null,
        archiveIndex:
          study.mode === "demo"
            ? "synthetic"
            : study.archives
              ? "complete"
              : "See source.flights in the monthly evidence for this older edition",
        monthlyEvidence: study.rows.map((r) => ({
          month: r.month,
          carrier: r.code,
          directive: r.directive ?? Number(r.month.slice(0, 4)) - 1986,
          sha256: r.evidence.split("/").at(-1)?.slice(0, 64),
          url: r.evidence,
        })),
        kit: study.kit,
      },
      {
        headers: {
          "Content-Disposition":
            'attachment; filename="sources-' + edition + '.json"',
          "Cache-Control": "public, max-age=31536000, immutable",
        },
      },
    );
  } catch {
    return offline();
  }
}
