import { createHash } from "node:crypto";
import { readFile } from "node:fs/promises";
import { join } from "node:path";
import { correctionDigest } from "./hosted-promote.mjs";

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
console.log(current.asset);
