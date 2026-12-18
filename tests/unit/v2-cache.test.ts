import { createHash } from "node:crypto";
import { afterEach, expect, it, vi } from "vitest";
import { readAsset } from "../../src/lib/v2";

afterEach(() => {
  vi.unstubAllEnvs();
  vi.unstubAllGlobals();
});

it("caches only digest-verified JSON, scoped to its Blob origin", async () => {
  const body = Buffer.from('{"test":"immutable"}');
  const key = createHash("sha256").update(body).digest("hex") + ".json";
  const fetcher = vi.fn(async () => new Response(body));
  vi.stubGlobal("fetch", fetcher);
  vi.stubEnv(
    "TRAVELCANARY_BLOB_ORIGIN",
    "https://one.public.blob.vercel-storage.com",
  );
  const result = await readAsset(key);
  result.fill(0);
  expect(await readAsset(key)).toEqual(body);
  expect(fetcher).toHaveBeenCalledTimes(1);
  vi.stubEnv(
    "TRAVELCANARY_BLOB_ORIGIN",
    "https://two.public.blob.vercel-storage.com",
  );
  expect(await readAsset(key)).toEqual(body);
  expect(fetcher).toHaveBeenCalledTimes(2);
});

it("does not cache an object that fails digest verification", async () => {
  const body = Buffer.from("invalid");
  const key = "a".repeat(64) + ".json";
  const fetcher = vi.fn(async () => new Response(body));
  vi.stubGlobal("fetch", fetcher);
  vi.stubEnv(
    "TRAVELCANARY_BLOB_ORIGIN",
    "https://three.public.blob.vercel-storage.com",
  );
  await expect(readAsset(key)).rejects.toThrow("Digest mismatch");
  await expect(readAsset(key)).rejects.toThrow("Digest mismatch");
  expect(fetcher).toHaveBeenCalledTimes(2);
});

it("reuses validated immutable Blob editions without sharing mutable results", async () => {
  const study = {
    version: "aviation/v2",
    generatedAt: "2026-01-01T00:00:00Z",
    revision: "fixture",
    mode: "demo",
    lastSuccess: null,
    coverage: [],
    kit: "/api/aviation/v2/assets/" + "a".repeat(64) + ".zip",
    revisions: [],
    feature: null,
    rows: [],
    flights: [],
  };
  const body = Buffer.from(JSON.stringify(study));
  const id = createHash("sha256").update(body).digest("hex");
  const fetcher = vi.fn(async () => new Response(body));
  vi.stubGlobal("fetch", fetcher);
  vi.stubEnv(
    "TRAVELCANARY_BLOB_ORIGIN",
    "https://cache-test.public.blob.vercel-storage.com",
  );
  const { readV2, readSummary } = await import("../../src/lib/v2");
  const first = await readV2(id);
  expect(first).not.toBeNull();
  first!.revision = "changed";
  expect((await readSummary(id))?.revision).toBe("fixture");
  expect(fetcher).toHaveBeenCalledTimes(1);
});

it("loads a compact current summary without fetching the full study", async () => {
  const study = {
    version: "aviation/v2",
    generatedAt: "2026-01-01T00:00:00Z",
    revision: "fixture",
    mode: "demo",
    lastSuccess: null,
    coverage: [],
    kit: "/api/aviation/v2/assets/" + "a".repeat(64) + ".zip",
    revisions: [],
    feature: null,
    rows: [],
    flights: [],
  };
  const id = "d".repeat(64);
  const body = Buffer.from(
    JSON.stringify({
      version: "aviation/summary-v1",
      edition: id,
      study,
      rowCount: 20,
      flightCount: 10,
    }),
  );
  const summary = createHash("sha256").update(body).digest("hex");
  const fetcher = vi.fn(
    async (url: string) =>
      new Response(
        url.endsWith("latest.json")
          ? JSON.stringify({ version: "aviation/v2", asset: id, summary })
          : body,
      ),
  );
  vi.stubGlobal("fetch", fetcher);
  vi.stubEnv(
    "TRAVELCANARY_BLOB_ORIGIN",
    "https://summary-test.public.blob.vercel-storage.com",
  );
  const { readSummary } = await import("../../src/lib/v2");
  expect((await readSummary())?.edition).toBe(id);
  expect(fetcher).toHaveBeenCalledTimes(2);
  expect(fetcher.mock.calls.every(([url]) => !url.endsWith(id + ".json"))).toBe(
    true,
  );
});

it("reads digest-verified correction history", async () => {
  const id = "e".repeat(64),
    previous = "f".repeat(64);
  const entry = {
    previous,
    edition: id,
    originalPublishedAt: "2026-01-01T00:00:00Z",
    revisedAt: "2026-02-01T00:00:00Z",
    explanation: "Reviewed",
    sourceChange: "New report",
    previousResult: "12",
    newResult: "13",
  };
  const body = Buffer.from(JSON.stringify({ version: 1, entries: [entry] }));
  const corrections = createHash("sha256").update(body).digest("hex");
  vi.stubGlobal(
    "fetch",
    vi.fn(
      async (url: string) =>
        new Response(
          url.endsWith("latest.json")
            ? JSON.stringify({ version: "aviation/v2", asset: id, corrections })
            : body,
        ),
    ),
  );
  vi.stubEnv(
    "TRAVELCANARY_BLOB_ORIGIN",
    "https://corrections-test.public.blob.vercel-storage.com",
  );
  const { readCorrections } = await import("../../src/lib/v2");
  expect(await readCorrections()).toEqual([entry]);
});
