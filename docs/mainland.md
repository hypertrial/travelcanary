# Private mainland reassessment

This exploratory study uses the ten January–October 2026 reporting-carrier partitions and keeps December separate. Use the private source store and the original frozen protocol and catalog. Preserve the earlier editions. The published tracking scanner and its reviewed manifest remain unchanged.

## Reproduction

Use an isolated copy of the source store, including the original BTS ZIPs, fleet inventories, raw trace receipts and their resolved targets. Copy the frozen mainland-v1/protocol.json and mainland-v1/ax inputs into the new store. Keep originals and generated files outside Git. Set D to the absolute path of that copy. The two study branches can run in parallel after the inputs are frozen. Each writes fresh output. Retain the logs and investigate any mismatch before interpreting the result.

```sh
set -eu
umask 077
P=.venv/bin/python
B="$D/mainland-v1"
W="$D/rotations-v1"
E="$D/rotation-extended"
"$P" -m scripts.mainland_routes "$W" "$E/raw" "$B/routes" "$E"
"$P" -m scripts.mainland_original "$D"
"$P" -m scripts.mainland_provider "$D"
"$P" -m scripts.mainland_sensitivity "$B/routes/flights.csv" "$B/provider/300.csv" "$B/sensitivity"
```

The challenge branch compares the earlier position witnesses to retained broadcasts, then changes callsigns and times. A shifted flight can coincide with a real recurring service. Keep unavailable days and inconclusive controls separate. Count distinct flights before interpreting repeated control links.

```sh
"$P" -m scripts.mainland_challenge "$E" "$W/airports.csv" "$B/challenge"
"$P" -m scripts.mainland_recurring "$B"
```

The shared rescan reads existing pinned parts or downloads missing parts from the pinned catalog. This can transfer tens of gigabytes. Only one release is staged at a time. Stop if storage is insufficient. A rescan checks whether the retained set includes the relevant ASA broadcasts under the existing parser. It cannot establish receiver coverage. Require all relevant UTC days, a unique consistent address, both endpoints and reconciled original records. Keep any archive gaps visible.

```sh
"$P" -m scripts.mainland_rescan "$D"
lean proofs/mainland/MainlandBound.lean
"$P" -m scripts.mainland_release "$D" "$B/review"
"$P" -m scripts.mainland_report "$B"
```

## Resuming and checking a review

The rescan verifies the frozen protocol before it reads the catalog or requests any download. To resume an interrupted rescan, repeat the same command with the same store. Cached days must match the receipt digest, date, release tag, total traces and selected count. A day with recorded gaps stays ineligible. If a cached day fails validation, preserve the old store and replay the affected release in a fresh copy. A cache check does not repeat the original download.

Reconciliation writes `review/review-pins.json` with the source tables, rescan reports, reconciliation code, proof model and generated evidence hashes. Rendering checks those hashes before writing the dashboard. For an older review without this file, or when an input changes, preserve the old review and run reconciliation and rendering in a separate copy with a fresh `review` directory. Regenerate upstream tables first if their code or sources changed. Do not copy pins between editions.

## Interpretation

The [ADS-B Exchange evaluation samples](https://adsbexchange.com/data-products/sample-data/) use the first of each month. Keep the original URL list and sample bytes. Match on callsign, directed route and both event times interpreted as UTC. Compare identifiers only after selecting a unique event. The primary tolerance is five minutes with three and ten minute sensitivity checks. The providers may share aircraft broadcasts. Agreement is useful corroboration but cannot independently adjudicate the error rate.

The one-sided 95% limit pertains to wrong assignments among distinct accepted mainland flights in the frozen frame. For stratified simple random samples without replacement, invert the lower hypergeometric tail using 0.05 divided by the number of nonempty strata. Sum upper counts and compare 100 times that sum to the total population using strict inequality. Require a nonempty frame. The current review counts all missing independent labels adversely. A full adverse bound indicates lack of evidence. It does not estimate an error rate of 100%.

Lean checks arithmetic implications over normalized inputs. The tests compare the finite bounds with exhaustive small cases and include solver checks. Neither the source data nor the reference labels are proven by these checks. Withhold strong claims until independent evidence and release review support them.

See the [private Alaska follow-up](alaska-study.md) for the April comparison, registry checks and conditional proofs.
