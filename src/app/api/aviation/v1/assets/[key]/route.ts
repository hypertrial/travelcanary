import { asset } from "@/lib/reader";
export const dynamic = "force-dynamic";
export async function GET(
  _request: Request,
  { params }: { params: Promise<{ key: string }> },
) {
  try {
    const { key } = await params;
    const data = await asset(key);
    const zip = key.endsWith(".zip");
    return new Response(new Uint8Array(data), {
      headers: {
        "Content-Type": zip ? "application/zip" : "application/json",
        "Content-Disposition":
          'attachment; filename="' +
          (zip ? "travelcanary-replay.zip" : key) +
          '"',
        "Cache-Control": "private, max-age=31536000, immutable",
      },
    });
  } catch {
    return new Response(null, {
      status: 404,
      headers: { "Cache-Control": "no-store" },
    });
  }
}
