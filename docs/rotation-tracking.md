# Private rotation evidence and replication

This is an exploratory extension to the [base protocol](rotations.md). It never promotes a finding. Do not copy the reader, registration lists, proofs with observations or input archives into the public package. Record the repository revision, installed toolchain, time-zone database and archive release metadata alongside a new edition. Use local files only. Preserve original terms of use and attribution from the [tracking study](../research/tracking.md). Check redistribution rights separately before sharing.

## Rebuild

Use a fresh private parent D outside the repository. Set W to the completed base study inside it, R to the pinned recovery root, A to the original ADS-B archive store and X to the supplementary store. The April change point and comparison rules were selected retrospectively. Do not reuse the results as confirmation on unseen months.

The raw inventory names every UTC date and expected member count. Preserve both the GitHub release JSON and all original split tar parts in their source layout. X uses the same layout as A, with the January 1 and February 1 releases in `2026-03-10/0101` and `2026-03-10/0201`. The source is [ADS-B.lol globe history](https://github.com/adsblol/globe_history_2026/releases). Extraction verifies the complete release part digests. Checking an existing inventory verifies the retained member bytes and release metadata. The separate replay seeks through original tar headers and hashes selected members again. Eight early broad-selection receipts lack tail lists. Unreadable members and gaps remain unknown. Hidden incomplete extractions have no standing as evidence.

Run from the research root in a single shell with one native pinned Lean installation. Use a new D for each run. The separate schedule directory below avoids modifying the base report. It also permits replay of the corrected tenths comparison against frozen input partitions from an earlier edition.

```sh
set -eu
umask 077
: "${D:?}" "${W:?}" "${R:?}" "${A:?}" "${X:?}"
P=.venv/bin/python
S="$D/rotation-schedule-rebuilt"
M="$D/rotation-match-checked"
E="$D/rotation-evidence-checked"
T="$D/rotation-raw"
scripts/build-rotations
scripts/build-schedule
scripts/build-tracking
scripts/build-suffix
scripts/build-orders
.tools/lean/lean-4.35.0-*/bin/lean proofs/RankBounds.lean
mkdir "$S"
cp "$W"/20??-??.parquet "$W"/20??-??.json "$S/"
"$P" -m scripts.rotations "$S" schedule
"$P" -m scripts.rotation_schedule_proof "$S" "$D/rotation-schedule-proof"
"$P" -m scripts.rotation_standardize "$S" "$D/rotation-standardize"
"$P" -m scripts.rotation_ranks "$S" "$D/rotation-ranks"
"$P" -m scripts.rotation_bootstrap "$S" "$D/rotation-bootstrap"
"$P" -m scripts.rotation_incremental "$W" "$D/rotation-incremental"
"$P" -m scripts.rotation_rules "$W" "$D/rotation-rules"
"$P" -m scripts.rotation_order "$W/times.parquet" "$D/rotation-order-final"
"$P" -m scripts.rotation_order_check "$W" "$D/rotation-order-final" "$D/rotation-orders-replay"
"$P" -m scripts.rotation_gate_proof "$D/rotation-orders-replay" "$D/rotation-gate-proof"
"$P" -m scripts.rotation_alternatives "$W" "$D/rotation-alternatives"
"$P" -m scripts.rotation_bounds "$W" "$D/rotation-order-final" "$D/rotation-alternatives" "$D/rotation-bounds-checked"
"$P" -m scripts.rotation_cap "$W" "$D/rotation-order-final" "$D/rotation-bounds-checked" "$D/rotation-cap-checked"
"$P" -m scripts.rotation_inventory "$A" "$X" "$W" "$T" --extract
"$P" -m scripts.rotation_inventory "$A" "$X" "$W" "$T"
"$P" -m scripts.rotation_alaska "$W" "$T" "$M"
"$P" -m scripts.rotation_associate "$T" "$M" "$E"
"$P" -m scripts.rotation_original "$M/legs.csv" "$R" "$W/airports.csv" "$D/rotation-original3"
"$P" -m scripts.rotation_replay "$E" "$T" "$A" "$X" "$W" "$D/rotation-replay-checked"
"$P" -m scripts.rotation_error "$E/observations.csv" "$D/rotation-error"
"$P" -m scripts.rotation_island "$W" "$T" "$D/rotation-island-final"
"$P" -m scripts.rotation_suffix_proof "$W" "$D/rotation-suffix-checked" .tools/lean/lean-4.35.0-*/bin/lean
"$P" -m scripts.rotation_envelopes "$W" "$D/rotation-suffix-checked" "$D/rotation-envelopes-checked"
B="$D/rotation-patterns"
O="$D/rotation-other"
C="$D/rotation-other-checked"
"$P" -m scripts.rotation_patterns "$W" "$A" "$B"
"$P" -m scripts.rotation_other "$B" "$W" "$A" "$O"
"$P" -m scripts.rotation_other_match "$B" "$W" "$O" "$C"
"$P" -m scripts.rotation_other_replay "$B" "$W" "$A" "$O" "$C" "$D/rotation-other-replay"
"$P" -m scripts.rotation_error "$C/observations.csv" "$D/rotation-other-error"
"$P" -m scripts.rotation_reader "$D"
```

Open `rotation-audit/index.html` offline. Keep the entire private parent and a separate copy of the manifest. The reader reconciles selected receipts and summaries. Its hashes detect subsequent changes to listed artifacts. They cannot authenticate the original producer or substitute for a clean rebuild. The frozen reader expects positive observation counts in both investigations. A new period with no matches needs a new edition with an explicit empty-result review.

## How to interpret the evidence

- The Alaska analysis takes completed, unambiguous timed flights from January 2026 onward with consistent elapsed components and no recorded intermediate landings. A case links two flagged legs with the same reported tail. The control for each leg is the closest eligible unflagged departure on the same route and service date with a different reported tail. Controls can be reused. Pair counts and unique flight counts answer different questions.
- Matching requires three airborne samples, two exact callsign observations and a sample within 15 km of an endpoint and three minutes of the expected event, inside the extended airborne interval. Selection uses the callsign and position before testing the reported registration. A unique aircraft address and consistent US registration mapping are required. The source subset was selected on callsigns or tails. Missing points, unusual callsigns, simultaneous ambiguity and coverage gaps can affect inclusion.
- The stricter island comparison requires sightings near both airports and a same-UTC-day flight. It uses the same archive with different criteria. The suffix scenario uses eight island airports, whereas the tracking sensitivity uses five major airports. Neither establishes a fleet-wide correction. Preserve the July exception and post-cutover AS matches.
- The position certificate requires direct ICAO ADS-B messages with the requested callsign inside both flights' overlapping windows. It checks address inequality and conservative latitude-only separation. The stronger error theorem tolerates one minute and one tenth of a degree per point and assumes 500 m/s and 110 km per degree. These assumptions are model choices. Lean and Z3 do not authenticate aircraft, clocks, radio signals or administrative responsibility.
- The suffix experiment changes eligible labels only inside the specified window. The SQL comparison searches both removed and introduced overlaps. Lean checks the supplied compressed groups and proves that a valid containment mapping preserves exclusion for pairs involving a changed interval. The independent Python mapping checks membership, containment, change flags and separate positions. Parsing, source lineage and completeness remain empirical.
- The remaining carrier screen uses locally available dates and exact callsign prefixes for the frozen selection. Flight numbers can differ from operational callsigns. Operator mapping, missing registrations, alternate equipment and gaps require review. The separate archive replay checks the positions of separated pairs against original members and the projected flight clocks.
- The order analysis enumerates feasible strict gate histories over the recorded valid-tail population. A missing, swapped, returned, diverted or incorrectly labeled aircraft can invalidate the assumed link. Conditional delay ranges retain each clock scenario even when predecessor identities coincide. See [delay screens](rotation-rules.md).
- Schedule results compare like-for-like benchmark populations. Use each scenario's own observed rate. Exact rational pair weights apply to shared strata for each carrier pair. No national standardized rank follows from nonidentical supports. Date resampling conditions on estimated benchmarks. Timing, seasonal grouping and inference remain empirical.
- Incremental equivalence covers earliest-start edges and selected schedule cell statistics. Rebuild revised sources in a new edition. The check does not validate online revision recovery, feasible-order incremental updates or all derived rates.

Before promotion require source and model review, independent reproduction, disposition of each material pattern, documented exception handling, scoped claims and separate owner approval. Do not infer wrongdoing, intentional padding or aircraft identity from arithmetic alone.

Use the [prospective protocol](rotation-confirmation.md) only on genuinely unseen data. The retrospective bootstrap uses different exploratory groupings and does not implement that future study.
