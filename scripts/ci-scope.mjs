import { spawnSync } from "node:child_process";
import { appendFileSync, readFileSync } from "node:fs";
import { pathToFileURL } from "node:url";

const bound = JSON.parse(readFileSync(new URL("../publication/manifest.json", import.meta.url), "utf8")).files ?? {};

// Unknown, empty, and mixed changes always require the full suite.
export function requiresFullSuite(names, inputs = bound) {
  return !names.length || names.some((name) => Object.hasOwn(inputs, name) || !/^(?:[^/]+\.md|docs\/[A-Za-z0-9_./-]+\.md)$/.test(name) || name.includes(".."));
}
if (process.argv[1] && import.meta.url === pathToFileURL(process.argv[1]).href) {
  const { CI_BASE, GITHUB_SHA, GITHUB_EVENT_NAME, GITHUB_OUTPUT } = process.env;
  let full = true;
  if (process.env.CI_TRUSTED === "true" && GITHUB_EVENT_NAME !== "workflow_dispatch" && /^[a-f0-9]{40}$/.test(CI_BASE || "") && !/^0+$/.test(CI_BASE) && /^[a-f0-9]{40}$/.test(GITHUB_SHA || "")) {
    const diff = spawnSync("git", ["diff", "--no-renames", "--name-only", "-z", CI_BASE, GITHUB_SHA, "--"], { encoding: "utf8" });
    if (spawnSync("git", ["merge-base", "--is-ancestor", CI_BASE, GITHUB_SHA]).status === 0 && diff.status === 0 && diff.stdout.endsWith("\0")) full = requiresFullSuite(diff.stdout.slice(0, -1).split("\0"));
  }
  if (!GITHUB_OUTPUT) throw Error("Missing GitHub output");
  appendFileSync(GITHUB_OUTPUT, `full=${full}\n`);
}
