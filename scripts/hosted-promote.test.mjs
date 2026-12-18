import { test } from "node:test";
import assert from "node:assert/strict";
import { mkdtemp, mkdir, writeFile } from "node:fs/promises";
import { tmpdir } from "node:os";
import path from "node:path";
import { createHash } from "node:crypto";
import {
  checkHistorical,
  correctionDigest,
  promote,
} from "./hosted-promote.mjs";

const digest = (data) => createHash("sha256").update(data).digest("hex");
const makeStudy = () => ({
  version: "aviation/v2",
  mode: "official",
  generatedAt: "2026-01-01T00:00:00Z",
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

test("changes to published rate populations require review", () => {
  const previous = {
    rows: [
      {
        month: "2026-06",
        carrier: "SOUTHWEST",
        code: "WN",
        flightStatus: "SAT",
        zero: 1,
        matched: true,
        fits: 5,
        eligibleLate: 10,
        possibleReturns: 1,
        missingCauses: 0,
        directive: 40,
      },
    ],
    flights: [],
    feature: null,
  };
  const next = structuredClone(previous);
  next.rows[0].eligibleLate = 11;
  assert.throws(
    () => checkHistorical(previous, next),
    /Flight comparison changed/,
  );
});

test("promotion rejects a summary that differs from its edition", async () => {
  const dir = await mkdtemp(path.join(tmpdir(), "canary-summary-"));
  await mkdir(path.join(dir, "assets"));
  const kit = Buffer.from("kit"),
    kitName = digest(kit) + ".zip";
  const study = makeStudy();
  study.kit = "/api/aviation/v2/assets/" + kitName;
  const body = Buffer.from(JSON.stringify(study)),
    id = digest(body);
  const summary = Buffer.from(
    JSON.stringify({
      version: "aviation/summary-v1",
      edition: id,
      study,
      rowCount: 99,
      flightCount: 0,
    }),
  );
  const summaryId = digest(summary);
  await writeFile(path.join(dir, "assets", kitName), kit);
  await writeFile(path.join(dir, "assets", id + ".json"), body);
  await writeFile(path.join(dir, "assets", summaryId + ".json"), summary);
  await writeFile(
    path.join(dir, "latest.json"),
    JSON.stringify({ version: "aviation/v2", asset: id, summary: summaryId }),
  );
  const writes = [];
  await assert.rejects(
    promote({
      directory: dir,
      token: "x",
      bootstrap: true,
      api: { get: async () => null, put: async (...args) => writes.push(args) },
    }),
  );
  assert.equal(writes.length, 0);
});

test("reviewed corrections bind to the prior edition and survive a later refresh", async () => {
  const dir = await mkdtemp(path.join(tmpdir(), "canary-correction-"));
  await mkdir(path.join(dir, "assets"));
  const kit = Buffer.from("kit"),
    kitName = digest(kit) + ".zip";
  const previous = makeStudy();
  previous.kit = "/api/aviation/v2/assets/" + kitName;
  previous.feature = { value: 12 };
  const current = structuredClone(previous);
  current.feature.value = 13;
  const previousBody = Buffer.from(JSON.stringify(previous)),
    oldId = digest(previousBody);
  const currentBody = Buffer.from(JSON.stringify(current)),
    newId = digest(currentBody);
  const oldPointer = Buffer.from(
    JSON.stringify({ version: "aviation/v2", asset: oldId }),
  );
  await writeFile(path.join(dir, "assets", kitName), kit);
  await writeFile(path.join(dir, "assets", newId + ".json"), currentBody);
  await writeFile(
    path.join(dir, "latest.json"),
    JSON.stringify({ version: "aviation/v2", asset: newId }),
  );
  const objects = new Map([
    ["aviation/v2/latest.json", oldPointer],
    ["aviation/v2/assets/" + oldId + ".json", previousBody],
  ]);
  const writes = [];
  const api = {
    get: async (key) => {
      const b = objects.get(key);
      return b
        ? {
            statusCode: 200,
            stream: new Response(b).body,
            blob: { etag: "etag" },
          }
        : null;
    },
    put: async (key, body) => {
      writes.push(key);
      objects.set(key, Buffer.from(body));
    },
  };
  const correction = {
    previous: oldId,
    candidateDigest: correctionDigest(current),
    explanation: "Reviewed",
    sourceChange: "New source",
    previousResult: "12",
    newResult: "13",
  };
  await assert.rejects(
    promote({
      directory: dir,
      token: "x",
      bootstrap: true,
      api,
      correction: { ...correction, previous: "a".repeat(64) },
    }),
    /Featured claim changed/,
  );
  assert.equal(writes.length, 0);
  await assert.rejects(
    promote({
      directory: dir,
      token: "x",
      bootstrap: true,
      api,
      correction: {
        ...correction,
        candidateDigest: correctionDigest({
          ...current,
          feature: { value: 14 },
        }),
      },
    }),
    /Featured claim changed/,
  );
  assert.equal(writes.length, 0);
  await promote({
    directory: dir,
    token: "x",
    bootstrap: true,
    api,
    correction,
  });
  const pointer = JSON.parse(objects.get("aviation/v2/latest.json"));
  const log = JSON.parse(
    objects.get("aviation/v2/assets/" + pointer.corrections + ".json"),
  );
  assert.equal(log.entries[0].previous, oldId);
  assert.equal(log.entries[0].edition, newId);
  await promote({ directory: dir, token: "x", api });
  assert.equal(
    JSON.parse(objects.get("aviation/v2/latest.json")).corrections,
    pointer.corrections,
  );
});

test("correction approval binds all substantive claims, including archives", () => {
  const old = makeStudy();
  old.archives = [
    {
      month: "2026-06",
      sha256: "a".repeat(64),
      url: "https://example.org/a",
      origin: "manual",
      retrieved: "2026-01-01T00:00:00Z",
    },
  ];
  const next = structuredClone(old);
  next.archives[0].sha256 = "b".repeat(64);
  assert.throws(() => checkHistorical(old, next), /Historical archive changed/);
  const approved = correctionDigest(next);
  next.generatedAt = "2026-12-01T00:00:00Z";
  next.archives[0].retrieved = "2026-12-01T00:00:00Z";
  assert.equal(correctionDigest(next), approved);
  next.feature = { additionalClaim: true };
  assert.notEqual(correctionDigest(next), approved);
});

test("candidate pointer cannot inject correction history", async () => {
  const dir = await mkdtemp(path.join(tmpdir(), "canary-inject-"));
  await writeFile(
    path.join(dir, "latest.json"),
    JSON.stringify({
      version: "aviation/v2",
      asset: "a".repeat(64),
      corrections: "b".repeat(64),
    }),
  );
  await assert.rejects(
    promote({
      directory: dir,
      token: "x",
      bootstrap: true,
      api: {
        get: async () => null,
        put: async () => {
          throw Error("unexpected write");
        },
      },
    }),
    /Candidate cannot supply/,
  );
});
