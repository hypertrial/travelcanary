/** Guarded publication of qualified, immutable v2 output. No credentials are stored here. */
import { createHash } from "node:crypto";
import { readFile, readdir, lstat } from "node:fs/promises";
import path from "node:path";
import { pathToFileURL } from "node:url";
import { get, put } from "@vercel/blob";

const hash = (value) => createHash("sha256").update(value).digest("hex");
const key = /^[a-f0-9]{64}\.(?:json|zip)$/;
const root = "aviation/v2/";
async function bytes(result, limit) {
  if (!result || result.statusCode !== 200 || !result.stream)
    throw Error("Blob unavailable");
  const reader = result.stream.getReader(),
    chunks = [];
  let size = 0;
  for (;;) {
    const { value, done } = await reader.read();
    if (done) break;
    size += value.length;
    if (size > limit) {
      await reader.cancel();
      throw Error("Blob exceeds limit");
    }
    chunks.push(value);
  }
  return Buffer.concat(chunks);
}
function parsePointer(data) {
  const p = JSON.parse(data);
  if (
    Object.keys(p).sort().join(",") !== "asset,version" ||
    p.version !== "aviation/v2" ||
    !/^[a-f0-9]{64}$/.test(p.asset)
  )
    throw Error("Invalid pointer");
  return p;
}
function parseStudy(data) {
  const p = JSON.parse(data);
  if (
    p.version !== "aviation/v2" ||
    p.mode !== "official" ||
    !Array.isArray(p.rows) ||
    !Array.isArray(p.coverage) ||
    !Array.isArray(p.flights) ||
    !Array.isArray(p.revisions)
  )
    throw Error("Only official v2 publications may be promoted");
  if (
    p.rows.some((r) => r.source !== "report") ||
    p.coverage.filter((c) => c.report === "available").length < 36 ||
    p.coverage.filter(
      (c) => c.report === "available" && c.flights === "available",
    ).length < 12
  )
    throw Error("Insufficient official source coverage");
  return p;
}
function reportClaim(row) {
  return JSON.stringify([
    row.scheduled,
    row.on_time,
    row.cancelled,
    row.diverted,
    row.causes,
    row.causePcts,
    row.checks,
    row.onTimeRank,
    row.cancellationRank,
    row.reliability,
    row.sha256,
  ]);
}
export function checkHistorical(previous, next) {
  const id = (row) => row.month + "/" + row.carrier;
  const rows = new Map(next.rows.map((row) => [id(row), row]));
  const covered = new Set();
  for (const prior of previous.rows) {
    const updated = rows.get(id(prior));
    if (!updated || reportClaim(prior) !== reportClaim(updated))
      throw Error("Historical claim changed: " + id(prior));
    if (prior.flightStatus && prior.flightStatus !== "UNAVAILABLE") {
      covered.add(prior.month + "/" + prior.code);
      if (
        ["flightStatus", "zero", "matched", "fits"].some(
          (key) => prior[key] !== updated[key],
        )
      )
        throw Error("Flight comparison changed: " + id(prior));
    }
  }
  const flags = new Map(
    next.flights.map((f) => [f.recordId, JSON.stringify(f)]),
  );
  for (const old of previous.flights) {
    if (flags.get(old.recordId) !== JSON.stringify(old))
      throw Error("Historical flight changed");
    flags.delete(old.recordId);
  }
  for (const f of next.flights) {
    if (
      flags.has(f.recordId) &&
      covered.has(f.date.slice(0, 7) + "/" + f.carrier)
    )
      throw Error("New flag on previously checked flight population");
  }
  if (JSON.stringify(previous.feature) !== JSON.stringify(next.feature))
    throw Error("Featured claim changed");
}
async function regular(file, limit) {
  const st = await lstat(file);
  if (!st.isFile() || st.isSymbolicLink() || st.nlink !== 1 || st.size > limit)
    throw Error("Unsafe publication asset");
  return readFile(file);
}
export async function promote({
  directory,
  token,
  bootstrap = false,
  api = { get, put },
}) {
  if (!token) throw Error("Missing public store token");
  const ref = parsePointer(
    await regular(path.join(directory, "latest.json"), 1024),
  );
  const names = await readdir(path.join(directory, "assets"));
  const assets = new Map();
  for (const name of names) {
    if (!key.test(name)) throw Error("Invalid asset name");
    const body = await regular(
      path.join(directory, "assets", name),
      (name.endsWith(".zip") ? 128 : 16) * 1024 ** 2,
    );
    if (hash(body) !== name.slice(0, 64)) throw Error("Asset digest mismatch");
    assets.set(name, body);
  }
  const manifest = assets.get(ref.asset + ".json");
  if (!manifest) throw Error("Missing manifest");
  const study = parseStudy(manifest);
  for (const link of [study.kit, ...study.rows.map((r) => r.evidence)]) {
    if (
      typeof link !== "string" ||
      !link.startsWith("/api/aviation/v2/assets/") ||
      !assets.has(link.split("/").at(-1))
    )
      throw Error("Missing linked asset");
  }
  const options = { access: "public", token, addRandomSuffix: false };
  const current = await api.get(root + "latest.json", {
    access: "public",
    token,
    useCache: false,
  });
  if (!current && !bootstrap)
    throw Error("Bootstrap requires separate approval");
  const etag = current?.blob?.etag;
  if (current) {
    if (typeof etag !== "string" || !etag.trim() || etag.trim() === "*")
      throw Error("Missing or invalid publication ETag");
    const oldPointer = parsePointer(await bytes(current, 1024));
    const oldData = await bytes(
      await api.get(root + "assets/" + oldPointer.asset + ".json", {
        access: "public",
        token,
        useCache: false,
      }),
      16 * 1024 ** 2,
    );
    if (hash(oldData) !== oldPointer.asset)
      throw Error("Existing manifest digest mismatch");
    if (!bootstrap) checkHistorical(parseStudy(oldData), study);
  }
  const required = new Set([
    ref.asset + ".json",
    study.kit.split("/").at(-1),
    ...study.rows.map((r) => r.evidence.split("/").at(-1)),
  ]);
  for (const [name, body] of assets) {
    if (!required.has(name)) continue;
    const prior = await api.get(root + "assets/" + name, {
      access: "public",
      token,
      useCache: false,
    });
    if (prior) {
      if (hash(await bytes(prior, body.length)) !== name.slice(0, 64))
        throw Error("Existing public asset is corrupt");
      continue;
    }
    try {
      await api.put(root + "assets/" + name, body, {
        ...options,
        allowOverwrite: false,
      });
    } catch (error) {
      const existing = await api.get(root + "assets/" + name, {
        access: "public",
        token,
        useCache: false,
      });
      if (
        !existing ||
        hash(await bytes(existing, body.length)) !== name.slice(0, 64)
      )
        throw error;
    }
  }
  const pointer = Buffer.from(JSON.stringify(ref));
  await api.put(root + "latest.json", pointer, {
    ...options,
    allowOverwrite: Boolean(current),
    ...(current ? { ifMatch: etag } : {}),
    cacheControlMaxAge: 60,
  });
  return ref.asset;
}
if (
  process.argv[1] &&
  import.meta.url === pathToFileURL(path.resolve(process.argv[1])).href
) {
  console.error(
    "Promotion is disabled until private state persistence and spend controls are configured.",
  );
  process.exitCode = 1;
}
