import { spawnSync } from "node:child_process";
import { resolve } from "node:path";
import {
  privateStore,
  lock,
  restore,
  persist,
  assertUnpaused,
} from "./hosted-state.mjs";
import { checkDaily, remember, reportGap } from "./hosted-discovery.mjs";
import { promote } from "./hosted-promote.mjs";

const mode = process.argv[2];
if (!["discover", "refresh", "bootstrap"].includes(mode))
  throw Error("Expected discover, refresh or bootstrap");
const privateToken = process.env.PRIVATE_BLOB_READ_WRITE_TOKEN,
  publicToken = process.env.PUBLIC_BLOB_READ_WRITE_TOKEN;
const storeId = (token) =>
  /^vercel_blob_rw_([A-Za-z0-9]+)_/.exec(token || "")?.[1];
if (
  !storeId(privateToken) ||
  !storeId(publicToken) ||
  storeId(privateToken) === storeId(publicToken)
)
  throw Error("Separate private and public Blob stores required");
const controlToken = process.env.CONTROL_BLOB_READ_WRITE_TOKEN;
if (
  !storeId(controlToken) ||
  [storeId(privateToken), storeId(publicToken)].includes(storeId(controlToken))
)
  throw Error("Separate control store required");
const control = privateStore(controlToken);
const revision = process.env.TRAVELCANARY_REVISION;
if (!/^[a-f0-9]{40}$/.test(revision || ""))
  throw Error("Missing pinned revision");
const dir = resolve(process.env.TRAVELCANARY_DATA || ".travelcanary/aviation");
const store = privateStore(privateToken),
  lease = await lock(store);
const workerEnv = Object.fromEntries(
  [
    "PATH",
    "HOME",
    "LANG",
    "LC_ALL",
    "TMPDIR",
    "TRAVELCANARY_DATA",
    "TRAVELCANARY_PUBLIC",
    "TRAVELCANARY_REVISION",
    "TRAVELCANARY_FAST_DISCOVERY",
    "NEXT_TELEMETRY_DISABLED",
  ]
    .filter((k) => process.env[k] !== undefined)
    .map((k) => [k, process.env[k]]),
);
const run = async (...args) => {
  const started = new Date().toISOString().replace(/\.\d{3}Z$/, "Z");
  const p = spawnSync("bin/travelcanary", args, {
    stdio: "inherit",
    env: workerEnv,
  });
  if (p.status === 2 && ["refresh", "discover"].includes(args[0])) {
    const reason = spawnSync(
      ".venv/bin/python",
      ["-m", "aviation.gap", started],
      { env: workerEnv, timeout: 10000, encoding: "utf8" },
    );
    await reportGap({
      control,
      token: publicToken,
      problem: reason.stdout?.trim(),
    });
  }
  if (p.status !== 0) throw Error("Worker command failed: " + args[0]);
};
const fast = process.env.TRAVELCANARY_FAST_DISCOVERY === "true";
const probe = (input) =>
  spawnSync(
    ".venv/bin/python",
    ["-m", "aviation.probe", input ? "check" : "inventory"],
    {
      input,
      env: workerEnv,
      timeout: 180000,
      maxBuffer: 256 * 1024,
    },
  );
async function work() {
  await assertUnpaused(control);
  if (
    fast &&
    mode === "discover" &&
    (await checkDaily({
      store,
      control,
      token: publicToken,
      revision,
      probe: (body) => probe(body).status === 0,
    }))
  ) {
    console.log("Current edition unchanged after validated discovery");
    return;
  }
  const etag = await restore(store, dir, { bootstrap: mode === "bootstrap" });
  await assertUnpaused(control);
  await run(mode === "bootstrap" ? "audit" : mode);
  await persist(store, dir, etag);
  await assertUnpaused(control);
  await run("qualify");
  await assertUnpaused(control);
  const id = await promote({
    directory: resolve(dir, "public/aviation/v2"),
    token: publicToken,
    bootstrap: mode === "bootstrap",
    correction:
      mode === "bootstrap" && process.env.TRAVELCANARY_CORRECTION_JSON
        ? JSON.parse(process.env.TRAVELCANARY_CORRECTION_JSON)
        : undefined,
  });
  console.log("Published verified edition " + id);
  if (fast && mode !== "bootstrap") {
    const inventory = probe();
    if (inventory.status === 0)
      await remember(store, id, revision, inventory.stdout);
  }
}
try {
  await work();
} finally {
  await store.release("worker/lock.json", lease.etag);
}
