/** Guarded publication of qualified, immutable v2 output. No credentials are stored here. */
import { deepStrictEqual } from "node:assert";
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
    ![
      "asset,version",
      "asset,summary,version",
      "asset,corrections,version",
      "asset,corrections,summary,version",
    ].includes(Object.keys(p).sort().join(",")) ||
    (p.summary !== undefined && !/^[a-f0-9]{64}$/.test(p.summary)) ||
    (p.corrections !== undefined && !/^[a-f0-9]{64}$/.test(p.corrections)) ||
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
// Bind approval to every substantive candidate field while ignoring generated timestamps
// and derived content-addressed links that can change during reproduction.
export function correctionDigest(study) {
  const volatile = new Set([
    "generatedAt",
    "lastSuccess",
    "retrieved",
    "observed",
    "kit",
    "evidence",
  ]);
  const normalize = (value) =>
    Array.isArray(value)
      ? value.map(normalize)
      : value && typeof value === "object"
        ? Object.fromEntries(
            Object.keys(value)
              .filter((k) => !volatile.has(k))
              .sort()
              .map((k) => [k, normalize(value[k])]),
          )
        : value;
  return hash(JSON.stringify(normalize(study)));
}
function validCorrectionEntry(e) {
  const keys = [
    "edition",
    "explanation",
    "newResult",
    "originalPublishedAt",
    "previous",
    "previousResult",
    "revisedAt",
    "sourceChange",
  ];
  return (
    e &&
    Object.keys(e).sort().join(",") === keys.sort().join(",") &&
    /^[a-f0-9]{64}$/.test(e.previous) &&
    /^[a-f0-9]{64}$/.test(e.edition) &&
    [e.originalPublishedAt, e.revisedAt].every(
      (x) =>
        typeof x === "string" &&
        /^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d(?:\.\d+)?Z$/.test(x) &&
        Number.isFinite(Date.parse(x)),
    ) &&
    [e.explanation, e.sourceChange, e.previousResult, e.newResult].every(
      (x) => typeof x === "string" && x.trim().length > 0 && x.length <= 4000,
    )
  );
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
        [
          "flightStatus",
          "zero",
          "matched",
          "fits",
          "eligibleLate",
          "possibleReturns",
          "missingCauses",
          "directive",
        ].some(
          (key) => Object.hasOwn(prior, key) && prior[key] !== updated[key],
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
  const archives = new Map((next.archives || []).map((a) => [a.month, a]));
  for (const old of previous.archives || []) {
    const current = archives.get(old.month);
    if (
      !current ||
      ["sha256", "url", "origin"].some((key) => old[key] !== current[key])
    )
      throw Error("Historical archive changed: " + old.month);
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
  correction,
  api = { get, put },
}) {
  if (!token) throw Error("Missing public store token");
  const ref = parsePointer(
    await regular(path.join(directory, "latest.json"), 1024),
  );
  if (ref.corrections)
    throw Error("Candidate cannot supply correction history");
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
  if (ref.summary) {
    const body = assets.get(ref.summary + ".json");
    if (!body) throw Error("Missing summary");
    deepStrictEqual(JSON.parse(body), {
      version: "aviation/summary-v1",
      edition: ref.asset,
      study: { ...study, rows: [], flights: [] },
      rowCount: study.rows.length,
      flightCount: study.flights.length,
    });
  }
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
  let previousCorrections = [];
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
    if (oldPointer.corrections) {
      const oldLog = await bytes(
        await api.get(root + "assets/" + oldPointer.corrections + ".json", {
          access: "public",
          token,
          useCache: false,
        }),
        8 * 1024 ** 2,
      );
      if (hash(oldLog) !== oldPointer.corrections)
        throw Error("Correction history digest mismatch");
      const parsed = JSON.parse(oldLog);
      if (
        Object.keys(parsed).sort().join(",") !== "entries,version" ||
        parsed.version !== 1 ||
        !Array.isArray(parsed.entries) ||
        parsed.entries.length > 10000 ||
        parsed.entries.some((e) => !validCorrectionEntry(e))
      )
        throw Error("Invalid correction history");
      previousCorrections = parsed.entries;
      ref.corrections = oldPointer.corrections;
    }
    try {
      checkHistorical(parseStudy(oldData), study);
    } catch (error) {
      if (
        !/^(Historical claim changed|Flight comparison changed|Historical flight changed|New flag on previously checked flight population|Historical archive changed|Featured claim changed)/.test(
          String(error?.message),
        ) ||
        !bootstrap ||
        !correction ||
        correction.previous !== oldPointer.asset ||
        correction.candidateDigest !== correctionDigest(study) ||
        ![
          correction.explanation,
          correction.sourceChange,
          correction.previousResult,
          correction.newResult,
        ].every(
          (x) =>
            typeof x === "string" && x.trim().length > 0 && x.length <= 4000,
        )
      )
        throw error;
      const log = Buffer.from(
        JSON.stringify({
          version: 1,
          entries: [
            ...previousCorrections,
            {
              previous: oldPointer.asset,
              edition: ref.asset,
              originalPublishedAt: parseStudy(oldData).generatedAt,
              revisedAt: new Date().toISOString(),
              explanation: correction.explanation,
              sourceChange: correction.sourceChange,
              previousResult: correction.previousResult,
              newResult: correction.newResult,
            },
          ],
        }),
      );
      if (
        previousCorrections.length >= 10000 ||
        log.length > 8 * 1024 ** 2 ||
        !validCorrectionEntry(JSON.parse(log).entries.at(-1))
      )
        throw Error("Invalid correction history");
      const correctionId = hash(log);
      assets.set(correctionId + ".json", log);
      ref.corrections = correctionId;
    }
  }
  const required = new Set([
    ref.asset + ".json",
    ...(ref.summary ? [ref.summary + ".json"] : []),
    ...(ref.corrections && assets.has(ref.corrections + ".json")
      ? [ref.corrections + ".json"]
      : []),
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
