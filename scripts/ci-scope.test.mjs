import { test } from "node:test";
import { strict as assert } from "node:assert";
import { requiresFullSuite } from "./ci-scope.mjs";

test("only exclusively classified markdown changes skip the full suite", () => {
  assert.equal(requiresFullSuite(["README.md", "docs/replay.md"]), false);
  for (const files of [[], ["src/lib/v2.ts"], ["README.md", "Dockerfile"], ["docs/../secret.md"], [".github/workflows/ci.yml"], ["docs/spec.txt"], ["proofs/a.lean"]]) assert.equal(requiresFullSuite(files), true);
});
