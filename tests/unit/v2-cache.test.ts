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
  vi.stubEnv("TRAVELCANARY_BLOB_ORIGIN", "https://one.public.blob.vercel-storage.com");
  const result = await readAsset(key);
  result.fill(0);
  expect(await readAsset(key)).toEqual(body);
  expect(fetcher).toHaveBeenCalledTimes(1);
  vi.stubEnv("TRAVELCANARY_BLOB_ORIGIN", "https://two.public.blob.vercel-storage.com");
  expect(await readAsset(key)).toEqual(body);
  expect(fetcher).toHaveBeenCalledTimes(2);
});

it("does not cache an object that fails digest verification", async () => {
  const body = Buffer.from("invalid");
  const key = "a".repeat(64) + ".json";
  const fetcher = vi.fn(async () => new Response(body));
  vi.stubGlobal("fetch", fetcher);
  vi.stubEnv("TRAVELCANARY_BLOB_ORIGIN", "https://three.public.blob.vercel-storage.com");
  await expect(readAsset(key)).rejects.toThrow("Digest mismatch");
  await expect(readAsset(key)).rejects.toThrow("Digest mismatch");
  expect(fetcher).toHaveBeenCalledTimes(2);
});
