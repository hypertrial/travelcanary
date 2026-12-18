import { readV2, readAsset } from "../src/lib/v2.ts";
import { deepStrictEqual } from "node:assert";
const [directory, edition, summaryKey] = process.argv.slice(2);
if (!directory || !edition || !summaryKey)
  throw Error("Missing publication identity");
const study = await readV2(edition, directory);
if (!study) throw Error("Invalid publication");
const { edition: _, ...body } = study;
const summary = JSON.parse(
  (await readAsset(summaryKey + ".json", directory)).toString(),
);
deepStrictEqual(summary, {
  version: "aviation/summary-v1",
  edition,
  study: { ...body, rows: [], flights: [] },
  rowCount: body.rows.length,
  flightCount: body.flights.length,
});
