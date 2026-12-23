# Reproducing the rotation supplement

This private retrospective study extends the [tracking investigation](rotation-tracking.md). Keep the original edition intact. Retain all archives, cached extracts and generated proofs containing observations in a restricted directory outside Git. Only synthetic tests and methods belong in the repository. No output authorizes publication.

## Alaska tracking and identity

Run the base instructions first. In the shell below, D contains the prior private outputs, W is its rotations-v1 directory, R is the recovery edition, and P is the project Python. Original tracking files live in D/adsb. Use a single pinned Lean installation.

Preserve GitHub API release lists as releases*.json or individual releases as dayMMDD.json in D/rotation-extra. The [2026 archive](https://github.com/adsblol/globe_history_2026/releases) has production and staging releases. Among the supplied editions for each date the downloader selects the largest total asset size, breaking ties by tag. Retain the selected tag and source metadata with the split tar files. This is a targeted sample. The UTC dates include the April reporting transition and selected January–March gaps. The original January 1 and February 1 files remain necessary for independent replay.

The [FAA snapshot comparison](rotation-registry.md) remains separate. For the cached inquiry comparison retain the exact indexed response files and a private faa-index-comparisons.json with records keyed by registration. Each record needs url, search_response, sha256 of the response, serial, model, manufacturer and lowercase icao. The response has a content array with text entries. The parser checks the FAA URL and registration before extracting aircraft fields. Retain the unedited responses, including crawl information, privately. If the original index responses cannot be recovered, report that gap and use a separate dated edition for any new lookup.

The annual [BTS Schedule B-43 inventory](https://www.transtats.bts.gov/DL_SelectFields.aspx?gnoyr_VQ=GEH&QO_fu146_anzr=Nv4+Pn44vr4+Sv0n0pvny) cross-check uses exact serials, manufacturer and aircraft family. Missing annual rows remain unknown. The identity proof checks 2024 serials against the FAA inquiry, observed address equality, distinct serials and addresses within each pair, and dates within the recorded certificate window. Those facts depend on the input association and extraction. They cannot establish continuous registration, ownership or the physical aircraft operating a flight.

```sh
set -eu
umask 077
P=.venv/bin/python
W="$D/rotations-v1"
X="$D/rotation-extended"
mkdir "$D/rotation-b43"
"$P" -m scripts.rotation_fleet "$D/rotation-b43" --fetch 2023 2024 2025
"$P" -m scripts.rotation_fetch "$D/rotation-extra" 0422 0105 0119 0217 0330
"$P" -m scripts.rotation_expansion "$D" "$X"
"$P" -m scripts.rotation_cutover "$W" "$R" "$D/rotation-cutover-final"
"$P" -m scripts.rotation_transition "$W" "$D/rotation-cutover-final" "$D/rotation-transition" .tools/lean/lean-4.35.0-*/bin/lean "$X/island/results.json"
```

The expansion links prior raw directories read-only by convention. Keep the parent in place. Daily match caches are copied and verified against their inputs. Rebuild in a fresh directory after any failure during analysis. Supplying individual dates after X performs extraction only. The [transition comparison](rotation-cutover.md) uses local service dates and all eight-airport records. The stricter five-airport screen requires a same-UTC-day flight and observations near both airports. Report absent matches separately from excluded records and missing archive dates.

## Other carriers, delay screens and release checks

Preserve the production tag JSON as YYYY.MM.DD-prod.json and all original tar assets under rotation-history-extra. Use March 9–10 from [2024](https://github.com/adsblol/globe_history_2024/releases) and September 2 from [2025](https://github.com/adsblol/globe_history_2025/releases). Record local digests where upstream hashes are unavailable. The historical screen selects Delta and Frontier legs overlapping those UTC days. A zero-witness replay is inconclusive.

```sh
H="$D/rotation-history-extra"
O="$D/rotation-historical"
"$P" -m scripts.rotation_historical "$D/rotation-patterns" "$W" "$H" "$O"
"$P" -m scripts.rotation_historical_replay "$D/rotation-patterns" "$W" "$H" "$O" "$D/rotation-historical-replay"
if test -f "$O/Positions.lean"; then
  "$P" -m scripts.rotation_error "$O/observations.csv" "$D/rotation-historical-error"
fi
"$P" -m scripts.rotation_impact "$W" "$D/rotation-envelopes-checked" "$D/rotation-impact-complete"
"$P" -m scripts.rotation_impact_proof "$D/rotation-impact-complete" "$W/times.parquet" "$D/rotation-impact-proof"
"$P" -m scripts.rotation_prospective "$D/rotation-prospective-v2"
"$P" -m scripts.rotation_supplement "$D"
```

Use the [exception inventory](rotation-exceptions.md) to review exclusions. The impact calculation holds reported minutes fixed and changes candidate links under a hypothetical relabeling. The checker recomputes caps and minimum turns given the selected predecessors. Lean checks the grouped arithmetic. Z3 checks the formulas. Actual swaps, carrier procedures and case-specific exemptions require independent operational records.

For a new replay, follow the [base rebuild](rotations.md) in a fresh private directory through the report stage, starting from the original ZIPs and pinned airport data. Run the following comparison against the retained history and corrected schedule editions.

```sh
"$P" -m scripts.rotation_reproduction "$D/rotation-reproduction" "$W" "$D/rotation-schedule-rebuilt"
```

Open rotation-supplement/index.html offline. Preserve its manifest and the supporting receipts. The [prospective protocol](rotation-confirmation.md) must be locked before inspecting any future outcomes. Never replace an existing lock. Missing months, unsupported reporting schemas, incomplete evidence, failed checks and unapproved claims keep the research release blocked. The launch-v1 release check exercises a different study.
