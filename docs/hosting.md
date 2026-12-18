# Hosted publication

Hosted processing has private state storage, spend suspension and a protected promotion workflow. The schedule remains disabled until configuration, source access and independent testing are complete. A manual import is tracked separately from automated acquisition.

The guarded promotion module accepts only an official v2 generation with at least 36 report months and 12 matched flight months. It verifies digest-named public assets and linked evidence, refuses changed historical claims during routine refresh, and updates the public pointer with an ETag precondition. Initial publication and changes to published claims require a separately approved bootstrap. The hosted worker runs production qualification before invoking it. The guard itself is not a substitute for qualification, source verification, or owner approval.

Use separate private, public, and control Blob stores. Credentials belong only in protected workflow environments. Never upload the private state or original sources to the public store. Maintain the last valid public pointer if acquisition, qualification, upload, revision review, budget checks, or the conditional update fails. Retain cited assets. Set TRAVELCANARY_BLOB_ORIGIN on the hosted reader to the public store origin, such as https://example.public.blob.vercel-storage.com without a trailing slash. The reader checks JSON digests. Hosted ZIP downloads redirect to Blob, so verify the file against its SHA-256 name before replay. Replacing an existing public pointer requires a specific ETag, even during an approved bootstrap. A missing or wildcard ETag stops promotion before uploads.

Before enabling scheduled work, independently test state restoration, locking, the spend pause and recovery. Set up independent monitoring of missed runs. Provider budget alerts can lag, so the monthly amount is a target rather than a hard guarantee. Verify daily discovery and weekly revision sweeps with two observed scheduled runs. Verify revision review and restoration after interruption before production cutover.

## Preparing private state

The writer acquires `worker/lock.json` with create-only semantics and releases it with the observed ETag. If the process terminates unexpectedly, the lock remains. After checking that no worker is running, an operator can remove that one private object to recover. A lock is never automatically stolen.

Use three different Blob stores and protect their tokens. In the separate control store create `worker/spend.json` containing `{"paused":false}` after reviewing the budget. The spend endpoint authenticates the raw payload with Vercel's HMAC-SHA1 signature and accepts only the configured team and budget. A 75% or higher threshold changes the control store to paused. Resetting it requires an operator to review spend and change the control object. The worker checks the control before processing and again before promotion. Alerts and in-flight operations can lag.

From a stopped, reviewed local worker, seed only the private database and originals with `TRAVELCANARY_APPROVED_SEED=true PRIVATE_BLOB_READ_WRITE_TOKEN=... CONTROL_BLOB_READ_WRITE_TOKEN=... node scripts/hosted-seed.mjs /absolute/path/to/aviation`. This is create-only. It requires no existing private state and publishes no public data. The script stores each original under its SHA-256 and records an immutable manifest and database snapshot. Do not pass credentials in shell history. A private snapshot is bounded to 20 GiB and each original to 150 MB.

Set the `aviation-bootstrap` GitHub environment to require the owner for manual bootstrap. Use `aviation-worker` for routine checks. Configure `PRIVATE_BLOB_READ_WRITE_TOKEN`, `CONTROL_BLOB_READ_WRITE_TOKEN` and `PUBLIC_BLOB_READ_WRITE_TOKEN` as environment secrets. Set `TRAVELCANARY_APPROVED_SHA` to the exact reviewed main commit. Set `TRAVELCANARY_MANUAL_ENABLED` to `true` for manual runs and `TRAVELCANARY_SCHEDULE_ENABLED` to `true` only after preview verification and approval. The workflow verifies its checkout against that SHA, serializes GitHub runs, and also takes the private store lock. Scheduled discovery runs daily and revision refresh runs Sunday. Manual bootstrap is a protected environment operation. Configure `SPEND_WEBHOOK_SECRET`, `SPEND_BUDGET_ID`, `SPEND_TEAM_ID`, and the isolated control token on the production app to enable spend control. Budget configuration and the webhook are external setup operations.

The worker restores and verifies the state, runs the selected command, persists the new private state, runs `qualify`, and only then promotes the immutable public artifacts. A changed historic claim requires the protected bootstrap operation. If any step fails, the public pointer stays unchanged. The module only uploads the current manifest, linked evidence, and replay kit. All other local assets, including synthetic generations, remain private.

## Routine CI scope

Browser CI restores npm's download cache keyed by OS, architecture, Node pin and lockfile. Only successful main pushes save it. Installation, application build and browser tests have separate step timings. Cache hits never substitute for dependency installation, auditing or tests. Compare cold and warm runs before claiming savings.

The default synthetic job uses the runner’s native builder and Compose. Leave `TRAVELCANARY_BUILDKIT_CACHE` unset. The first isolated cold run took 353 seconds, including 42 seconds of builder setup and teardown and 59 seconds of image export. A separately approved experiment can set the repository variable to `true` for a dedicated BuildKit builder. Only the dependency stage before application source is copied is exported to the GitHub cache, and only main pushes may write it. Its key includes the Dockerfile, dependency locks and toolchain inputs. The checks stage always executes separately, and the same builder loads the runtime image before Compose starts without rebuilding. Compare cold and warm hosted timings before relying on savings. Unset the variable to revert. Browser checks use Chromium’s headless shell, Firefox and WebKit.

