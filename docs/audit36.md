# Flight audit and DOT reconstruction

This separate research candidate covers November 2023 through October 2026. Preserve the launch study and its original files. The audit never promotes a result to the website.

## Run locally

Use the repository's native setup. Use the private recovery directory that contains restore-live/evidence and restored-worker/originals. Choose a new work directory outside both the recovery directory and the repository. Keep both stores offline and private.

```sh
scripts/build-audit
.venv/bin/python -m aviation.audit run /absolute/recovery /absolute/work --jobs 2
.venv/bin/python -m aviation.audit replay /absolute/work/EDITION_DIGEST
```

The run prints the path to the edition. Open index.html there. The dashboard works offline and contains private evidence. Keep its digest separately. Replay checks the files against that identifier, recomputes coverage from the evidence and regenerates the reader. A fresh run with a new work directory is required to repeat source extraction and the mathematical checks. Never use an untrusted work directory.

A single writer can resume interrupted work with the same command. An altered checkpoint, changed build or new source requires a separate directory. Compare new and previous editions by month, carrier, table, metric, airport and time slot. Preserve unchanged and revised sources side by side. The registered release pairs exactly one hash per kind and month. New months and competing revisions need a separately reviewed inventory. No scheduler runs here.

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

## Proof boundary

The Lean program reads sixteen normalized integer fields, with x for missing. It classifies each row, then checks the two timing equations and cause conservation. Ten theorems characterize the classifier, the passing conditions for those checks, and conservation and merging of outcome lists. The build checks their axioms. The established interval checker separately compares the three Table 7A feasibility models against Z3 and Python.

The independent SQL stream and Lean output must agree byte for byte in CSV order. The original Python parser separately checks identities and computes carrier groups and exact cause fractions. Counts and rule totals must reconcile. Matching totals do not prove identical group membership. The ZIP reader, PDF extraction, normalization, generated SQL, attribution, file transport, actual events and legal interpretations are outside the Lean proofs. Supplemental rule checks, cell reconstruction, ranks, aggregate totals and the dashboard are empirical calculations.

## Rule register

Use [Directive 31](https://www.bts.gov/topics/airlines-and-airports/number-31-technical-directive-time-reporting-effective-jan-1-2019) for the instructions referenced by [2023 carrier list 37](https://www.bts.gov/explore-topics-and-geography/modes/aviation/number-37-technical-reporting-directive-reporting-air) and [2024 carrier list 38](https://www.bts.gov/explore-topics-and-geography/modes/aviation/number-38-technical-reporting-directive-reporting-air). Use [39 for 2025](https://www.bts.gov/explore-topics-and-geography/modes/aviation/number-39-technical-directive-reporting-time) and [40 for 2026](https://www.bts.gov/explore-topics-and-geography/modes/aviation/number-40-technical-directive-reporting-time). See the sections on diversions, fly returns, fields AF and AG, and causal data.

- Check calendar month, unique flight identity, status flags and the 15-minute arrival threshold. A blank flight number retains its original row index. Contradictions or missing information can leave the outcome unknown.
- For completed records compare arrival delay with departure delay plus actual minus scheduled elapsed time. Compare elapsed time with airborne and taxi minutes. Examine clock changes and revisions before interpreting a mismatch.
- Check five present nonnegative causes on late arrivals. Keep explicit zeros separate from missing fields. Canceled and diverted rows are outside this arrival calculation. A return may qualify for a reporting exception. Under the conditional AF mapping, code 9 with a completed status warrants review. No event is reclassified.
- Separately compare delay minutes, flags, 15-minute groups, observed durations, flight units and cancellation codes. These are export consistency checks. Missing fields for cancellations or diversions can make a comparison inapplicable.

## Table inventory and limitations

| Tables | Audit coverage |
| --- | --- |
| 1A and 6A | Operating carrier percentages, ranks, airport counts and cancellation counts. The airport model uses the union of origins and destinations. |
| 2A | Arrival counts and percentages by operating carrier and airport, including airport totals. |
| 3 and 4 | Scheduled local arrival and departure slots for the 30 listed airports, including combined totals and the overnight slot. |
| 5 | Airport arrival and departure counts and rates. A blank percentage stays unavailable. |
| 7A | Counts, percentages, prorated causes, complete-case sensitivity and totals. Check monthly feasibility separately. |
| 1, 1B, 2, 6 and 7 | Marketing-carrier attribution needs the corresponding marketing records. |
| 7B | Graphical presentation of delay causes. Chart labels have no separate extraction check. |
| 8 and 8A | The full tarmac reporting population requires additional domestic and international reports. |
| Other sections | Baggage, wheelchairs, oversales, complaints, animals and security submissions require other sources. |

Counts use exact equality. Percentage tests admit both rounding endpoints at displayed precision. Exact fraction comparisons give rank intervals, with peers that could tie or whose outcome is unknown widening the interval. Airport comparisons use scheduled operations and remain provisional. Only Table 7A feasibility has the three independent decision procedures. Missing input and uncertainty remain distinct from a measured difference.

Before quoting any findings, review all source footnotes, exclusions, revision dates and supporting rows. The flags identify hypotheses. A candidate is never proof of wrongdoing. Keep all raw evidence and private outputs out of version control. The original publication gate and the separate owner approval still apply.

## Review packet

The aggregate coverage.csv contains counts by table and month. Share only after source review and approval. The review column identifies primary percentage differences that would fit the displayed whole count divided by published operations. It does not identify the agency's actual method. In the private HTML, open a metric for its exact fraction, interval, rounding alternatives or source row.

When classifying a difference, first compare source editions and carrier populations. For example, the April 2024 Delta footnote reports a revision. Compare its Table 7A and 6A total differences with the ATL and SFO cells in Table 2A. A repeated comparison in another table is not another flight. Check the treatment of zero operations before interpreting airport rates. A witness can trigger several checks, so never sum rule failures as distinct flights.
