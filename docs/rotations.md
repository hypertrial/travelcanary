# Aircraft rotations and schedule sensitivity

Private exploratory protocol, version 1. This study covers November 2023 through October 2026. Preserve the earlier [36-month study](audit36.md). No retrospective comparison is confirmatory. Freeze future hypotheses, sampling rules, exclusions and multiplicity adjustments before inspecting new months.

## Replay

Run from the research root with the repository toolchain. W must be a fresh private directory outside the repository and recovery tree. Use one writer. R is the 36-month recovery root. The optional sibling adsb folder contains earlier selective indexes. Preserve the exact [airport lookup](https://raw.githubusercontent.com/mborsetti/airportsdata/main/airportsdata/airports.csv) as airports.csv in W. The source URL may change content. The accepted SHA-256 is 023864ede0b7242459020303cda77631c5f6132b39925cede1915d0cf05b97c4.

```sh
umask 077
scripts/build-rotations
.venv/bin/python -m scripts.rotation_inputs "$R" "$W"
.venv/bin/python -m scripts.rotation_check "$R" "$W"
.venv/bin/python -m scripts.rotations "$W" history
.venv/bin/python -m scripts.rotations "$W" schedule
.venv/bin/python -m scripts.rotation_report "$W"
```

Open index.html locally. Preserve manifest.json separately. Only the input projection is resumable. Rebuild derived stages together in a fresh edition after changes. Keep originals, registrations, selected traces and private outputs out of Git. The projection uses a month and CSV record ordinal including the header. Python CSV and DuckDB read independently and compare selected columns by ordinal using DuckDB type conversions. This does not independently verify every conversion.

## Interpretation

- Convert scheduled origin time to UTC using the host zone database. PBI uses the DJT lookup. Retain both fall-back bounds and leave nonexistent times unresolved. Derive gate events from reported departure delay and elapsed duration. The conversion assumes elapsed delay across any clock transition. Review actual clocks before attributing a discrepancy.
- For completed, timed records with an eligible US tail, order by earliest departure with month and row tie breaks. Keep all source rows in the private partitions. A running maximum detects nested overlap candidates. The one-minute tolerance addresses reported minute resolution. The nearest prior row is a scenario. It does not establish a unique aircraft history.
- Distance uses spherical airport coordinates, a 20 km allowance and an exploratory ceiling of 1,500 km/h. Unobserved positioning, identity ambiguity, returns and timing errors can change interpretation. Air overlaps use adjacent inferred taxi endpoints. Review full legs before making a claim.
- Apply the [reporting instructions](audit36.md#rule-register). Compare all five cause fields, their sum, and a conditional NAS screen for positive arrival delay in excess of nonnegative departure delay. Screen late aircraft minutes against the preceding recorded arrival delay. For positive reports the required turn is the positive part of scheduled gap minus prior delay plus reported minutes. This assumes consistent clocks and ignores the prior-delay cap. Test the cap separately. A swap can invalidate this linkage. Thirty minutes is a checker test input, not a carrier policy.
- Compare completed flights on directional routes within operating carrier, calendar month, weekend class and three-hour departure window. Replace scheduled block time with last year's matched median while holding departure delay and actual duration fixed. Count both directions across 15 minutes. Check sensitivity to schedule quantiles and peer schedules. Changing traffic mix, small cells and missing observations limit interpretation. Pairwise weights pool flights on shared strata. Do not combine different pairwise populations into national rankings.
- Lean proves properties of the arithmetic kernels. The executable checks distinct included tuples, with doubled minutes for half-minute medians. Z3 independently checks core integer equivalences. Neither proves row selection, matching, timestamp reconstruction, geographic assumptions, statistics or causal statements.

## Release blockers

Exhaustive feasible histories, cross-checks of clock fields and substitutions, historical exception review, comprehensive tracking and matched controls, complete formal proofs of selection and aggregates, independent clean reproduction and monthly extension equivalence are required before promotion. Classify each distinct pattern and review material witnesses. Report unresolved data explicitly. Claims and production remain subject to separate owner approval.

## Interpreting overlap certificates

The history and schedule stamps bind producer files, input partitions and stage outputs. The report checks both stamps and the Lean build receipt. Run with only the native pinned 4.35.0 toolchain installed in .tools/lean. The running maximum records its triggering month and row separately from the adjacent flight.

For flagged starts the witness search considers all earlier eligible legs for that tail. Both legs must have unambiguous times, no reported intermediate landings, nonnegative taxi durations and consistent elapsed components. A witness requires each airborne end to exceed the other start by more than two minutes. The reader reports how many pairs also match both flights' origin and destination wheel clocks. Pairs can share flights.

AirProof.lean lists four UTC minute values per pair and the source ordinals in comments. Lean checks the inequalities in batches of 64. Its soundness theorem excludes either non-overlapping order even if every endpoint shifts independently by one minute. The certificate covers the listed intervals only. It cannot verify the row comments, the conversion to UTC, the registration or the completeness of the search. air-proof.json binds the evidence, generated proof and theorem source. All artifacts remain private.

## Extended checks

Use the [tracking and replication guide](rotation-tracking.md) after the base report, and review the [historical delay screens](rotation-rules.md). The extended outputs are separate private editions. The base report's original tracking screen only checks earlier selective indexes. Use the extended direct-member replay to assess individual observations.
