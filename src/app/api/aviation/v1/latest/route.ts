import { current, offline } from "@/lib/reader";
export const dynamic = "force-dynamic";
export async function GET() {
  try {
    return Response.json(await current(), {
      headers: { "Cache-Control": "no-store" },
    });
  } catch {
    return offline();
  }
}
