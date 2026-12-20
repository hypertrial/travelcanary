import { test } from "node:test";
import assert from "node:assert/strict";
import { checkSources } from "./release-sources.mjs";

const report = { month: "2026-03", kind: "report", sha256: "a".repeat(64) };
const flights = { ...report, kind: "flights", sha256: "b".repeat(64) };
const manifest = { sources: [report, flights] };
const study = { rows: [report, report], archives: [flights] };

test("report citations repeat across carriers, archives occur once", () => {
  checkSources(study, manifest);
  assert.throws(() => checkSources({ ...study, archives: [flights, flights] }, manifest), /differs/);
});

test("reject changed, missing, additional and ambiguous editions", () => {
  assert.throws(() => checkSources({ ...study, rows: [report, flights] }, manifest), /differs/);
  assert.throws(() => checkSources({ ...study, archives: [report] }, manifest), /differs/);
  assert.throws(() => checkSources({ ...study, archives: [] }, manifest), /Missing/);
  assert.throws(() => checkSources(study, { sources: [report] }), /differs/);
  assert.throws(() => checkSources(study, { sources: [report, report] }), /Invalid/);
});
