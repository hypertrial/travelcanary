import { test } from "node:test";
import { strict as assert } from "node:assert";
import { mkdtemp, mkdir, writeFile, rm } from "node:fs/promises";
import { createHash } from "node:crypto";
import { spawnSync } from "node:child_process";
import os from "node:os";
import path from "node:path";

test("synthetic artifact rejects tampering and changes in workflow identity", async () => {
  const root = await mkdtemp(path.join(os.tmpdir(), "canary-ci-"));
  try {
    const assets = path.join(root, "aviation/v2/assets");
    await mkdir(assets, { recursive: true });
    const sha = "a".repeat(40);
    const fixture = createHash("sha256").update("demo").digest("hex");
    for (const ext of ["json","zip"]) await writeFile(path.join(assets,fixture+"."+ext),"demo");
    const link = "/api/aviation/v2/assets/"+fixture;
    const data = Buffer.from(JSON.stringify({ mode: "demo", revision: sha, rows: [{ source: "synthetic", evidence:link+".json" }], kit:link+".zip", flights: [] }));
    const hash = createHash("sha256").update(data).digest("hex");
    await writeFile(path.join(assets, hash + ".json"), data);
    await writeFile(path.join(root, "aviation/v2/latest.json"), JSON.stringify({version: "aviation/v2", asset: hash}));
    const run = (op, env = {}) => spawnSync(process.execPath, ["scripts/ci-synthetic.mjs", op, root], {env: {...process.env, GITHUB_SHA: sha, GITHUB_RUN_ID: "12", GITHUB_RUN_ATTEMPT: "1", ...env}}).status;
    assert.equal(run("create"), 0);
    assert.equal(run("verify"), 0);
    assert.notEqual(run("verify", {GITHUB_RUN_ATTEMPT: "2"}), 0);
    assert.equal(run("verify", {GITHUB_RUN_ATTEMPT:"2", PRODUCER_ATTEMPT:"1"}),0);
    const extra = path.join(assets,createHash("sha256").update("extra").digest("hex")+".json");
    await writeFile(extra,"extra");
    assert.notEqual(run("create"),0);
    await rm(extra);
    await writeFile(path.join(assets, hash + ".json"), "tampered");
    assert.notEqual(run("verify"), 0);
  } finally { await rm(root, {recursive:true, force:true}); }
});
