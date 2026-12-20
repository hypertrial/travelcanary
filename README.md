# TravelCanary research

[Research index](research/README.md) · [Frozen protocol](docs/protocol.md) · [Source checks](docs/science.md) · [Lean proofs](proofs/README.md) · [Publication](docs/publication.md)

TravelCanary examines whether published US airline delay totals can be reconciled with recorded flight data. This repository owns acquisition, analysis, proofs, reports and a comprehensive local dashboard. The independent static website consumes an exact research revision. No hosted services are required here.

## Reproduce the frozen study

Install the native prerequisites below. From a clean checkout with a new absolute data directory, run

```sh
make setup
export TRAVELCANARY_DATA="$HOME/travelcanary-data/launch-v1"
bin/travelcanary frozen
scripts/verify-release
bin/travelcanary serve
```

The [release registry](aviation/releases.json) fixes 36 report URLs for November 2023 through October 2026. The frozen command also downloads the 12 BTS flight archives ending October 2026. It verifies existing files on retry. Check failures with `bin/travelcanary status`. Official files can change or disappear. Compare source hashes in the [publication manifest](publication/manifest.json) before relying on a reproduction. The [release checks](docs/release-gate.md) explain the separate source, replay and review gates.

Use `.venv/bin/python -m aviation.publication` to validate the committed package offline. A draft contains no findings. A candidate is for private review only. See [publication instructions](docs/publication.md) to regenerate the aggregate table and figure. Store only the curated publication files in Git. Keep originals, complete editions, research databases and replay archives private.

## Run a synthetic demo

With Docker Compose and internet access for the initial build, run the following from the repository root.

```sh
docker compose up -d --build
docker compose ps -a
```

Open [TravelCanary on localhost](http://127.0.0.1:3142). The demo uses invented observations and the same flight parser and model checkers as the study. Once built, the image can run offline. The viewer mounts only the public volume, read only. Stop with `docker compose down` to retain data. Use a separate Compose project for research if you want to keep an isolated demo. Use `docker compose run --rm worker .venv/bin/python -m aviation.cli status` to inspect local state. Replace the final command with an operator command below. The two image targets support Linux ARM64 and x86-64.

## Run natively

Install Git, uv, zstd, Poppler and developer tools on an Apple Silicon Mac. Setup bootstraps Node 24.19, the locked Python 3.12 environment, Lean 4.35 and the Next.js build. Then choose a demo or run against the local archive.

```sh
make setup
bin/travelcanary doctor --offline
make demo
```

Use Ctrl+C to stop. Run `bin/travelcanary serve` for the research viewer, which reads the most recent checked edition. Set TRAVELCANARY_PORT to choose a different loopback port. Rebuild after source changes. Data updates require only a page reload.

## Work with official sources

Use a single writer. Storage defaults to the ignored .travelcanary/aviation directory with a 20 GiB limit. TRAVELCANARY_DATA overrides the root. Back it up with the writer stopped. The viewer can be limited to the public subtree with TRAVELCANARY_PUBLIC. Keep originals private.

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

[Hypertrial Make](https://github.com/hypertrial/standards/blob/v0.1.0/standards/make.md) commands are listed by `make help`. Use `make build`, `make format-check`, `make lint`, `make typecheck`, `make test`, `make prove`, `make check`, `make audit`, and `make e2e` as needed. Install Playwright browsers with `. scripts/node-env && npx playwright install chromium webkit firefox`. The optional `make baseline` needs the separately supplied historical CSV. The clean checkout gate `scripts/verify` uses synthetic data and requires registry access for npm audit. Run `scripts/verify-fast` during development. Original-source checks run separately.

A new import or a discovery gap extends the evidence window by calendar month, retaining the original study within the 120-month limit. A shorter backfill limits acquisition without discarding earlier comparisons.

## Local reader

In Explore Flights, search flagged records by ISO date, route, airline or flight number. Both WN 247 and WN247 match the exact flight number. Combine a date and a flight to narrow results. The URL retains the filters for sharing. Local CLI search also covers unflagged flights.

The v2 API provides [health](http://127.0.0.1:3142/api/aviation/v2/health), latest, revisions and digest-addressed assets under /api/aviation/v2. A citation with an edition digest remains bound to its source version. /api/healthz reports process availability only.

The MIT license applies to the code. DOT and BTS data remain subject to their source terms. Manrope and Inter are self-hosted using Fontsource packages with their included licenses.

## Inspect an edition

The homepage reads a digest-checked summary. Opening Explore Flights loads the flagged records for that edition. Search by airline, airport, route, date or flight number. A chart selection uses the recorded late-arrival flags and keeps possible return exemptions visible. Choose a result, then copy the URL to restore the month, filters, page, flight and open section. Open Monthly Evidence shows the airline plotted on the chart. Back to Explore restores your search. Using the Month filter keeps All Airlines selected if you have not chosen a carrier. Selecting a point on the chart filters by both airline and month. From a direct monthly link, Back to Explore defaults to that airline and month. Check the Evidence also offers a permanent link to the featured record.

Download a flight JSON and pass its path to `bin/travelcanary replay` for the identity and exact delay arithmetic. The digest detects altered content. To authenticate the source, compare the archive hash with the edition’s source manifest and inspect the indicated CSV row. Monthly JSON contains the full solver models. Unpacked replay kits include separate SMT-LIB queries.

Read the [parity audit](docs/parity.md), [scientific checks and migration](docs/science.md), [correction procedure](docs/corrections.md) and [mandatory release checks](docs/release-gate.md). Local verification and qualification for publication have separate entry points. Never supply hosting credentials to a demonstration.
