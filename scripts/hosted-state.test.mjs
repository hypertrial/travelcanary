import { test } from "node:test";
import assert from "node:assert/strict";
import { mkdtemp, mkdir, writeFile, readFile } from "node:fs/promises";
import { tmpdir } from "node:os";
import { createHash } from "node:crypto";
import path from "node:path";
import {
  privateStore,
  lock,
  persist,
  restore,
  assertUnpaused,
} from "./hosted-state.mjs";
function mock() {
  const objects = new Map();
  let generation = 0;
  return {
    objects,
    async get(k) {
      const v = objects.get(k);
      return v
        ? {
            statusCode: 200,
            blob: { etag: v.etag },
            stream: new ReadableStream({
              start(c) {
                c.enqueue(v.body);
                c.close();
              },
            }),
          }
        : null;
    },
    async put(k, data, options) {
      const old = objects.get(k);
      if (
        old &&
        (!options.allowOverwrite ||
          (options.ifMatch && options.ifMatch !== old.etag))
      )
        throw Error("precondition");
      const body = Buffer.from(data);
      const etag = String(++generation);
      objects.set(k, { body, etag });
      return { etag };
    },
    async del(k, options) {
      if (objects.get(k)?.etag !== options.ifMatch) throw Error("precondition");
      objects.delete(k);
    },
  };
}
test("private snapshot survives restore and enforces lease and pause", async () => {
  const api = mock(),
    store = privateStore("private", api),
    dir = await mkdtemp(path.join(tmpdir(), "canary-state-"));
  await assert.rejects(assertUnpaused(store), /paused/);
  await store.save("worker/spend.json", JSON.stringify({ paused: false }));
  await assertUnpaused(store);
  const lease = await lock(store);
  await assert.rejects(lock(store), /precondition/);
  await mkdir(path.join(dir, "private/originals"), { recursive: true });
  const original = Buffer.from("official source"),
    name = createHash("sha256").update(original).digest("hex");
  await writeFile(path.join(dir, "private/originals", name), original);
  await writeFile(path.join(dir, "private/state.sqlite3"), "database");
  await persist(store, dir, null);
  const dest = await mkdtemp(path.join(tmpdir(), "canary-restore-"));
  const etag = await restore(store, dest);
  assert.ok(etag);
  assert.equal(
    (await readFile(path.join(dest, "private/originals", name))).toString(),
    "official source",
  );
  assert.equal(
    (await readFile(path.join(dest, "private/state.sqlite3"))).toString(),
    "database",
  );
  const priorOriginal = api.objects.get("worker/objects/" + name).etag;
  await persist(store, dest, etag);
  assert.equal(api.objects.get("worker/objects/" + name).etag, priorOriginal);
  await store.release("worker/lock.json", lease.etag);
  await lock(store);
});
