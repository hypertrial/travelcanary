# TravelCanary research

[Research index](research/README.md) · [Frozen protocol](docs/protocol.md) · [Source checks](docs/science.md) · [Lean proofs](proofs/README.md) · [Publication](docs/publication.md)

TravelCanary examines whether published US airline delay totals can be reconciled with recorded flight data. This repository owns acquisition, analysis, proofs and reports. The independent static website consumes an exact research revision. No hosted services are required here.

## Reproduce the frozen study

Install the native prerequisites below. From a clean checkout with a new absolute data directory, run

```sh
make setup
export TRAVELCANARY_DATA="$HOME/travelcanary-data/launch-v1"
bin/travelcanary frozen
scripts/verify-release
```

The [release registry](aviation/releases.json) fixes 36 report URLs for November 2023 through October 2026. The frozen command also downloads the 12 BTS flight archives ending October 2026. It verifies existing files on retry. Check failures with `bin/travelcanary status`. Official files can change or disappear. Compare source hashes in the [publication manifest](publication/manifest.json) before relying on a reproduction. The [release checks](docs/release-gate.md) explain the separate source, replay and review gates.

Use `.venv/bin/python -m aviation.publication` to validate the committed package offline. A draft contains no findings. A candidate is for private review only. See [publication instructions](docs/publication.md) to regenerate the aggregate table and figure. Store only the curated publication files in Git. Keep originals, complete editions, research databases and replay archives private.

## Run a synthetic demo

With Docker Compose and internet access for the initial build, run the following from the repository root.

```sh
docker compose up -d --build
docker compose ps -a
```

The demo service runs the synthetic study to completion and writes a synthetic edition to the `public` volume; it uses invented observations and the same flight parser and model checkers as the study. Once built, the image can run offline. Stop with `docker compose down` to retain data. Use a separate Compose project for research if you want to keep an isolated demo. Use `docker compose run --rm worker .venv/bin/python -m aviation.cli status` to inspect local state. Replace the final command with an operator command below. The two image targets support Linux ARM64 and x86-64.

## Run natively

Install Git, uv, zstd, Poppler and developer tools on an Apple Silicon Mac. Setup bootstraps Node 24.19, the locked Python 3.12 environment and Lean 4.35. Then choose a demo or run against the local archive.

```sh
make setup
bin/travelcanary doctor --offline
make demo
```

`make demo` writes a synthetic edition under `.travelcanary/demo`. Use the `bin/travelcanary` commands below to inspect the most recent checked edition.

## Work with official sources

Use a single writer. Storage defaults to the ignored .travelcanary/aviation directory with a 20 GiB limit. TRAVELCANARY_DATA overrides the root. Back it up with the writer stopped. Keep originals private.

| Command after bin/travelcanary | Purpose |
| --- | --- |
| backfill --months 36 | Discover [DOT reports](https://www.transportation.gov/airconsumer/air-travel-consumer-reports) and acquire missing reports and [BTS ZIPs](https://www.transtats.bts.gov/PREZIP/). Inspect visible gaps. |
| discover | Check discovery and the newest source pair. Missing inputs and failed discovery cannot update the last successful check. |
| refresh | Sweep the 36-month window for changed source bytes. |
| import /path/report.pdf --month 2026-06 --reviewed --url URL | Import an unmodified, independently reviewed edition. Supply the official HTTPS permalink. Use the same syntax for a flight ZIP. |
| audit | Reparse originals, compare stored interpretation, rerun all checkers, validate and publish locally. |
| status | Inspect source attempts, coverage, storage and replay-kit path. |
| search --month 2026-06 --carrier WN --flight 247 --origin LAS --date 2026-06-01 | Search the entire checked ZIP locally using a private, digest-keyed Parquet index. Optional destination filter. At most 100 hits per query. |
| replay evidence.json | Recheck one digest-sealed observation offline. Pass an evidence directory for complete carrier groups. Older revisions need their matching kit. |
| reproduce --study launch-v1 | Reread the original 36 PDFs and latest 12 ZIPs, stage a separate candidate, and enforce the frozen regression and qualification checks. Missing originals stop this command. |
| qualify | Require the approved historical results, clean revision, linked evidence, original hashes, coverage and aggregate agreement. |

Only attest with --reviewed after checking provenance and edition. Two checksum-pinned CSV extracts are accepted for research, separately labeled from original PDFs. A local import never demonstrates hosted discovery. Do not change a digest to accept a new document. Review the model and source changes first.

## Make commands

[Hypertrial Make v1.0.0](https://github.com/hypertrial/standards/blob/v1.0.0/standards/make.md) (Hypertrial Standards `v1.0.0`, commit `e44c167649320672768e64fca5f4fce2982dd09a51a18539b6240d161cfdcd06`) commands are listed by `make help`. Use `make format-check`, `make lint`, `make typecheck`, `make test`, `make prove`, `make check` and `make audit` as needed. The optional `make baseline` needs the separately supplied historical CSV. The clean checkout gate `scripts/verify` uses synthetic data and requires registry access for npm audit. Run `scripts/verify-fast` during development. Original-source checks run separately. Its extension rules and the other v1 standards are not yet assessed here.

A new import or a discovery gap extends the evidence window by calendar month, retaining the original study within the 120-month limit. A shorter backfill limits acquisition without discarding earlier comparisons.

## Local search

Use `bin/travelcanary search` (see the command table above) to search the entire checked ZIP locally by date, route, airline or flight number, including unflagged flights. Both WN 247 and WN247 match the exact flight number. A citation with an edition digest remains bound to its source version.

The MIT license applies to the code. DOT and BTS data remain subject to their source terms.

## Inspect an edition

Pass a flight JSON to `bin/travelcanary replay` for the identity and exact delay arithmetic. The digest detects altered content. To authenticate the source, compare the archive hash with the edition’s source manifest and inspect the indicated CSV row. Monthly JSON contains the full solver models. Unpacked replay kits include separate SMT-LIB queries.

Read the [parity audit](docs/parity.md), [scientific checks and migration](docs/science.md), [correction procedure](docs/corrections.md) and [mandatory release checks](docs/release-gate.md). Local verification and qualification for publication have separate entry points. Never supply hosting credentials to a demonstration.