Pushes and same-repository pull requests authored and triggered by `mattfaltyn` with OWNER or MEMBER association that change only Markdown at the repository root or in `docs/` run the hosted scope and whitespace check. All other, mixed, empty, or indeterminate diffs run full synthetic and browser verification. Manual runs always run the full suite. This classification uses the complete Git diff and treats renames as deletion and addition. Local completion verification is still required.

## Synthetic browser evidence in CI

The synthetic verification job generates the browser fixture from the same tested runtime image. It uploads only digest-addressed public demo assets and a manifest bound to the workflow commit, run and attempt. The browser job validates that manifest, each content digest, the demo mode, synthetic sources and empty source URLs before starting the site. Artifact retention is one day. The browser job waits for synthetic verification, so elapsed feedback may increase even when runner minutes decrease. Compare hosted runs before treating this as a confirmed saving.

### Pinned worker reuse

Only configure a newly signed release. Set TRAVELCANARY_WORKER_DIGEST to its
sha256 index digest and TRAVELCANARY_WORKER_TAG to the matching vX.Y.Z in
the protected worker environment. The release identity, signed repository
and revision, provenance and selected image revision must match the approved
checkout before any Blob credentials reach the image. Partial configuration
or verification failure stops the run. During a confirmed registry outage an
operator can deliberately clear both settings to build the approved SHA from
source. Never use that fallback to bypass a signature or identity failure.
Restore both settings after recovery. Leave scheduling disabled during staging.

See [daily discovery](discovery.md) for the optional conditional check and its rollout requirements.

When conditional discovery is enabled, strict report discovery rejects ambiguous PDF links and conflicting URLs for a month. Daily and revision checks require discovery of every reviewed month in the active window and process that full window, including months retained beyond the requested count. The public source-check timestamp uses UTC whole seconds for monitor compatibility.

If another local checkout is using the default browser port, run
`PLAYWRIGHT_PORT=4398 scripts/verify` with an available port. The test server
binds to loopback and never reuses an existing server.

## Cutover and recovery

Keep scheduling, fast discovery, public indexing and domain reassignment disabled until the relevant approvals in the [release gate](release-gate.md). Use the ordinary full worker first. A failed hosted source check may write a short edition-bound availability notice. It carries no raw error logs or source URLs. A newer successful check or a new edition supersedes that notice. Protect private source state separately from the public asset store and the spend control.

Before any activation, record the current domain assignments, DNS, rollback deployment ID, public pointer bytes and ETag. Verify the reviewed aviation commit in the private wrapper. Keep the historical repository private and the former hazards service disconnected. Test a protected deployment with the verified edition. Observe daily and weekly runs before moving the domain with owner approval. Check HTTPS, redirects, internal evidence links, the Hypertrial Labs Projects and Resources links, and the independent TitanSkies site. Enable TRAVELCANARY_INDEXABLE only for the approved production deployment. Research, synthetic, pinned and filter URLs remain noindex.

For recovery suspend writers first. Validate the archived manifest, evidence, replay kit and correction history. Restore the approved prior deployment or conditionally restore its pointer against the now-current ETag, without removing any immutable objects. Check the public health, root comparison, archived links, downloads and offline replay before resuming. Stop if another writer changed the pointer. Exercise the procedure on isolated stores before launch.

## Cost and reliability review

Plan for under US$5 incremental metered use, a $4 discretionary alert and at most 250 private Actions minutes a month. A full restore of roughly 1.07 GB per run can transfer about 36 GB over 34 runs. Measure transfer, Blob operations and storage, Actions minutes, Vercel compute and bandwidth separately. The targets have no measured production guarantee. The signed webhook logs a warning at 50%, pauses at 75%, requests investigation at 90% and preserves suspension at 100%. Earlier events cannot lift a pause. Review the actual usage and pending work before manual recovery.

At seven days check successful source checks, coverage, missed runs, verification errors, website availability, browser accessibility, evidence downloads, replay, Actions use and unexpected deployments. At thirty days reconcile actual costs and examine new publications, revisions, interrupted refresh recovery, reproducibility and realistic performance. Use provider operations data, synthetic probes and voluntary usability sessions. Keep tracking disabled.

## Application and deployment repositories

[TravelCanary](https://github.com/hypertrial/travelcanary) is the public application and verifier. The private `hypertrial/travelcanary-vercel` repository pins that application in the `travelcanary` HTTPS submodule. Vercel builds the wrapper’s main branch with Root Directory `travelcanary`. Its ignored-build command is `test -x ../scripts/ignore-vercel-build && ../scripts/ignore-vercel-build`. An application push alone does not promote the pin. Follow the wrapper promotion instructions and check both SHAs. Keep the historical service private and disconnected.

Use the application revision for the worker and for qualified evidence. The wrapper commit identifies the deployment. Protected previews must not receive private originals, production write tokens or scheduled jobs. Keep indexing disabled until public approval.

Before domain cutover set the repository variable TRAVELCANARY_MONITOR_BLOB_ORIGIN to the HTTPS public Blob origin. Use full daily discovery with TRAVELCANARY_FAST_DISCOVERY unset so the manifest itself records each completed check. Clear the monitor origin after the custom domain starts serving the verified publication, before enabling conditional discovery.
