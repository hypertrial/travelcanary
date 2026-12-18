import { deepStrictEqual } from "node:assert";
import { createHash } from "node:crypto";
import { readFile, readdir, lstat, writeFile } from "node:fs/promises";
import path from "node:path";

const digest = (b) => createHash("sha256").update(b).digest("hex");
const root = path.resolve(process.argv[3] || "");
const operation = process.argv[2];
const { GITHUB_SHA: revision, GITHUB_RUN_ID: run, GITHUB_RUN_ATTEMPT: ownAttempt } = process.env;
const attempt = operation === "verify" ? process.env.PRODUCER_ATTEMPT ?? ownAttempt : ownAttempt;
if (!/^[a-f0-9]{40}$/.test(revision || "") || !/^\d+$/.test(run || "") || !/^\d+$/.test(attempt || "")) throw Error("Missing workflow identity");
if (!["create", "verify"].includes(operation)) throw Error("Expected create or verify");
const dir = path.join(root, "aviation", "v2");
const assets = path.join(dir, "assets");
const regular = async (file) => {
  const stat = await lstat(file);
  if (!stat.isFile() || stat.size > 16 * 1024 * 1024) throw Error("Invalid file");
};
const directories = [[root, ["aviation", ...(operation === "verify" ? ["ci-manifest.json"] : [])]], [path.join(root, "aviation"), ["v2"]], [dir, ["assets", "latest.json"]]];
for (const [directory, allowed] of directories) {
  const actual = await readdir(directory);
  if (actual.sort().join("\0") !== allowed.sort().join("\0")) throw Error("Unexpected artifact files");
}
for (const directory of [root, path.join(root, "aviation"), dir, assets]) {
  if (!(await lstat(directory)).isDirectory()) throw Error("Invalid directory");
}
await regular(path.join(dir, "latest.json"));
const pointerBytes = await readFile(path.join(dir, "latest.json"));
const pointer = JSON.parse(pointerBytes);
if (pointer.version !== "aviation/v2" || !/^[a-f0-9]{64}$/.test(pointer.asset)) throw Error("Invalid pointer");
const names = await readdir(assets);
if (names.length > 1000) throw Error("Too many files");
const files = {};
for (const name of names.sort()) {
  if (!/^[a-f0-9]{64}\.(json|zip)$/.test(name)) throw Error("Unexpected asset");
  const filename = path.join(assets, name);
  const stat = await lstat(filename);
  if (!stat.isFile() || stat.size > 16 * 1024 * 1024) throw Error("Invalid asset");
  const bytes = await readFile(filename);
  if (digest(bytes) !== name.slice(0, 64)) throw Error("Asset digest mismatch");
  files[name] = digest(bytes);
}
const study = JSON.parse(await readFile(path.join(assets, pointer.asset + ".json")));
if (study.mode !== "demo" || study.revision !== revision || !Array.isArray(study.rows) || !study.rows.length || study.rows.some((r) => r.source !== "synthetic") || !Array.isArray(study.flights) || study.flights.some((f) => f.url)) throw Error("Not synthetic evidence");
const required = new Set([pointer.asset+".json"]);
if (pointer.summary !== undefined) {
  if (!/^[a-f0-9]{64}$/.test(pointer.summary) || !Object.hasOwn(files, pointer.summary + ".json")) throw Error("Missing summary");
  const summary = JSON.parse(await readFile(path.join(assets, pointer.summary + ".json")));
  deepStrictEqual(summary, {version:"aviation/summary-v1", edition:pointer.asset, study:{...study,rows:[],flights:[]}, rowCount:study.rows.length, flightCount:study.flights.length});
  required.add(pointer.summary + ".json");
}
for (const [link, ext] of [[study.kit,"zip"], ...study.rows.map(r=>[r.evidence,"json"])]) {
  if (typeof link !== "string" || link !== "/api/aviation/v2/assets/"+path.basename(link) || !link.endsWith("."+ext) || !Object.hasOwn(files,path.basename(link))) throw Error("Unbound evidence");
  required.add(path.basename(link));
}
if(names.length !== required.size) throw Error("Unreferenced asset");
const manifest = { version: 1, revision, run, attempt, pointer: digest(pointerBytes), files };
const file = path.join(root, "ci-manifest.json");
if (operation === "create") await writeFile(file, JSON.stringify(manifest));
else if ((await regular(file), JSON.stringify(JSON.parse(await readFile(file, "utf8")))) !== JSON.stringify(manifest)) throw Error("Manifest mismatch");
