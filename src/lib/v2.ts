import { createHash } from "node:crypto";
import path from "node:path";
import { z } from "zod";
import { coverage, row } from "./contract";
import { asset, file, root } from "./reader";

const hash = z.string().regex(/^[a-f0-9]{64}$/);
const count = z.number().int().nonnegative().safe();
const field = z.string().max(32);
const code = z.string().regex(/^[A-Z0-9]{2}$/);
const month = z.string().regex(/^20\d\d-(0[1-9]|1[0-2])$/);
const link = z
  .string()
  .regex(/^\/api\/aviation\/v2\/assets\/[a-f0-9]{64}\.json$/);
const flight = z
  .strictObject({
    recordId: hash,
    csvRow: count,
    date: z.iso.date(),
    carrier: code,
    flight: z.string().regex(/^\d{0,6}$/),
    origin: z.string().regex(/^[A-Z]{3}$/),
    destination: z.string().regex(/^[A-Z]{3}$/),
    scheduledDeparture: field,
    arrivalDelay: field,
    causeMinutes: z.strictObject({
      CarrierDelay: field,
      WeatherDelay: field,
      NASDelay: field,
      SecurityDelay: field,
      LateAircraftDelay: field,
    }),
    divAirportLandings: field.nullable(),
    sourceFields: z.strictObject({
      ArrTime: field,
      WheelsOn: field,
      Div1Airport: field,
      Div1WheelsOn: field,
      Div1WheelsOff: field,
    }),
    issues: z
      .array(z.string().regex(/^[a-z0-9_]{1,80}$/))
      .min(1)
      .max(16),
    url: z
      .string()
      .regex(/^https:\/\/(?:www\.)?(?:transtats\.)?bts\.gov\/[\w./%()+~-]+$/)
      .or(z.literal("")),
    sha256: hash,
  })
  .refine(
    (f) => (f.flight === "") === f.issues.includes("flight_number_missing"),
  );
const monthly = z
  .strictObject({
    ...row.shape,
    code,
    evidence: link,
    source: z.enum(["report", "baseline", "extract", "synthetic"]),
    zero: count.nullable(),
    matched: z.boolean(),
    fits: count.nullable(),
    cancellationRank: count.nullable(),
    onTimeRank: count.nullable(),
  })
  .refine(
    (r) =>
      r.impliedLate === r.scheduled - r.on_time - r.cancelled - r.diverted &&
      r.causeSum === r.causes.reduce((x, y) => x + y, 0) &&
      r.gap === r.impliedLate - r.causeSum &&
      (r.matched
        ? r.zero !== null && r.fits !== null && r.fits <= r.causes.length
        : r.zero === null && r.fits === null),
  );
