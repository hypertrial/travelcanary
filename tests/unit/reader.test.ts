import { afterEach, beforeEach, describe, expect, it } from "vitest";
import { createHash } from "node:crypto";
import {
  mkdtemp,
  mkdir,
  realpath,
  writeFile,
  symlink,
  link,
  rm,
} from "node:fs/promises";
import os from "node:os";
import path from "node:path";
import { asset, current } from "../../src/lib/reader";
import { publication } from "../fixtures/publication";

let dir: string;
const digest = (content: Buffer | string) =>
  createHash("sha256").update(content).digest("hex");
beforeEach(async () => {
  dir = await realpath(
    await mkdtemp(path.join(await realpath(os.tmpdir()), "canary-reader-")),
  );
  await mkdir(path.join(dir, "assets"));
});
afterEach(async () => {
  await rm(dir, { recursive: true, force: true });
});

describe("immutable publication reader", () => {
  it("reads an intact digest-addressed object and pointer", async () => {
    const body = JSON.stringify(publication),
      key = `${digest(body)}.json`;
    await writeFile(path.join(dir, "assets", key), body);
    await writeFile(
      path.join(dir, "latest.json"),
      JSON.stringify({ version: "aviation/v1", asset: key }),
    );
    expect((await asset(key, dir)).toString()).toBe(body);
    expect(await current(dir)).toEqual(publication);
  });
  it.each([
    "../latest.json",
    "%2e%2e%2flatest.json",
    "/etc/passwd",
    "a".repeat(64) + ".json/../x",
    "A".repeat(64) + ".json",
    "a".repeat(64) + ".txt",
  ])("rejects hostile key %s", async (key) => {
    await expect(asset(key, dir)).rejects.toThrow("Invalid asset key");
  });
  it("rejects an object whose bytes do not match its name", async () => {
    const key = `${digest("expected")}.json`;
    await writeFile(path.join(dir, "assets", key), "altered");
    await expect(asset(key, dir)).rejects.toThrow("Digest mismatch");
  });
  it("rejects symlinks and hardlinks even for matching contents", async () => {
    const body = "valid",
      key = `${digest(body)}.json`,
      original = path.join(dir, "original");
    await writeFile(original, body);
    await symlink(original, path.join(dir, "assets", key));
    await expect(asset(key, dir)).rejects.toThrow();
    await rm(path.join(dir, "assets", key));
    await link(original, path.join(dir, "assets", key));
    await expect(asset(key, dir)).rejects.toThrow("Invalid publication file");
  });
  it("rejects files exceeding the JSON size limit", async () => {
    const body = Buffer.alloc(16 * 1024 * 1024 + 1),
      key = `${digest(body)}.json`;
    await writeFile(path.join(dir, "assets", key), body);
    await expect(asset(key, dir)).rejects.toThrow("Invalid publication file");
  });
  it("rejects a pointer that attempts traversal or references an invalid publication", async () => {
    await writeFile(
      path.join(dir, "latest.json"),
      JSON.stringify({ version: "aviation/v1", asset: "../../secret.json" }),
    );
    await expect(current(dir)).rejects.toThrow();
    const body = JSON.stringify({ version: "aviation/v1" }),
      key = `${digest(body)}.json`;
    await writeFile(path.join(dir, "assets", key), body);
    await writeFile(
      path.join(dir, "latest.json"),
      JSON.stringify({ version: "aviation/v1", asset: key }),
    );
    await expect(current(dir)).rejects.toThrow();
  });
});
