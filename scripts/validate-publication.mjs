import { readV2 } from "../src/lib/v2.ts";
const [directory, edition] = process.argv.slice(2);
if (!directory || !edition || !(await readV2(edition, directory))) {
  throw new Error("Invalid publication");
}
