# Alaska aircraft identity and the April 2026 change

This private, retrospective study follows the [mainland reassessment](mainland.md). The 952 position certificates describe pairs. The 1,298 accepted mainland matches describe individual flight records. Keep repeated flight keys and links in the evidence tables, and count distinct legs before interpreting overlap. April 22 was selected after inspecting the reporting series. The registry screen and its sensitivity checks were also exploratory.

## Reproduction

Use an absolute private data root outside Git for D. Keep the original mainland-v1, rotations-v1, rotation-extended, frozen-20261220 and rotation-extra stores unchanged. Each analysis destination must be fresh. The integrated runner checks the original study manifest, recreates both branches, compares them and generates a static local reader. No December tracking archives enter the analysis.

```sh
umask 077
P=.venv/bin/python
B="$D/alaska-v2"
"$P" -m scripts.alaska_identity "$D" "$B/identity-replay"
"$P" -m scripts.alaska_april "$D" "$B/april-replay"
"$P" -m scripts.alaska_registry "$D" "$B/registry-replay" --identity "$B/identity-replay/identities.csv"
"$P" -m scripts.alaska_study "$D" "$B/replay"
```

The registry importer uses saved GitHub release lists in alaska-v2/sources/faa1.json through faa4.json from the [TrueHour releases](https://github.com/FliteAxis/TrueHour/releases), 100 releases per page. Preserve the exact lists and database assets. Page numbers move. The registry command with `--fetch` downloads missing aircraft.db snapshots for inventory dates, checking their size and published SHA-256. For the full monthly comparison also retain the releases for April service dates outside that inventory. Each local database is named aircraft-YYYY-MM-DD.db. The registry files are derivatives. Their build dates do not guarantee that a registration was valid at the flight time. Both comparisons require a matching SHA-256 digest, the expected tables and columns, unique metadata keys and a timestamp with a timezone that falls on the release date in UTC. Check retained hashes and row counts. A small extract can omit registrations even when its checksum passes. Flag extracts under 250,000 rows and exclude them from daily manufacturer counts. This threshold was chosen after seeing the April 30 truncation and does not establish completeness above it.

For new April tracking evidence, run the following with December traffic taking priority. The collector uses the pinned release list, selects one edition per missing UTC date, processes dates serially and retains originals, traces, indexes and receipts. It never fetches May 1. This can leave gaps on April 30 local time. A missing receipt or partial transfer cannot establish a negative observation. Resume the same collector after interruption. Inspect changed hashes or malformed archives before proceeding. Run the integrated analysis only with a stable supplement and a new destination.

```sh
"$P" -m scripts.alaska_collect "$D"
"$P" -m scripts.alaska_study "$D" "$B/expanded" --supplement "$B/supplement"
```

For the default callsign scan without a tail list, the extractor can rule out a trace larger than 128 MiB by reading through the gzip integrity check in bounded chunks. A possible callsign prefix, a Unicode escape or expansion beyond 2 GiB stops this fallback. Tail, broad and exact-callsign scans retain the 128 MiB limit. The collector still requires a separate archive rescan with zero gaps before pinning the day.

A running job started from a private copy of the scripts retains that version. To apply review fixes after collection, rerun the integrated command from the reviewed checkout with the same stable supplement and a fresh output directory. Compare the code hashes in manifest.json.

Open index.html locally. Review results.md, manifest.json, pairs.csv, screened.csv, the registry comparison, per-day evidence and generated Lean certificates. Never place these files in Git or update approved publication claims from this study. Preserve all editions. Replay on a frozen copy of the same inputs and compare output hashes before drawing conclusions.

## Interpretation

- **Registration and flight assignment.** A dated record and a separate operational record must agree with a unique registration and address and both endpoints. See the adjudication schema in scripts/alaska_identity.py. Pass a curated JSON list with `--adjudications` to the study. Check manually that source families are distinct and that no source repeats the same broadcast or BTS entry. A registry lookup, owner, or second tracking provider alone is insufficient. Disagreements stay in the evidence.
- **Reliability.** Count a pair wrong if either leg is wrong. Require both legs confirmed for a confirmed pair. Treat the rest adversely. Evaluate the 952 pairs, all 1,298 matches and their 865 and 433 record periods separately. Without independent operational labels and a defensible sampling design, report census worst-case bounds only. A failed bound does not estimate observed error. Repeated aircraft and flights cannot be treated as independent trials.
- **Timing.** Keep independent assignments separate from conditional matches. For a common change date in the tracked HA subset, every AS-for-HA observation must precede it and every matching HA observation must be on or after it. Other aircraft are controls. Observation dates must fall on April 1–30. Day 31 is a candidate cutoff after April only. Both the route scenarios and the tracked HA subset require both endpoints and complete scans of every required UTC day. Partial observations remain in flights.csv. The broader all-aircraft scenarios include unrelated fleet types and answer a different question. Inspect missing days, reversals, route heterogeneity and alternatives before any exact claim.
- **Mechanism.** Screen all reported tails against Airbus and Boeing manufacturer names. For AS suffixes only, test the same digits with HA. Measure how often both options map to the screened manufacturers. Repeat with the April 21 and 22 snapshots each held constant across the full month. The fixed-date test checks when daily counts of other or missing entries drop to zero. A manufacturer hit does not prove the assigned aircraft. The [airline systems transition](https://news.alaskaair.com/company/alaska-airlines-hawaiian-airlines-transition-to-shared-passenger-service-system-to-deliver-a-more-seamless-guest-experience/) provides timing context. Distinguishing an airline transformation from a downstream revision requires submission history.
- **Proof boundary.** Lean checks counts of encoded registry outcomes, pair logic, integer thresholds and feasible dates under the stated model. Z3 cross-checks pair logic, thresholds and dates. SQL independently checks selected aggregates. Source acquisition, extraction, operational identity, representativeness, completeness and cause remain empirical. Do not promote a conditional date to an independently established transition.

See the [parallel follow-up](alaska-followup.md) for independent evidence, hidden candidates and source comparisons.
