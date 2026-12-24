# Aircraft identity and late-aircraft minutes

This private exploratory follow-up compares conditional screens. It makes no assignment correction. The historical source population is November 2023 through October 2026. Freeze the protocol, its SHA-256 and the list of previously inspected evidence outside Git before observing outcomes. Keep newly pinned April observations sealed for a linked analysis. December 1–23 is a separate collection. Use only retained inputs here.

## Replay

Run from the research root. Supply the absolute private data directory as D. Set W to a fresh private path under D. Preserve the original impact-v1 protocol and digest at their recorded paths. The suffixes in the directory names identify study editions. Use a new W for each replay. Never reuse a partial edition.

```sh
set -eu
umask 077
: "${D:?Set D to the private data root}"
: "${W:?Set W to a fresh private output directory}"
mkdir "$W"
cp "$D/impact-v1/protocol.txt" "$D/impact-v1/protocol.sha256" "$W/"
.venv/bin/python -m scripts.impacta "$D" "$W/impacta"
.venv/bin/python -m scripts.impactb "$D" "$W/impactb"
.venv/bin/python -m scripts.impactc "$D" "$W/impactc-screen4"
.venv/bin/python -m scripts.impact_joint "$D" "$W/joint-03"
.venv/bin/python -m scripts.impact_dated "$D" "$W" "$W/dated"
.venv/bin/python -m scripts.impact_report "$D" "$W" "$W/report"
```

Each branch writes a SHA-256 inventory in its summary. Integration verifies the branch outputs, registry snapshots, all 36 monthly partitions, and both copies of the protocol. It checks the branch files again before writing the report manifest. If a receipt is missing or an input has changed, preserve the old directory and repeat the commands in a fresh W. Earlier summaries without inventories require a fresh run. The final manifest covers the declared evidence and report files only.

The first four analyses can run separately. Allow for outstanding backfill transfers, extraction and scratch before scheduling work. Keep at least 72 GiB after projected writes. Pause research first if space or bandwidth tightens. No script restores archives or submits requests. Report generation requires the pinned Lean toolchain and Python Z3. Open the resulting index.html locally. Keep the directory private.

## Interpretation

- A flight key consists of reporting month and CSV row including the header, scoped to the hashed source edition. The Alaska comparison holds the original positive-claim population fixed. A changed predecessor is a different immediate observed leg. A changed cap requires two evaluable histories. A change in coverage is reported separately.
- The original interisland edit count applies to a projected subset. Full histories also include unprojected legs. The joint sensitivity also transforms mainland manufacturer-screen candidates. The tracked mainland scenario changes only selected associations. Neither proves the operating aircraft. Prior data informed all these rules.
- The [reporting instructions](https://www.bts.gov/topics/airlines-and-airports/number-31-technical-directive-time-reporting-effective-jan-1-2019) allow aircraft substitutions. See [historical instructions](rotation-rules.md). For positive reported minutes m and a candidate with previous arrival delay d, the modeled excess is max(0, m − max(0,d)). The largest defensible recorded cap yields the smallest excess. A same-airport match cannot rule out swaps, missing flights or erroneous times. Summed individual lower bounds need not be simultaneously attainable. Never deduct them from published minutes.
- The all-carrier analysis counts positive records separately from zero or missing data. Priority cases select the largest minimum excess per carrier-month with a positive in-range comparison where available. Sampled controls and targeted controls have different selection rules. Do not combine them to estimate prevalence.
- The initial suffix-alternative screen was overly broad. Preserve it separately. The revised exploratory sample separates overlaps, location gaps, missing registrations, unassessed records and controls. Exact gate intervals use adjacent months. A single April registry derivative cannot establish historical assignment. Repeated use of a control does not create independent observations.
- Before inference require blinded dated identity and distinct flight-specific operational evidence. Preserve conflicts, abstentions, sample probabilities and aircraft/date dependence. Without labels, error prevalence remains between zero and one. No ranking or regulatory finding follows. Request drafts require review before any contact.
- Lean proves arithmetic properties for normalized values and checks the listed numerical examples. Z3 tests range and conservation counterexamples. SQL and Python replay the cohort and compare keys and bounds. These steps do not certify receiver coverage, extraction correctness, historical rule interpretation or actual cause. Treat an inconclusive case as unresolved. Preserve all prior results and require independent replay before release.
