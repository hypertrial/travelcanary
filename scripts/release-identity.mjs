import { createHash } from "node:crypto";
import { readFile } from "node:fs/promises";
import { join } from "node:path";
import { checkSources } from "./release-sources.mjs";
function correctionDigest(study) {
  const volatile = new Set([
    "generatedAt",
    "lastSuccess",
    "retrieved",
    "observed",
    "kit",
    "evidence",
  ]);
  const normalize = (value) =>
    Array.isArray(value)
      ? value.map(normalize)
      : value && typeof value === "object"
        ? Object.fromEntries(
            Object.keys(value)
              .filter((k) => !volatile.has(k))
              .sort()
              .map((k) => [k, normalize(value[k])]),
          )
        : value;
  return createHash("sha256").update(JSON.stringify(normalize(study))).digest("hex");
}


const directory = join(process.env.TRAVELCANARY_DATA, "public/aviation/v2");
async function verified(name) {
  const { asset } = JSON.parse(await readFile(join(directory, name)));
  if (!/^[a-f0-9]{64}$/.test(asset)) throw Error("Missing release identity");
  const data = await readFile(join(directory, "assets", asset + ".json"));
  if (createHash("sha256").update(data).digest("hex") !== asset)
    throw Error("Edition digest mismatch");
  const study = JSON.parse(data);
  if (
    study.mode !== "official" ||
    study.revision !== process.env.TRAVELCANARY_RELEASE_SHA
  )
    throw Error("Unqualified revision");
  return { asset, study };
}
const current = await verified("latest.json");
const staged = await verified("candidate.json");
if (correctionDigest(current.study) !== correctionDigest(staged.study))
  throw Error("Reproduced claims differ from local release");
const manifest = JSON.parse(await readFile(new URL("../publication/manifest.json", import.meta.url), "utf8"));
checkSources(current.study, manifest);
console.log(current.asset);
