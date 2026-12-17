import { blobOrigin, readAsset } from "@/lib/v2";
export const dynamic = "force-dynamic";
export async function GET(
  _request: Request,
  { params }: { params: Promise<{ key: string }> },
) {
  try {
    const { key } = await params;
    if (!/^[0-9a-f]{64}\.(zip|json)$/.test(key)) throw Error("Invalid asset");
    const zip = key.endsWith(".zip");
    const origin = blobOrigin();
    if (origin && zip)
      return Response.redirect(origin + "/aviation/v2/assets/" + key, 307);
    return new Response(new Uint8Array(await readAsset(key)), {
      headers: {
        "Content-Type": zip ? "application/zip" : "application/json",
        "Content-Disposition": 'attachment; filename="' + key + '"',
        "Cache-Control": "public, max-age=31536000, immutable",
      },
    });
  } catch {
    return new Response(null, {
      status: 404,
      headers: { "Cache-Control": "no-store" },
    });
  }
}
