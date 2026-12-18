/** One-time private seed. Run only on the reviewed local copy. Never publishes. */
import { resolve } from "node:path";
import {
  privateStore,
  lock,
  persist,
  assertUnpaused,
} from "./hosted-state.mjs";
if (
  process.argv.length !== 3 ||
  process.env.TRAVELCANARY_APPROVED_SEED !== "true"
)
  throw Error("Expected data directory and approved seed environment");
const id = (t) => /^vercel_blob_rw_([A-Za-z0-9]+)_/.exec(t || "")?.[1];
const privateToken = process.env.PRIVATE_BLOB_READ_WRITE_TOKEN,
  controlToken = process.env.CONTROL_BLOB_READ_WRITE_TOKEN;
if (
  !id(privateToken) ||
  !id(controlToken) ||
  id(privateToken) === id(controlToken)
)
  throw Error("Separate private and control stores required");
const control = privateStore(controlToken),
  store = privateStore(privateToken),
  lease = await lock(store);
try {
  await assertUnpaused(control);
  if (await store.load("worker/state.json", 2048))
    throw Error("Private state already exists");
  await persist(store, resolve(process.argv[2]), null);
  console.log("Seeded private worker state. No public assets were uploaded.");
} finally {
  await store.release("worker/lock.json", lease.etag);
}
