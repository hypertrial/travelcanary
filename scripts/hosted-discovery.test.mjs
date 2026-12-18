import { test } from "node:test";
import assert from "node:assert/strict";
import { checkDaily } from "./hosted-discovery.mjs";
test("only a complete stable and unpaused comparison advances the check", async () => {
  const asset = "a".repeat(64),
    revision = "b".repeat(40);
  const store = {
    load: async () => ({
      body: JSON.stringify({ version: 1, manifest: asset }),
    }),
  };
  let paused = false,
    writes = 0,
    changed = false,
    reads = 0;
  const control = { load: async () => ({ body: JSON.stringify({ paused }) }) };
  const api = {
    get: async (name) =>
      name.endsWith("source-check.json")
        ? null
        : {
            statusCode: 200,
            blob: { etag: changed && ++reads > 1 ? "new" : "old" },
            stream: new Response(
              JSON.stringify({ version: "aviation/v2", asset }),
            ).body,
          },
    put: async (_, data) => {
      const record = JSON.parse(data);
      assert.equal(record.edition, asset);
      assert.match(record.checkedAt, /^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ$/);
      writes++;
    },
  };
  const check = (ok) =>
    checkDaily({ store, control, revision, api, probe: () => ok });
  assert.equal(await check(false), false);
  paused = true;
  await assert.rejects(check(true), /paused/);
  paused = false;
  changed = true;
  await assert.rejects(check(true), /moved/);
  changed = false;
  assert.equal(await check(true), true);
  assert.equal(writes, 1);
});
test("a failed source check can only publish a sanitized notice against an existing edition", async () => {
  const writes = [],
    asset = "a".repeat(64);
  const api = {
    get: async (name) =>
      name.endsWith("latest.json")
        ? {
            statusCode: 200,
            blob: { etag: "old" },
            stream: new Response(
              JSON.stringify({ version: "aviation/v2", asset }),
            ).body,
          }
        : null,
    put: async (key, data) => writes.push([key, JSON.parse(data)]),
  };
  const control = { load: async () => ({ body: '{"paused":false}' }) };
  const { reportGap } = await import("./hosted-discovery.mjs");
  await reportGap({ control, api, problem: "sensitive error details" });
  assert.equal(writes.length, 1);
  assert.equal(writes[0][0], "aviation/v2/source-gap.json");
  assert.equal(writes[0][1].reason, "incomplete");
  assert.equal(writes[0][1].edition, asset);
});
