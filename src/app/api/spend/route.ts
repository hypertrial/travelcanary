import { createHmac, timingSafeEqual } from "node:crypto";
import { put } from "@vercel/blob";
export const dynamic = "force-dynamic";
export async function POST(request: Request) {
  const secret = process.env.SPEND_WEBHOOK_SECRET,
    token = process.env.CONTROL_BLOB_READ_WRITE_TOKEN;
  const budget = process.env.SPEND_BUDGET_ID,
    team = process.env.SPEND_TEAM_ID;
  if (!secret || !token || !budget || !team)
    return new Response(null, { status: 503 });
  const length = request.headers.get("content-length");
  if (length && (!/^\d+$/.test(length) || Number(length) > 16384))
    return new Response(null, { status: 413 });
  if (!request.body) return new Response(null, { status: 400 });
  const reader = request.body.getReader(),
    chunks: Uint8Array[] = [];
  let size = 0;
  for (;;) {
    const { value, done } = await reader.read();
    if (done) break;
    size += value.byteLength;
    if (size > 16384) {
      await reader.cancel();
      return new Response(null, { status: 413 });
    }
    chunks.push(value);
  }
  const text = Buffer.concat(chunks).toString("utf8");
  const supplied = request.headers.get("x-vercel-signature") ?? "";
  const expected = createHmac("sha1", secret).update(text).digest("hex");
  if (
    !/^[a-f0-9]{40}$/.test(supplied) ||
    !timingSafeEqual(Buffer.from(supplied), Buffer.from(expected))
  )
    return new Response(null, { status: 401 });
  let event;
  try {
    event = JSON.parse(text);
  } catch {
    return new Response(null, { status: 400 });
  }
  if (
    event.type !== "budget.reached" ||
    event.payload?.budgetId !== budget ||
    event.payload?.teamId !== team ||
    !Number.isFinite(event.payload?.thresholdPercent)
  )
    return new Response(null, { status: 400 });
  const threshold = event.payload.thresholdPercent;
  if (threshold >= 50)
    console.warn(
      threshold >= 100
        ? "TravelCanary budget reached. Preserve suspension."
        : threshold >= 90
          ? "TravelCanary budget at 90%. Investigate usage before recovery."
          : threshold >= 75
            ? "TravelCanary paused at 75% of budget."
            : "TravelCanary reached 50% of budget.",
    );
  if (threshold >= 75)
    await put("worker/spend.json", JSON.stringify({ paused: true }), {
      access: "private",
      token,
      addRandomSuffix: false,
      allowOverwrite: true,
    });
  return new Response(null, { status: 204 });
}
