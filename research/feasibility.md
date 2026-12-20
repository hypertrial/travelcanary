# Monthly cause feasibility

**Question.** For each reporting operating carrier and month, can nonnegative cause allocations fit the published figures and sum to scheduled operations minus on-time, canceled and diverted operations? The subtraction assumes these outcomes exhaustively partition scheduled operations. The source is DOT Air Travel Consumer Report Table 7A; Tables 1A and 6A are checked separately when recognized. [Source catalog](https://www.transportation.gov/airconsumer/air-travel-consumer-reports); [protocol](../docs/protocol.md).

**Method.** The three separate policies allow both tie endpoints within half a flight equivalent per cause (`counts`), one unit per cause (`wide`), or 0.005 percentage points of scheduled operations per cause (`percentages`). Exact Python rational arithmetic, Z3 real arithmetic and a Lean interval checker must agree. SAT permits a fit under the assumptions; UNSAT excludes it. UNAVAILABLE is missing evidence, UNKNOWN is inconclusive, and TIMEOUT or ERROR blocks publication. See [verifier](../aviation/verify.py) and [proofs](../proofs/TravelCanary.lean).

The descriptive comparison groups checked carrier-month observations with same-month peers. [Analysis](../aviation/analysis.py) reports monthly Southwest gap, late count, peer count, largest absolute peer gap and peer contradictions, and period totals and ratios. It is not a causal comparison. The pre-discovery implementation starts in January 2023, whereas the frozen comparison begins November 2023; restrict inputs to the frozen window when reporting that window and identify the selection explicitly. Period ratios divide summed gaps by summed implied late arrivals, not an average of monthly ratios.

**Reproduction and limitations.** Verify an edition's kit using [replay instructions](../docs/replay.md); inspect `study.json` and the per-observation evidence and source hashes. Table extraction uses two paths, but shared source and structural assumptions require human source review. Neither solver agreement nor a discrepancy establishes actual missing flights, an agency calculation, a cause, or responsibility. Revisions can change observations; report edition, source provenance, coverage, policy and all non-decisive statuses with any aggregate.

## Frozen comparison results

For November 2023 through October 2026 the 36 original reports yielded 503 carrier-months covering 21,136,906 scheduled operations. Exact arithmetic, Z3 and Lean agreed on all three policies.

| Policy | Fit permitted | Fit excluded |
| --- | ---: | ---: |
| Half a flight per cause | 493 | 10 |
| One flight per cause | 493 | 10 |
| 0.005 percentage points per cause | 502 | 1 |

Both count policies excluded JetBlue and Southwest in November 2025 and Southwest from March through October 2026. Only Southwest in October 2026 remained incompatible under the percentage policy. Changing the rounding model changes the conclusion. These are deterministic checks of the displayed totals under explicit assumptions. They cannot establish how the original totals were calculated.

Use the [source inventory](../publication/manifest.json) and rerun the [frozen regression](../aviation/reproduce.py). The flight-level comparison uses the final 12 months only.