const feature = z.strictObject({
  flight,
  zero: count,
  late: count,
  minutes: count,
  median: z.number().nonnegative(),
  peerLate: count,
  peerZero: count,
  peerMissing: count,
  gap: z.number().int(),
  fits: count,
  months: count,
  scenario: z
    .strictObject({
      cancelled: count,
      scheduled: count.positive(),
      rivalCancelled: count,
      rivalScheduled: count.positive(),
      affected: count,
      threshold: count,
      rank: count,
      rivalRank: count,
    })
    .nullable(),
});
const schema = z.strictObject({
  version: z.literal("aviation/v2"),
  generatedAt: z.iso.datetime(),
  revision: z.string().max(80),
  mode: z.enum(["official", "research", "demo"]),
  lastSuccess: z.iso.datetime().nullable(),
  coverage: z.array(coverage).max(120),
  kit: z.string().regex(/^\/api\/aviation\/v2\/assets\/[a-f0-9]{64}\.zip$/),
  revisions: z
    .array(
      z.strictObject({
        month,
        kind: z.enum(["report", "flights"]),
        sha256: hash,
        observed: z.iso.datetime(),
      }),
    )
    .max(5000),
  feature: feature.nullable(),
  rows: z.array(monthly).max(8192),
  flights: z.array(flight).max(100000),
});
export type Study = z.infer<typeof schema> & { edition: string };
export type MonthRow = z.infer<typeof monthly>;
export type Flagged = z.infer<typeof flight>;
export type Feature = z.infer<typeof feature>;
const directory = path.join(root, "../v2");
const pointer = z.strictObject({
  version: z.literal("aviation/v2"),
  asset: hash,
});
export function blobOrigin() {
  const url = process.env.TRAVELCANARY_BLOB_ORIGIN;
  if (
    url &&
    !/^https:\/\/[a-z0-9-]+\.public\.blob\.vercel-storage\.com$/i.test(url)
  )
    throw Error("Invalid public origin");
  return url;
}
async function fetchBytes(origin: string, key: string, limit: number) {
  const response = await fetch(origin + "/aviation/v2/" + key, {
    cache: "no-store",
    redirect: "error",
    signal: AbortSignal.timeout(12000),
  });
  if (
    !response.ok ||
    !response.body ||
    Number(response.headers.get("content-length")) > limit
  )
    throw Error("Publication unavailable");
  const reader = response.body.getReader();
  const chunks: Uint8Array[] = [];
  let total = 0;
  for (;;) {
    const { done, value } = await reader.read();
    if (done) break;
    total += value.byteLength;
    if (total > limit) {
      await reader.cancel();
      throw Error("Publication too large");
    }
    chunks.push(value);
  }
  return Buffer.concat(chunks);
}
// Limit memory to one immutable JSON asset per process. The origin is part of
// the key so preview and production stores cannot share cached contents.
let cachedJson: { origin: string; key: string; bytes: Buffer } | undefined;
export async function readAsset(key: string, dir = directory) {
  if (!/^[a-f0-9]{64}\.(json|zip)$/.test(key)) throw Error("Invalid asset key");
  const origin = blobOrigin();
  if (!origin) return asset(key, dir);
  if (key.endsWith(".json") && cachedJson?.origin === origin && cachedJson.key === key)
    return Buffer.from(cachedJson.bytes);
  const bytes = await fetchBytes(
    origin,
    "assets/" + key,
    (key.endsWith(".zip") ? 128 : 16) * 1024 ** 2,
  );
  if (createHash("sha256").update(bytes).digest("hex") !== key.slice(0, 64))
    throw Error("Digest mismatch");
  if (key.endsWith(".json")) cachedJson = { origin, key, bytes: Buffer.from(bytes) };
  return bytes;
}
export async function readV2(
  edition?: string,
  dir = directory,
): Promise<Study | null> {
  if (edition === undefined) {
    const origin = blobOrigin();
    try {
      const bytes = origin
        ? await fetchBytes(origin, "latest.json", 1024)
        : await file("latest.json", 1024, dir);
      edition = pointer.parse(JSON.parse(bytes.toString())).asset;
    } catch (error) {
      if (!origin && (error as NodeJS.ErrnoException).code === "ENOENT")
        return null;
      throw error;
    }
  }
  const id = hash.parse(edition);
  const data = schema.parse(
    JSON.parse((await readAsset(id + ".json", dir)).toString()),
  );
  const populations = new Set(data.rows.map((r) => r.month + r.code));
  if (
    data.flights.some(
      (f) => !populations.has(f.date.slice(0, 7) + f.carrier),
    ) ||
    (data.mode === "demo"
      ? data.rows.some((r) => r.source !== "synthetic")
      : data.rows.some((r) => r.source === "synthetic")) ||
    new Set(data.rows.map((r) => r.month + r.code)).size !== data.rows.length ||
    new Set(data.flights.map((f) => f.recordId)).size !== data.flights.length ||
    new Set(data.coverage.map((c) => c.month)).size !== data.coverage.length ||
    data.rows.some(
      (r) =>
        !data.coverage.some(
          (c) =>
            c.month === r.month &&
            c.report === (r.source === "report" ? "available" : "baseline"),
        ),
    ) ||
    (data.mode === "official" &&
      data.rows.some((r) => r.source !== "report")) ||
    (data.feature &&
      !data.flights.some(
        (f) => JSON.stringify(f) === JSON.stringify(data.feature?.flight),
      ))
  )
    throw Error("Inconsistent study");
  return { ...data, edition: id };
}

export async function lastDiscovery(study: Study) {
  const origin = blobOrigin();
  if (!origin || study.mode !== "official") return null;
  try {
    const b = await fetchBytes(origin, "source-check.json", 2048);
    const record = z.strictObject({ version: z.literal(1), edition: hash,
      revision: z.string().regex(/^[0-9a-f]{40}$/), checkedAt: z.iso.datetime() }).parse(JSON.parse(b.toString()));
    if (record.edition === study.edition && record.revision === study.revision &&
        Date.parse(record.checkedAt) <= Date.now() &&
        Date.parse(record.checkedAt) >= Date.parse(study.generatedAt)) return record.checkedAt;
  } catch { /* Older publications have no separate source check. */ }
  return null;
}
