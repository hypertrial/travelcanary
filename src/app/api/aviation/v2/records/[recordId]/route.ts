import { createHash } from "node:crypto";
import { readV2 } from "@/lib/v2";
import { allocation } from "@/lib/flight";
import { offline } from "@/lib/reader";

export const dynamic = "force-dynamic";
const hash = /^[a-f0-9]{64}$/;
export async function GET(
  request: Request,
  { params }: { params: Promise<{ recordId: string }> },
) {
  const { recordId } = await params;
  const edition = new URL(request.url).searchParams.get("edition");
  if (!edition || !hash.test(edition) || !hash.test(recordId))
    return new Response(null, { status: 400 });
  try {
    const study = await readV2(edition);
    const flight = study?.flights.find((f) => f.recordId === recordId);
    const row = study?.rows.find(
      (r) => r.code === flight?.carrier && r.month === flight?.date.slice(0, 7),
    );
    if (!study || !flight || !row) return new Response(null, { status: 404 });
    const record = {
      version: "aviation/flight-v1",
      edition,
      mode: study.mode,
      flight,
      unit: "minutes",
      directive: row.directive ?? Number(row.month.slice(0, 4)) - 1986,
      monthlyEvidence: row.evidence,
      arithmetic: allocation(flight),
    };
    const digest = createHash("sha256")
      .update(
        JSON.stringify(record, (_, v) =>
          v && typeof v === "object" && !Array.isArray(v)
            ? Object.fromEntries(
                Object.entries(v).sort(([a], [b]) =>
                  a < b ? -1 : a > b ? 1 : 0,
                ),
              )
            : v,
        ),
      )
      .digest("hex");
    return Response.json(
      { ...record, digest },
      {
        headers: {
          "Content-Disposition":
            'attachment; filename="flight-' + recordId + '.json"',
          "Cache-Control": "public, max-age=31536000, immutable",
        },
      },
    );
  } catch {
    return offline();
  }
}
