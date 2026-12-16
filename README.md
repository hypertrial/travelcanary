# TravelCanary

TravelCanary checks whether the US Department of Transportation's published airline delay totals can agree after rounding. It runs on one Mac. A manual Python worker acquires and checks the data. A read-only Next.js dashboard lets you inspect a carrier, a month, the arithmetic and the supporting evidence. There are no hosted services or scheduled refreshes.

## Run locally

Use an Apple Silicon Mac with Git, Xcode command line tools, uv, Poppler's `pdftotext`, and zstd. Setup installs Node 24.19.x locally when needed, syncs Python 3.12, checks the Lean 4.35.0 release checksum, builds the proof checker, and builds the viewer. Network access is needed for the initial dependencies.

```sh
bin/travelcanary setup
bin/travelcanary doctor --offline
bin/travelcanary status
bin/travelcanary serve
```

Open [the dashboard](http://127.0.0.1:3142) and use Ctrl+C to stop it. If the port is busy, use `TRAVELCANARY_PORT=3143 bin/travelcanary serve`. The existing study on this Mac has already been imported. In a new checkout, import available inputs or run a backfill before viewing results. Rebuild with `bin/travelcanary setup` after application code changes. Data changes only require a page refresh.

## Update the evidence

Run commands from the repository root. Use one writer at a time. The browser can stay open.

| Command | Effect |
| --- | --- |
| `bin/travelcanary doctor` | Checks local tools and probes the latest two official endpoints. The offline variant skips the probes. |
| `bin/travelcanary backfill --months 36` | Attempts missing releases and flight archives. The chart covers the full study window, from the 36-month minimum through 120 months. Only January 2023 through December 2026 are eligible for acquisition. Earlier months in an extended window remain visible as gaps. |
| `bin/travelcanary refresh` | Rediscovers releases and checks the latest 36 months for revisions. |
| `bin/travelcanary import "/path/to/carrier-months.csv"` | Accepts only the SHA-256 pinned discovery extract. Its dates and URLs are fixed, so omit both overrides. The local research copy is in `../../Travel verification/`. |
| `bin/travelcanary import "/path/to/report.pdf" --month 2026-10 --reviewed` | Imports a manually verified, unmodified DOT report. An optional `--url` records a reviewed official permalink. |
| `bin/travelcanary import "/path/to/flights.zip" --month 2026-10 --reviewed` | Imports the corresponding original BTS Reporting Carrier On-Time Performance archive. |
| `bin/travelcanary prove` | Builds the Lean theorems, checks the axiom allowlist and runs true and deliberately false controls. |
| `bin/travelcanary audit` | Rereads available originals, solves each observation and generates a new local publication without fetching data. |
| `bin/travelcanary replay /path/to/evidence.json` | Recomputes an individual result offline with the matching model version. For a directory, include every carrier in each included month. Replay checks the reported comparison groups against those files. |
| `bin/travelcanary status` | Shows the latest results, storage, replay ZIP location and last acquisition outcome for each study month. |

**Use the flight month**, which can differ from a report's publication month. Only pass `--reviewed` after verifying the source and edition. A manual attestation is recorded separately from a direct download. Authenticity remains an operator responsibility. Failed requests remain visible. A baseline provides observations without establishing independent report coverage. Newer official reports take precedence over the baseline. Preserve missing values and inspect differences in the reporting population before interpreting flight-level results.

## What is checked

The [study specification](PRODUCT_SPEC.md) fixes the population and interpretation. Start with [DOT consumer reports](https://www.transportation.gov/airconsumer/air-travel-consumer-reports), [BTS flight archives](https://www.transtats.bts.gov/PREZIP/) and [BTS attribution guidance](https://www.transtats.bts.gov/OT_Delay/OT_DelayCause1.asp). Each reporting carrier in each flight month is one observation. The archived [release registry](aviation/releases.json) identifies report editions in the initial 36-month window. Reporting rules from January 2027 onward require a new review.

For Table 7A, subtract on-time, cancelled and diverted counts from scheduled operations. The exact model asks whether five nonnegative allocations can sum to the remaining late arrivals. It tests three policies independently.

| Model | Inclusive allowance per cause |
| --- | --- |
| Count | 0.5 flight equivalents |
| Wider count | 1 flight equivalent |
| Percentage | 0.005 percentage points of scheduled operations |

A conclusive result requires agreement among exact Python fractions, Z3 over the reals and the [Lean interval checker](proofs/README.md). SAT means a fitting allocation exists. UNSAT rules out the specified assumptions together. The theorems cover mathematics. Source authentication, extraction and actual events are separate questions. TIMEOUT, UNKNOWN and checker errors withhold a new generation. Missing comparison tables and missing or mismatched flight populations stay separately labelled.

The evidence also includes exact rates and possible rank ranges for on-time arrivals and cancellations. Both readers must recognize the column order in Tables 1A and 6A. An unsupported layout withholds that comparison while preserving valid Table 7A observations. The flight path checks the 15-minute boundary, elapsed and delay identities, and completeness of cause minutes. It compares final rounding against rounding per flight or destination airport. Matching the counts is necessary for attribution comparisons and cannot by itself establish that two source populations contain identical flights.

## Discovery sample and limits

The pinned extract covers 125 carrier-months and 5,922,035 scheduled operations in January–October 2026. Eight Southwest rows from March through October exceed both count allowances. Their gaps total **166 flight equivalents out of 268,927 implied late arrivals**. October is the only incompatible percentage row. The remaining 117 count gaps have absolute value at most one. This is a conditional accounting discrepancy. It cannot identify individual missing flights, explain the cause or assign responsibility.

The research question for subsequent releases is whether this pattern persists against matched carriers and preceding months. The initial 36-month attempt covered November 2023–October 2026. The original PDFs and flight ZIPs were inaccessible from this environment. Actual source coverage, alternate rounding and flight-level explanations remain open. Synthetic files exercise the ingestion paths. The full historical study needs the official inputs.

## Reproduce and recover

The dashboard links to individual evidence and a [standalone replay kit](docs/replay.md). The kit contains normalized inputs, model sources, proof sources, version locks, checksums, comparison results and per-observation SMT-LIB queries. It excludes raw downloads and the private database. Check its SHA-256 against the filename printed by `status` before running code from the extracted kit. Use the matching kit for older generations.

Private state stays under ignored `.travelcanary/aviation/`. The worker archives original bytes by SHA-256, tracks editions in SQLite and computes comparisons with DuckDB. It enforces a 20 GiB research budget and reserves free disk space. Back up this directory with the writer stopped. No automatic retention job runs. If a source is damaged, reacquire the same official bytes or use a reviewed import, then run `audit`. A changed interpretation of an existing hash needs explicit review. The last intact publication stays visible if a new attempt fails before the atomic pointer change.

The viewer reads only the public generation. `/api/healthz` indicates process availability. `/api/aviation/v1/health` verifies linked files and reports degraded coverage. `/api/aviation/v1/latest` returns the checked manifest. Asset routes accept digest-named JSON and ZIP files only.

## Make commands

We follow [Hypertrial Make v0.1.0](https://github.com/hypertrial/standards/blob/v0.1.0/standards/make.md).
Run `make help` for this project's commands and prerequisites.

| Command | Runs here |
| --- | --- |
| `make setup` | `bin/travelcanary setup`: Node 24.19 and Lean 4.35.0 under `.tools`, `npm ci`, `uv sync --frozen`, `npm run build`, `doctor --offline` |
| `make build` | `npm run build` |
| `make test` | `prove` first, because the Python tests call the Lean checker. Then `pytest` on `tests_py` and `npm test`. |
| `make e2e` | `npm run test:e2e`, after a build. Playwright browsers must be installed once with `npx playwright install chromium webkit`. |
| `make lint` | `npm run lint`, `ruff check` |
| `make format` | `ruff format` on Python sources. No JavaScript formatter is configured. |
| `make format-check` | `ruff format --check` on the same sources |
| `make typecheck` | `npm run typecheck`. No Python type checker is configured. |
| `make prove` | `scripts/lean-toolchain`: builds the Lean proofs and checks the theorem axioms |
| `make baseline` | `python -m scripts.baseline`. Needs the private pinned CSV and fails without it. |
| `make check` | format-check, lint, typecheck, test and prove |
| `make verify` | prove and baseline. Requires a clean committed checkout. |
| `make audit` | `npm run check:audit`, which needs npm registry access |
| `make ci` | Clean-tree guard, build, check, verify, e2e and audit, each once |
| `make clean` | Removes `.next`, `proofs/.lake`, `.cache/tsc`, test output, lint and test caches, `next-env.d.ts` and `__pycache__`. Keeps `.tools`, `.venv`, `node_modules` and `.travelcanary`. |

`make verify` checks the Lean theorems and the pinned research extract. The theorems cover the encoded interval, rounding, aggregation and ranking mathematics. The checker agrees with them and uses only three standard axioms. The baseline reproduces the expected counts for the pinned extract. Neither check establishes source authenticity, PDF extraction, the flight population, causes or responsibility.

`verify` and `ci` refuse uncommitted changes, as `scripts/verify` does. `scripts/verify` is unchanged and remains the project's own gate. `make ci` runs the same gates, with each shared check once.

Not run by `make`: `bin/travelcanary` import, backfill, refresh, doctor probes and replay of an extracted kit. These need network access, official inputs or a kit that the repository does not contain. No Python type checker and no JavaScript formatter is configured. The e2e publication test skips when no local publication exists, and Playwright reports the skip.

## Development checks

```sh
. scripts/node-env
npx playwright install chromium webkit
scripts/verify-fast
scripts/verify
```

The full gate requires a clean commit, the pinned CSV or imported original, and registry access for npm audit. It adds baseline regression checks, a production build, and Chromium and mobile WebKit tests to the Lean, Python, TypeScript, lint and unit suites. Run `bin/travelcanary audit` from the clean revision before testing the live publication. The previous hazards application is preserved at the local Git tag `legacy-hazards-v1`. No legacy API or map runs in this edition.

The [MIT license](LICENSE) covers the code. Source reports and third-party data retain their own terms.
