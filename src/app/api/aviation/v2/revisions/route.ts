import { readV2 } from "@/lib/v2";
import { offline } from "@/lib/reader";
export const dynamic = "force-dynamic";
export async function GET() {
  try {
    const study = await readV2();
    if (!study) return offline();
    const { edition, revisions } = study;
    return Response.json(
      { edition, revisions },
      { headers: { "Cache-Control": "no-store" } },
    );
  } catch {
    return offline();
  }
}
