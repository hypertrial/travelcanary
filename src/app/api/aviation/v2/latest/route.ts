import { offline } from "@/lib/reader";
import { readV2 } from "@/lib/v2";
export const dynamic = "force-dynamic";

export async function GET(request: Request) {
  try {
    const edition =
      new URL(request.url).searchParams.get("edition") ?? undefined;
    if (edition !== undefined && !/^[0-9a-f]{64}$/.test(edition))
      return new Response(null, { status: 400 });
    const study = await readV2(edition);
    if (!study) return offline();
    return Response.json(study, {
      headers: {
        "Cache-Control": edition
          ? "public, max-age=31536000, immutable"
          : "no-store",
        ETag: '"' + study.edition + '"',
      },
    });
  } catch {
    return offline();
  }
}
