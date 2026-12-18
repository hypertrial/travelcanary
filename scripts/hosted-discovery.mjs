import { get, put } from "@vercel/blob";
import { assertUnpaused } from "./hosted-state.mjs";

const key = "aviation/v2/source-check.json";
const sha = /^[a-f0-9]{64}$/;
async function read(api, token, name) {
  const item = await api.get(name, {
    access: "public",
    token,
    useCache: false,
  });
  if (!item) return null;
  if (
    item.statusCode !== 200 ||
    !item.blob.etag?.trim() ||
    item.blob.etag.trim() === "*"
  )
    throw Error("Invalid publication metadata");
  const bytes = await new Response(item.stream).arrayBuffer();
  if (bytes.byteLength > 2048) throw Error("Invalid publication size");
  return { ...JSON.parse(Buffer.from(bytes)), etag: item.blob.etag };
}

async function stateKey(store, edition, revision) {
  const obj = await store.load("worker/state.json", 2048);
  const state = JSON.parse(obj.body);
  if (state.version !== 1 || !sha.test(state.manifest) || !sha.test(edition))
    throw Error("Invalid state");
  return "worker/discovery/" + revision + "/" + edition + "/" + state.manifest;
}
export async function remember(store, edition, revision, inventory) {
  if (!inventory) return;
  await store.immutable(
    await stateKey(store, edition, revision),
    Buffer.from(inventory),
  );
}

export async function checkDaily({
  store,
  control,
  token,
  revision,
  probe,
  api = { get, put },
}) {
  const pointer = () => read(api, token, "aviation/v2/latest.json");
  const before = await pointer();
  if (before?.version !== "aviation/v2" || !sha.test(before.asset))
    return false;
  const baseline = await stateKey(store, before.asset, revision);
  const source = await store.load(baseline, 256 * 1024);
  if (!source || !probe(source.body)) return false;
  const old = await read(api, token, key);
  const current = await pointer();
  if (
    current?.etag !== before.etag ||
    current.asset !== before.asset ||
    baseline !== (await stateKey(store, before.asset, revision))
  )
    throw Error("Publication moved during discovery");
  await assertUnpaused(control);
  const record = {
    version: 1,
    edition: before.asset,
    revision,
    checkedAt: new Date().toISOString().replace(/\.\d{3}Z$/, "Z"),
  };
  await api.put(key, JSON.stringify(record), {
    token,
    access: "public",
    addRandomSuffix: false,
    allowOverwrite: Boolean(old),
    ...(old ? { ifMatch: old.etag } : {}),
    cacheControlMaxAge: 60,
  });
  return true;
}

// This status is independent of the evidence pointer. Never publish logs or URLs.
export async function reportGap({
  control,
  token,
  problem,
  api = { get, put },
}) {
  const reference = await read(api, token, "aviation/v2/latest.json");
  if (reference?.version !== "aviation/v2" || !sha.test(reference.asset))
    return;
  const key = "aviation/v2/source-gap.json";
  const old = await read(api, token, key);
  await assertUnpaused(control);
  const record = {
    version: 1,
    edition: reference.asset,
    failedAt: new Date().toISOString(),
    reason: ["dot-denied", "bts-unavailable", "unsupported"].includes(problem)
      ? problem
      : "incomplete",
  };
  await api.put(key, JSON.stringify(record), {
    token,
    access: "public",
    addRandomSuffix: false,
    allowOverwrite: !!old,
    ...(old ? { ifMatch: old.etag } : {}),
    cacheControlMaxAge: 60,
  });
}
