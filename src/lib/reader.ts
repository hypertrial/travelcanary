import { createHash } from "node:crypto";
import { constants } from "node:fs";
import { open, realpath } from "node:fs/promises";
import path from "node:path";
import { z } from "zod";
import { PublicationSchema } from "./contract";

export const root = path.resolve(
  process.cwd(),
  process.env.TRAVELCANARY_PUBLIC ??
    (process.env.VERCEL_ENV === "preview" ? "preview-data" : undefined) ??
    path.join(
      process.env.TRAVELCANARY_DATA ?? ".travelcanary/aviation",
      "public",
    ),
  "aviation/v1",
);
const keyPattern = /^[a-f0-9]{64}\.(json|zip)$/;
const pointer = z
  .object({
    version: z.literal("aviation/v1"),
    asset: z.string().regex(/^[a-f0-9]{64}\.json$/),
  })
  .strict();

export async function file(name: string, limit: number, dir: string) {
  const p = path.join(dir, name);
  if ((await realpath(p)) !== p) throw new Error("Unsafe publication path");
  const fd = await open(
    p,
    constants.O_RDONLY | constants.O_NOFOLLOW | constants.O_NONBLOCK,
  );
  try {
    const s = await fd.stat();
    if (!s.isFile() || s.nlink !== 1 || s.size > limit)
      throw new Error("Invalid publication file");
    const data = await fd.readFile();
    if (data.length !== s.size)
      throw new Error("Publication changed during read");
    return data;
  } finally {
    await fd.close();
  }
}

export async function asset(key: string, dir = root) {
  if (!keyPattern.test(key)) throw new Error("Invalid asset key");
  const data = await file(
    "assets/" + key,
    (key.endsWith(".zip") ? 128 : 16) * 1024 ** 2,
    dir,
  );
  if (createHash("sha256").update(data).digest("hex") !== key.slice(0, 64))
    throw new Error("Digest mismatch");
  return data;
}

export async function current(dir = root) {
  const ref = pointer.parse(
    JSON.parse((await file("latest.json", 1024, dir)).toString()),
  );
  return PublicationSchema.parse(
    JSON.parse((await asset(ref.asset, dir)).toString()),
  );
}

export function offline() {
  return Response.json(
    { status: "unavailable" },
    { status: 503, headers: { "Cache-Control": "no-store" } },
  );
}
