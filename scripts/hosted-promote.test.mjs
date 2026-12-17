import { test } from "node:test";
import assert from "node:assert/strict";
import { mkdtemp, mkdir, writeFile } from "node:fs/promises";
import { tmpdir } from "node:os";
import path from "node:path";
import { createHash } from "node:crypto";
import { checkHistorical, promote } from "./hosted-promote.mjs";

const digest = (data) => createHash("sha256").update(data).digest("hex");
const makeStudy = () => ({
  version: "aviation/v2",
  mode: "official",
  rows: [],
  flights: [],
  revisions: [],
  feature: null,
  coverage: Array.from({ length: 36 }, (_, i) => ({
    month: String(i),
    report: "available",
    flights: i < 12 ? "available" : "missing",
  })),
});
test("historical changes require review", () => {
  const a = makeStudy(),
    b = makeStudy();
  a.rows = [{ month: "2026-06", carrier: "WN", scheduled: 12 }];
  b.rows = [{ month: "2026-06", carrier: "WN", scheduled: 13 }];
  assert.throws(() => checkHistorical(a, b), /Historical claim changed/);
  assert.throws(
    () => checkHistorical(a, makeStudy()),
    /Historical claim changed/,
  );
});
test("bootstrap and digest checks guard pointer writes", async () => {
  const dir = await mkdtemp(path.join(tmpdir(), "canary-promotion-"));
  await mkdir(path.join(dir, "assets"));
  const kit = Buffer.from("kit");
  const kitName = digest(kit) + ".zip";
  const study = makeStudy();
  study.kit = "/api/aviation/v2/assets/" + kitName;
  const body = Buffer.from(JSON.stringify(study));
  const name = digest(body) + ".json";
  await writeFile(path.join(dir, "assets", kitName), kit);
  await writeFile(path.join(dir, "assets", name), body);
  await writeFile(
    path.join(dir, "latest.json"),
    JSON.stringify({ version: "aviation/v2", asset: name.slice(0, 64) }),
  );
  const stray = Buffer.from("old synthetic artifact");
  await writeFile(path.join(dir, "assets", digest(stray) + ".json"), stray);
  const writes = [];
  const api = { get: async () => null, put: async (...a) => writes.push(a) };
  await assert.rejects(
    promote({ directory: dir, token: "x", api }),
    /Bootstrap/,
  );
  assert.equal(writes.length, 0);
  await promote({ directory: dir, token: "x", bootstrap: true, api });
  assert.equal(writes.at(-1)[0], "aviation/v2/latest.json");
  assert.equal(
    writes.some((w) => w[0].endsWith(digest(stray) + ".json")),
    false,
  );
  await writeFile(path.join(dir, "assets", kitName), "altered");
  await assert.rejects(
    promote({ directory: dir, token: "x", bootstrap: true, api }),
    /digest mismatch/,
  );
});
test("routine update uses the previously observed pointer ETag", async () => {
  const dir = await mkdtemp(path.join(tmpdir(), "canary-cas-"));
  await mkdir(path.join(dir, "assets"));
  const kit = Buffer.from("kit");
  const kitName = digest(kit) + ".zip";
  const study = makeStudy();
  study.kit = "/api/aviation/v2/assets/" + kitName;
  const body = Buffer.from(JSON.stringify(study));
  const id = digest(body);
  const pointer = Buffer.from(
    JSON.stringify({ version: "aviation/v2", asset: id }),
  );
  await writeFile(path.join(dir, "assets", kitName), kit);
  await writeFile(path.join(dir, "assets", id + ".json"), body);
  await writeFile(path.join(dir, "latest.json"), pointer);
  const result = (data, etag) => ({
    statusCode: 200,
    stream: new ReadableStream({
      start(c) {
        c.enqueue(data);
        c.close();
      },
    }),
    blob: { etag },
  });
  const writes = [];
  const api = {
    get: async (key) =>
      key.endsWith("latest.json")
        ? result(pointer, "previous-etag")
        : key.endsWith(id + ".json")
          ? result(body, "manifest-etag")
          : null,
    put: async (...args) => writes.push(args),
  };
  await promote({ directory: dir, token: "x", api });
  assert.equal(writes.at(-1)[2].ifMatch, "previous-etag");
  writes.length = 0;
  for (const bootstrap of [true, false]) {
    for (const etag of [undefined, "", " ", "*"]) {
      await assert.rejects(
        promote({
          directory: dir,
          token: "x",
          bootstrap,
          api: { ...api, get: async () => result(pointer, etag) },
        }),
        /ETag/,
      );
    }
  }
  assert.equal(writes.length, 0);
});
test("changes to cited ranks and individual flights need review, new populations do not", () => {
  const old = makeStudy();
  old.rows = [
    {
      month: "2026-06",
      carrier: "UNITED",
      code: "UA",
      flightStatus: "UNAVAILABLE",
      cancellationRank: 3,
    },
  ];
  const checked = structuredClone(old);
  checked.rows[0].flightStatus = "UNKNOWN";
  checked.flights = [
    { date: "2026-06-01", recordId: "id", carrier: "UA", arrivalDelay: "45" },
  ];
  assert.doesNotThrow(() => checkHistorical(old, checked));
  const changed = structuredClone(checked);
  changed.flights[0].arrivalDelay = "40";
  assert.throws(() => checkHistorical(checked, changed), /Historical flight/);
  changed.rows[0].cancellationRank = 4;
  assert.throws(() => checkHistorical(checked, changed), /Historical claim/);
});
