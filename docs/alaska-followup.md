# Private Alaska follow-up

Use the reviewed [April baseline](alaska-study.md) and the separate frozen protocol under the private data root. The study tests three questions in parallel. Can an independent operational source identify the aircraft? Which reported registrations have two plausible suffixes? At what stage is the field visible?

## Inputs and replay

Run from the research checkout after setup. Use an absolute private data root for D. Keep the original review-01, mainland-v1, frozen source editions, retained registry releases, Alaska v3 protocol and source receipts unchanged. The protocol and receipt hashes are pinned in scripts/alaska_v3.py. The raw files and search evidence stay outside Git. Fresh destinations are required.

The reviewed inventory and April source ledgers together fix 70 registry dates. Missing snapshots, changed release metadata and mismatched database digests stop the run. Later dates outside those ledgers do not enter this edition. Preserve the original release pages when acquiring new sources.

```sh
umask 077
P=.venv/bin/python
B="$D/alaska-v3"
"$P" -m scripts.alaska_v3 "$D" "$B/interim"
"$P" -m scripts.alaska_v3 "$D" "$B/reproduction"
cmp "$B/interim/manifest.json" "$B/reproduction/manifest.json"
"$P" -m scripts.alaska_v3_replay "$D" "$B/interim" "$B/expanded" --wait
```

Open index.html locally. Preserve the inputs if any check fails. The last command waits for all remaining April pins, runs the reviewed April extractor again and links the reassessment to the interim manifest. Before waiting and again before using the results, replay compares every April marker in checks.csv with the reviewed April 21 registry screen. Older editions missing the day, reported, flag or dual columns require a new interim run. Without --wait it fails if inputs are incomplete. A background job launched from a saved code copy keeps its original checks. Use the reviewed checkout and a new destination to repeat the reassessment with these safeguards. Use a fresh output after a failed run. The final receipt is summary.json. Check the linked expanded evidence and every changed classification. April UTC coverage can still leave flights crossing into May unresolved. This comparison does not change the original independent labels or feed December records into the study.

## How to read the evidence

- **Flight records.** The blinded queue reconciles pair links, accepted matches and additional April candidates by leg ID. Receipts record public source checks and their limits. Inclusion in the queue does not mean a direct lookup was possible. Never infer a flight from a redirected status page or treat feeds sharing broadcasts as independent. The [Hawaii request form](https://airports.hawaii.gov/hnl/wp-content/uploads/sites/6/2021/10/request_for_air_traffic_data.pdf) and unsent drafts are follow-up leads. Keep them private.
- **Independent review.** Optional --adjudications takes a private JSON file under D. Follow scripts/alaska_identity.py and add reviews with two distinct reviewer names in reviewer and true values for attests_independent_review and attests_source_transcription_and_independence. Check actual independence, signatures, source dates and transcription manually. The software validates structure and hashes. Treat conflicts and unsupported assignments adversely. Repeated aircraft and repeated legs are dependent. Apply the four original adverse limits separately.
- **Screen.** Apply the April 21 manufacturer test to every January–October mainland row and repeat with April 22. Record missing and small daily extracts separately. Missing registry data can create false positives. A plausible alternative is insufficient for reassignment. The April strict screen and the original ten-month accepted frame overlap. Do not add them. Matching uses replacement within route and period. Inspect unmatched rows, especially where a suffix is absent for the whole period. Other transformations remain exploratory.
- **Mechanism.** Compare the original reporting ZIP to a fresh download, then compare the [marketing ZIP](https://www.transtats.bts.gov/PREZIP/On_Time_Marketing_Carrier_On_Time_Performance_Beginning_January_2018_2026_4.zip) by operating carrier, operating flight, date and endpoints. Retain duplicates and blanks. Inspect matched peer routes, Alaska mainland endpoints and every candidate April cutoff. The [BTS instructions](https://www.bts.gov/explore-topics-and-geography/modes/aviation/number-40-technical-directive-reporting-time) and [airline announcement](https://news.alaskaair.com/company/alaska-airlines-hawaiian-airlines-transition-to-shared-passenger-service-system-to-deliver-a-more-seamless-guest-experience/) supply context. Shared products cannot locate a transformation. Seek original submissions, processing logs and revisions before assigning responsibility.
- **Verification.** SQL checks aggregation and membership alongside Python. [Lean](../proofs/alaska/Followup.lean) checks consequences of normalized inputs. Z3 checks agreement with the encoded alternatives and bounds. Neither establishes source truth. Without a defensible sample or a tight census bound, withhold the 95% reliability claim.

The prospective protocol fixes January–March 2027 as the first calendar window. Record non-exposure and acquisition hashes before inspecting each new month. Report missing months as missing. Keep December sealed and all April replays retrospective. No publication or external requests are part of this workflow.

See the [April boundary and independent evidence replay](alaska-evidence.md) for the separate May 1 edition, blinded review packets and synthetic prospective checks.
