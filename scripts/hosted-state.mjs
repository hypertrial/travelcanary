import { createHash, randomUUID } from "node:crypto";
import { get, put, del } from "@vercel/blob";
import { mkdir, readFile, readdir, writeFile, lstat } from "node:fs/promises";
import path from "node:path";

const apiDefault = { get, put, del };
const sha = (b) => createHash("sha256").update(b).digest("hex");
const hex = /^[a-f0-9]{64}$/;
async function read(result, limit) {
  if (!result || result.statusCode !== 200)
    throw Error("Private object unavailable");
  const reader = result.stream.getReader(),
    pieces = [];
  let size = 0;
  for (;;) {
    const { value, done } = await reader.read();
    if (done) break;
    size += value.length;
    if (size > limit) {
      await reader.cancel();
      throw Error("Private object too large");
    }
    pieces.push(value);
  }
  return Buffer.concat(pieces);
}
export function privateStore(token, api = apiDefault) {
  if (!token) throw Error("Missing private token");
  const opts = { access: "private", token },
    restored = new Map();
  async function load(key, limit) {
    const result = await api.get(key, { ...opts, useCache: false });
    return result
      ? { body: await read(result, limit), etag: result.blob.etag }
      : null;
  }
  async function save(key, data, options = {}) {
    return api.put(key, data, { ...opts, addRandomSuffix: false, ...options });
  }
  async function immutable(key, body) {
    try {
      await save(key, body, { allowOverwrite: false });
    } catch (e) {
      const old = await load(key, body.length);
      if (!old || sha(old.body) !== sha(body)) throw e;
    }
  }
  return {
    load,
    save,
    immutable,
    restored,
    release: (key, etag) => api.del(key, { token, ifMatch: etag }),
  };
}
export async function lock(store) {
  const id = randomUUID();
  const result = await store.save(
    "worker/lock.json",
    JSON.stringify({ id, started: new Date().toISOString() }),
    { allowOverwrite: false },
  );
  if (!result.etag) throw Error("Lease has no ETag");
  return { id, etag: result.etag };
}
export async function assertUnpaused(store) {
  const value = await store.load("worker/spend.json", 1024);
  if (!value || JSON.parse(value.body).paused !== false)
    throw Error("Processing paused or spend state unavailable");
}
export async function restore(store, dir, { bootstrap = false } = {}) {
  const current = await store.load("worker/state.json", 2048);
  if (!current) {
    if (bootstrap) return null;
    throw Error("Missing private state");
  }
  const p = JSON.parse(current.body);
  if (p.version !== 1 || !hex.test(p.manifest))
    throw Error("Invalid state pointer");
  const manifest = await store.load(
    "worker/manifests/" + p.manifest,
    2 * 1024 * 1024,
  );
  if (!manifest || sha(manifest.body) !== p.manifest)
    throw Error("Private manifest mismatch");
  const data = JSON.parse(manifest.body);
  if (
    data.version !== 1 ||
    !hex.test(data.database) ||
    !Array.isArray(data.originals) ||
    data.originals.length > 10000 ||
    data.originals.some((x) => !hex.test(x))
  )
    throw Error("Invalid private manifest");
  await mkdir(path.join(dir, "private", "originals"), {
    recursive: true,
    mode: 0o700,
  });
  let total = 0;
  for (const [name, target, limit] of [
    [data.database, "state.sqlite3", 1024 ** 3],
    ...data.originals.map((s) => [s, "originals/" + s, 150_000_000]),
  ]) {
    const obj = await store.load("worker/objects/" + name, limit);
    if (!obj || sha(obj.body) !== name)
      throw Error("Private object digest mismatch");
    total += obj.body.length;
    if (total > 20 * 1024 ** 3) throw Error("Private state exceeds limit");
    const destination = path.join(dir, "private", target);
    await writeFile(destination, obj.body, { mode: 0o600, flag: "wx" });
    if (target.startsWith("originals/")) {
      const info = await lstat(destination);
      store.restored.set(name, {
        size: info.size,
        mtimeMs: info.mtimeMs,
        ctimeMs: info.ctimeMs,
      });
    }
  }
  return current.etag;
}
export async function persist(store, dir, etag) {
  const base = path.join(dir, "private"),
    db = await readFile(path.join(base, "state.sqlite3"));
  if (db.length > 1024 ** 3) throw Error("Database too large");
  const database = sha(db);
  await store.immutable("worker/objects/" + database, db);
  const originals = [];
  let total = db.length;
  for (const name of (await readdir(path.join(base, "originals"))).sort()) {
    if (!hex.test(name)) throw Error("Invalid original name");
    const file = path.join(base, "originals", name),
      stat = await lstat(file);
    if (
      !stat.isFile() ||
      stat.isSymbolicLink() ||
      stat.nlink !== 1 ||
      stat.size > 150_000_000
    )
      throw Error("Unsafe original");
    total += stat.size;
    if (total > 20 * 1024 ** 3) throw Error("Private state exceeds limit");
    const old = store.restored.get(name);
    if (
      !old ||
      old.size !== stat.size ||
      old.mtimeMs !== stat.mtimeMs ||
      old.ctimeMs !== stat.ctimeMs
    ) {
      const body = await readFile(file);
      if (sha(body) !== name) throw Error("Original digest mismatch");
      await store.immutable("worker/objects/" + name, body);
    }
    originals.push(name);
  }
  const manifest = Buffer.from(
      JSON.stringify({ version: 1, database, originals }),
    ),
    digest = sha(manifest);
  await store.immutable("worker/manifests/" + digest, manifest);
  await store.save(
    "worker/state.json",
    JSON.stringify({ version: 1, manifest: digest }),
    { allowOverwrite: Boolean(etag), ...(etag ? { ifMatch: etag } : {}) },
  );
}
