# Aviation research index

The frozen study checks 36 DOT reports and the final 12 months of BTS flight archives. See the [source inventory](../publication/manifest.json), [monthly evidence](../publication/evidence.csv) and [reproduction guide](../README.md#reproduce-the-frozen-study). The frozen protocol is [v1](../docs/protocol.md), whose digest is recorded in [protocol.sha256](../docs/protocol.sha256).

| Investigation | Question and status | Report |
| --- | --- | --- |
| Monthly cause feasibility | Can nonnegative causes sum to implied late arrivals under each rounding policy? Frozen study question. | [Feasibility](feasibility.md) |
| Recorded explicit-zero causes and possible returns | How often do eligible late records have five explicit zero causes? Exploratory. | [Flight records](flight-records.md) |
| Aircraft tracking | Do aircraft broadcasts support a return to the departure airport? Exploratory follow-up for the 165 selected records. | [Tracking](tracking.md) |
| Cancellation ranking | How would a hypothetical change in one carrier's cancellation count affect rank? Exploratory sensitivity, not a reclassification. | [Ranking](ranking.md) |

The comparison covers November 2023–October 2026; January–October 2026 was the discovery sample and November 2026 onward is prospective. The transition and ranking exercises were exploratory. Consult [study design and replay](../docs/study.md), [source review](../docs/science.md), and [replay instructions](../docs/replay.md) before interpreting results. Original DOT PDFs, BTS archives and private research state are not stored in git. A synthetic edition supplies examples only, not empirical results.

For an already prepared, content-addressed replay kit, follow the offline verification commands in [replay](../docs/replay.md). Its `study.json` contains monthly matched controls and period aggregates; `coverage.json` records availability, and `investigation.json` contains the flagged-flight analysis. Preserve the kit's external digest and edition identity alongside any table derived from it. Original-source reproduction is a separate operation: with reviewed originals already present, `bin/travelcanary reproduce --study launch-v1` stages a candidate and stops on missing evidence. This operation writes to the configured private store; it is not needed to read a replay kit. See [operator commands](../README.md#work-with-official-sources).

## Prepare offline delay audit inputs

Run `make prove` after setup. From the repository root, use the retained recovery store and a fresh destination outside the checkout. The command uses the locked TravelCanary environment and Poppler. It does not install Bettong or contact a provider.

```sh
.venv/bin/python -B -m aviation.delay_inputs "$RECOVERY" "$NEW_DIRECTORY"
```

The [source inventory](../aviation/audit_sources.py) checks the recovery receipts in `restore-live/evidence`, the digest-named originals in `restored-worker/originals` and the overlap with the frozen study. Every month needs its report and flight file. The exporter requires matching operating-carrier keys, agreement between both PDF readers and conclusive agreement between Python, Z3 and Lean. It preserves any differences in the reported measures.

- `table7a.csv` supplies the exact count and percentage operands for a separate Bettong reader. `source-check.csv` gives PDF pages and the three policy decisions.
- `carrier_month.csv` counts archive rows without deduplication. Late arrivals require both completion flags to be zero, at least 15 minutes of delay and an affirmative delay indicator. Ambiguous outcomes stay in the population. Missing cause fields take precedence over negative values. Five explicit zeros form a subset of complete nonconserving records. Proration uses only nonnegative complete vectors that sum to arrival delay. Compare floating-point totals with an absolute tolerance of 0.000001.
- `sources.json` identifies both editions for each month. `sources.csv` records flight archive hashes and population counts.

Keep these files local. This command neither updates the frozen publication nor establishes reporting eligibility or a cause for any discrepancy.
