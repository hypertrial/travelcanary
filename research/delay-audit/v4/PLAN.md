# TravelCanary delay audit v4 implementation plan

**One report.** [TC-2026-001](../../../PAPERS.md), proposed edition 4.
Extend the verified [v3](../v3/README.md) accounting audit across the same
November 2023–October 2026 population. Use **nine separate Bettong 4.2.1
investigations** to answer twelve related questions. Assemble their results
and the verified v3 baseline into **one integrated evidence package**.

**Central question.** Which published US airline statistics can be reproduced
from the retained records, which conflict under explicit assumptions, and
which remain unresolved?

**Status.** Plan only. Edition 2 is the published reference at planning time.
Finish and verify v3 before implementing v4. No v4 contract, investigation
identifier, result, release or delivery is established by this document.
Edition 4 identifies the publication. Contract versions, the engine version
and package revisions have independent histories.

[Start](#start-here-for-codex) · [Investigations](#investigation-map) · [J1 specification](#j1-first-implementation-task) · [Package](#one-integrated-evidence-package) · [Bettong](#bettong-421-integration) · [Priorities](#ranked-research-questions) · [Methods](#research-specifications) · [Data](#retained-evidence)

## Start here for Codex

1. Read the applicable workspace and repository instructions, [research boundaries](../../../PROJECT_AGENT.md),
   [study design](../../../PRODUCT_SPEC.md), [research index](../../README.md)
   and [release checks](../../../docs/release-gate.md). Check the current
   revision and dirty files. Preserve all prior editions, pinned inputs,
   ledgers, failed attempts and unrelated work.
2. **A0 — verify the v3 dependency.** Follow the [baseline checklist](#a0-v3-baseline).
   Locate the accepted completion record, exact scope and verified replay
   inventory. If unavailable, identify the missing evidence and stop v4 work.
   Never substitute v2, an exploratory export, a retired attempt or the
   current branch tip for the verified v3 baseline.
3. **I0 — define the common interface.** Once A0 clears and implementation is
   authorized, create the expected claim inventory, section mapping and
   synthetic package tests described [below](#one-integrated-evidence-package).
   Define keys before writing readers. Create one failing test for a missing
   member and one for a wrong digest.
4. **J1 — implement a small complete example.** Use only invented Table 7A
   rows. Exercise both methods, the operator controls and a synthetic export
   through the package verifier. Do this before scaling to the flight files.
   Check the [J1 specification](#j1-first-implementation-task).
5. **Resume by task.** Read the verified private checkpoint and select a ready
   row from the map. Finish each session by recording the task, last verified
   phase, code and input digests, tests, blockers and next permitted action.
   Report synthetic, observed, independently verified and promoted states
   separately. Never advance on the presence of a directory alone.

For a short implementation session, read this section, the assigned task's
[methods](#research-specifications) and [shared gates](#bettong-421-integration).
Use the ranking and historical figures only as background. The first
deliverable after A0 is a **synthetic test that fails if a J1 decision is
missing from the integrated index**.

### Investigation map

These are proposed boundaries and stable planning codes. Resolve each actual
investigation name against all earlier ledgers before registration. Each row
owns a separate contract, ledger, data root, worked example, independent
methods, challenge, attestation and private replay kit. A0 and I0–I2 are
coordination tasks. They do not issue scientific verdicts.

| Code | Question ranks | Unit of analysis | Required evidence beyond A0 and I0 | Acceptance check |
|---|---|---|---|---|
| J1 · Joint rounding | 1, 10 | Operating carrier × flight month × tolerance | Table 7A only | Reproduce both single-display fits, joint verdict and attainable cause ranges. Check witnesses and counterexamples independently. |
| J2 · Shared populations | 1 | Compatible table cells × edition × declared population | Verified J1 limits, frozen table definitions, DOT reports and BTS rows | Reconcile eligible keys, unmatched editions and conflicting constraints. Distinguish shared totals from shared membership. |
| J3 · Minimum repairs | 5 | Connected conflict group × permitted edit model | J1 and J2 conflicts and scope | Check feasible edits and independent lower bounds. Report bounds where optimality is unresolved. |
| J4 · Rank robustness | 6 | Operating carrier × month × peer set × scenario | J2 coverage and validated rank inputs | Recompute attainable ranks, ties and reversal thresholds using exact rates. Preserve unknown peers. |
| R1 · Time and identity | 7, 9 | Physical source row × possible time and aircraft assignment | BTS rows and available dated identity evidence | Account for every row and reconcile all admissible assignments, ambiguities and exclusions. |
| R2 · Movement histories | 2, 7 | Connected group of candidate aircraft legs | R1 candidate sets | Check feasible sequences or conflicts across month boundaries. Reconcile incremental and full-history results. |
| D1 · Cause recording | 8, 11, 12 | Flight × applicable rule, then prespecified peer group | BTS status, delay and cause fields | Reconcile cause classes to denominators, retain exception flags and verify matched comparisons and cutoff tests. |
| D2 · Inherited delay | 4, 7 | Eligible flight × predecessor scenario | D1 eligibility and R2 histories | Check all candidate predecessors, exceptions and unresolved cases. Verify combined bounds on jointly feasible histories. |
| B · Validation benchmark | 3 | Intervention × paired control × validation layer | Pinned versions of all evaluated methods | Independently replay the case roster, detection, localization, false alarms, uncertainty and cost. Keep injected cases separate from observations. |

### Execution order and file ownership

- **First pass.** Complete A0, I0 and J1's synthetic example in order.
  Test a synthetic package with placeholders clearly marked as fixtures.
  The production verifier must reject placeholders.
- **Independent work.** After that example passes, develop J2, R1, D1 and
  B's intervention protocol independently. Start R2 when R1 is ready,
  J3 after J1 and J2, J4 after J2, and D2 after R2 and D1. Design B early.
  Evaluate its held-out cases last, once the implementations are fixed.
  Require verified, digest-bound upstream evidence before dependent observed
  runs. For dry runs use invented upstream records.
- **Ownership.** Under `research/delay-audit/v4/`, reserve
  `investigations/<code>/` for one investigation's methods and synthetic tests
  and `integration/` for the common schema, assembler and verifier. One
  integrator owns shared files. Keep independent calculations separate.
  Use disjoint file ownership for concurrent work. Run one heavy study at
  a time. Avoid reading all 36 flight archives for table-only checks.
  Keep each reader's extraction independent. Use a single pass within each
  method to populate related checks when membership and frozen rules permit.
- **Finish.** I1 reconciles outputs as each investigation completes.
  I2 verifies the entire package in a clean environment. A blocked component
  may leave independent work runnable. It never silently leaves the edition.

### How the evidence fits one publication

| Section | Evidence owner | Relationship to v3 |
|---:|---|---|
| 1. Provenance and completeness | A0, J2 | Preserve all original editions and account for observed and expected members. |
| 2. Arithmetic consistency | A0, J1 | Keep the three original policies and add a common allocation test. |
| 3. Cross-table reconciliation | J2 | Extend Table 7A to comparable operating-carrier and airport tables. |
| 4. Flight-level reconstruction | A0, D1 | Reconcile the original recount and proration with explicit eligibility. |
| 5. Temporal and physical consistency | R1, R2 | Test clocks and whole movement histories. |
| 6. Aircraft identity | R1, R2, D2 | Quantify how competing identities change downstream conclusions. |
| 7. Delay attribution | D1, D2 | Check reported causes against the support available from predecessor records. |
| 8. Missingness and reporting conventions | D1 | Separate zeros, blanks, exceptions, peer differences and threshold effects. |
| 9. Ranking robustness | J4 | Extend the historical cancellation sensitivity to comparable peer sets. |
| 10. Bounds and minimum changes | J1, J3 | Bound information loss and feasible repairs under declared assumptions. |
| 11. Validation effectiveness | B | Test how reliably the audit detects known, controlled changes. |
| 12. Verification and reproducibility | I1, I2 | Index the decisions, limitations, replay scope and changes from v3. |

Each finding has one primary owner and one stable key. Other sections cite
that key. Do not count the same record, conflict or finding again because
it appears in multiple sections.

### Reuse before writing code

Paths are relative to the TravelCanary root. Existing implementations provide
comparison points. A wrapper around the same calculation does not count as an
independent method.

| Work | Inspect first | High-value regression |
|---|---|---|
| J1–J4 | [Standalone intervals](../../../aviation/verify.py), [table reconstruction](../../../aviation/audit_dot.py), [airport comparisons](../../../aviation/audit_airport.py), [table readers](../../../aviation/audit_tables.py) | Reject an empty intersection even if the remaining causes can absorb the total. Keep unmatched editions separate. |
| R1–R2 | [Clock bounds](../../../scripts/rotation_history.py), [ordering](../../../scripts/rotation_order.py), [incremental checks](../../../scripts/rotation_incremental.py) | Ambiguous local hour, overnight leg, nested overlap, possible repositioning, alternative tail and month boundary. |
| D1–D2 | [Flight rules](../../../aviation/audit_rules.py), [exception inventory](../../../scripts/rotation_exceptions.py), [cap audit](../../../scripts/rotation_cap.py), [joint identity sensitivity](../../../scripts/impact_joint.py) | Change one identity and confirm both neighboring links are reconsidered. Distinguish zero, missing, exempt and unknown. |
| B | [Replay](../../../scripts/replay.py), [cap tampering tests](../../../tests_py/test_rotation_cap.py), [flight replay tests](../../../tests_py/test_flight_replay.py) | A known-valid control stays clean. A balanced edit preserves a total while changing membership. |

Run these existing synthetic checks from the repository root in the locked lab
environment. Select just the relevant files when iterating. These are starting
checks and do not test the proposed v4 investigations.

```sh
make protocol-check
.venv/bin/python -B -m pytest -p no:cacheprovider -q tests_py/test_audit_dot.py tests_py/test_audit_rules.py
.venv/bin/python -B -m pytest -p no:cacheprovider -q tests_py/test_rotation_history.py tests_py/test_rotation_cap.py tests_py/test_impact_joint.py
```

## J1 first implementation task

**Scope.** Only operating-carrier Table 7A rows. This tests whether the
displayed counts and percentages can represent the same five allocations.
It needs no flight ZIP, ADS-B archive, new download or cross-table join.
Leave the existing three standalone tests and their pinned methods intact.

**Proposed files.** Check for existing work under
`research/delay-audit/v4/investigations/J1/`. Start with `RULES.md`, `joint.py` and
`tests/test_joint.py`. Keep the second implementation separate.
Test `integration/` against the proposed J1 output using synthetic fixtures.

**Input and output.** Key rows by report digest, flight month and operating
carrier. Retain the source page and row locator. Preserve raw decimal text.
For each policy record the input key, policy ID, two standalone verdicts,
joint verdict, reason and evidence reference. Keep one row per expected key
even when inputs are missing. Construct the expected roster independently
of the rows under test. Check both missing and unexpected keys, duplicate
rows and swapped carrier labels before computing totals. For the historical
503-unit roster, expect 1,006 joint decisions if membership is confirmed.
Reconcile the roster itself before using that number as a check.

For a complete valid row with positive scheduled count `S`, let
`L = S − on_time − cancelled − diverted`. For cause `i`, let `cᵢ` be the
printed count and `pᵢ` the percentage in percentage points. For each
`r ∈ {1/2, 1}`, compute with exact fractions and closed endpoints.

```text
loᵢ = max(0, cᵢ − r, S × (pᵢ − 0.005) / 100)
hiᵢ = min(   cᵢ + r, S × (pᵢ + 0.005) / 100)
fit ⇔ every loᵢ ≤ hiᵢ and Σ loᵢ ≤ L ≤ Σ hiᵢ
```

For a fit, construct one allocation by distributing the residual above the
lower bounds in a fixed cause order. For a contradiction, identify an empty
interval or the violated sum bound. Independently express the same allocation
as five nonnegative variables constrained by both displays and the total.
Check the witness or contradiction directly against the source values.
Do not feed the first method's computed endpoints to the second method.

**Operator tests.** These invented examples are separate from the blind
author's worked example. Each has `L = 10`, no cancellations or diversions,
`on_time = S − 10` and three trailing causes with counts and percentages
equal to zero. Each count policy and the percentage policy must pass separately in every row.

| S | First two counts | First two percentages | Joint ±0.5 | Joint ±1 | What this exercises |
|---:|---|---|---|---|---|
| 10,000 | 5, 5 | 0.04, 0.06 | SAT | SAT | The standard fit touches both endpoints at 4.5 and 5.5. |
| 10,000 | 6, 4 | 0.04, 0.06 | UNSAT | UNSAT | Empty component intersections. |
| 10,000 | 6, 5 | 0.05, 0.06 | UNSAT | UNSAT | All intersections exist, but their lower bounds sum to more than 10. |
| 10,000 | 5, 3 | 0.04, 0.04 | UNSAT | SAT | The standard upper bounds sum to 9.5, including the three printed zeros. |
| 20,000 | 6, 4 | 0.02, 0.03 | UNSAT | SAT | The wider policy admits 5 and 5. |

Add missing rows, blank versus zero, malformed precision, exact ties,
duplicate identities and a zero schedule. Resolve zero-schedule semantics from
the applicable manual before freeze. Never
divide by zero or silently drop a unit. Check invariants on generated cases.
A joint fit implies both standalone fits. A standard joint fit implies a
wide joint fit. Permuting causes together preserves the verdict.

**Exit check.** Require the focused tests and independent decision comparison to
pass on invented cases. Then specify two distinct Bettong linear claims with
the same cause variables within each claim and exact scheduled factors.
Validate expressibility and certificate replay in 4.2.1 before freeze. After
freeze, reconcile the expected key set in both directions. Report each
policy's additional contradictions among rows passing both standalone tests.
Use the number of such rows with a decisive joint verdict as the denominator.
Report the eligible count, unresolved rows and distinct affected
carrier-months separately. If no rows are decidable, leave the rate undefined.

## One integrated evidence package

### I0 Define the claim inventory before implementation

Use the approved v3 inventory as the starting list. Assign each prior number
a disposition of unchanged, recomputed, corrected, superseded or out of scope.
Keep both values, source versions, reason and review status for every change.
Require review for a dropped finding. Add each new question, its owner,
expected units, eligible scenarios and explicit decision rule. Keep the
expected inventory independent of what a run happens to emit.

- Use a stable edition-level `finding_id` and map it to section references,
  investigation, contract digest, claim ID, unit reference, scenario and
  evidence digest. Keep identity mappings in the evidence index.
- For raw comparisons keep a physical key (source digest, member or page
  and record locator) separate from the analytical key (period, operating
  carrier and any required airport, flight or slot). Repeated analytical
  keys require explicit multiplicity. A row number has meaning only within
  its own source edition.
- Record value, measurement unit, population, numerator, denominator,
  exclusions, time window, exact precision, verdict, limitation and method
  for each finding as applicable. Preserve exact fractions until display.
  Keep observed, hypothetical, synthetic and historical evidence distinct.
  No pooled success rate across unlike units or policies.
- Test the interface with invented instances of a repeated claim in two
  sections, a changed baseline value, an unavailable denominator and a
  hypothetical result. Round-trip all four without changing their meaning.
- Maintain separate expected lists for scientific claims, findings, and
  evidence files. One claim can support several displayed values. Require
  explicit mappings, never positional joins. A finding's evidence path
  should resolve to its unique indexed record in the evidence archive.

### I1 Reconcile independent outputs

1. Bind each component to its reviewed code revision, contract, source
   roster, runtime, result and replay digests. Verify the upstream links.
   Accept a component only after its own scientific checks. A historical
   reference retains its original attribution and verification limits.
2. Compare expected and actual claim/unit/scenario keys in both directions
   with multiplicity. Reconcile copied values, units, denominators, exclusion
   counts and population definitions with their producer. Reject a changed
   value even when an aggregate still balances.
3. Before any dependent promotion, compare provisional totals against a
   separately computed result on the same roster. Recheck against the
   promoted bytes before assembly. Never convert unresolved membership into
   zero. Keep eligible independent findings separate from blocked totals.
4. The assembler may index, copy and format checked values. All scientific
   calculations, including differences, rates, bounds and cross-investigation
   totals, must belong to a frozen claim with independent evidence. If a
   proposed result has no owner, hold it for explicit scope and contract
   review. Never invent it during packaging.

### I2 Build and independently verify one candidate

Use the current private `publications/HANDOFF.md` results workflow. Confirm
the profile and tooling support edition 4 before staging. Keep v3 files and
approvals intact. The planned report identity is `TravelCanary`,
`TC-2026-001`, integer edition `4`. Prepare one revision for the whole report.

| Package member | Required purpose for v4 |
|---|---|
| `results.json` | One collection of findings keyed to the report identity. Each has `claim`, `value`, `evidence` and `limit`. Use only the handoff schema's optional fields. Each evidence path must resolve to a file or archive member. |
| `README.md` | Source and method versions, coverage, replay commands, independent checks, limitations, rights and redistribution scope. |
| `data-claims.json` | Crosswalk from finding IDs and result entries to the 12 sections, responsible investigation, scenario, contract and evidence member. |
| `data-changes.json` | v3-to-v4 disposition register, including every changed or excluded prior number and its explanation. |
| `data-*.csv` or `data-*.json` | Only additional reviewed structured data needed to reproduce displayed values. |
| `evidence.zip` | One archive built from the reviewed evidence root. Include one portable `verify.py`, an internal digest inventory and namespaced, rights-cleared evidence for the baseline and all nine components. |
| `manifest.json` and `SHA256SUMS` | Generated by the handoff tooling. Independently retain the exact SHA-256 of `SHA256SUMS`. |

Keep full native replay kits, raw sources, physical locators where sensitive,
private ledgers, real agent or reviewer identities, secrets, logs and approval
records off the transfer. Record exactly what the portable verifier can
establish and which checks require the retained native environment. A
missing redistribution right blocks that payload. Do not silently drop it.

**Local staging.** Use a reviewed private `delay-audit-v4` results profile
for this single candidate. Run the research-only checks and follow the
current documented preparation and verification procedure. Never package
from an arbitrary working tree or run a delivery command as part of testing.

**Acceptance tests for the assembler and verifier**

- Require exactly the expected component set and claim inventory. Reject a
  missing investigation, duplicate key, unexpected file, stale v3 digest,
  unbound scenario, altered denominator or dangling evidence reference.
- Reject an unsafe path, duplicate ZIP member, changed byte, synthetic result
  labelled observational, unauthorized identifier or unsupported finding.
- Replay every native component independently and run the portable verifier
  on a clean extraction. Check the actual verdict and coverage counts.
  Rebuild twice in fresh directories from the same pinned inputs. Compare
  canonical results, member inventories and deterministic payload digests.
- Compare every structured value with its originating record, including
  historical comparisons. Require an independent integrated review after
  the final change. Preserve failed attempts and scope gaps. Do not describe
  a partial package as the completed edition.

**Stop for owner review.** Present one exact inventory, package digest,
destination, scientific differences, rights review and remaining limitations.
Changes require renewed checks and a fresh revision. Under the current
machine policy, transfer only the exact owner-approved bytes when explicitly
authorized. Verify them and write the receipt last. The M3 Pro owns
manuscript, website and publication work under separate approvals.

## Bettong 4.2.1 integration

Use the released 4.2.1 `ADOPTION.md`, `RULES.md`, `EXAMPLE.md` and
`REVIEW.md`. Start from the [v3 environment specification](../v3/pyproject.toml)
for dependency compatibility. Use an isolated v4 lock and interpreter.
Leave the pinned root environment and historical exports unchanged.

### Before any new outcome run

- Inventory existing ledgers, contract digests, prior exposure, unresolved
  references and data roots before choosing an ID. The November trial and
  the later retired 36-month attempt used the same identity. Preserve both.
  Keep a correction on its original ledger and data root. A new question on
  previously seen units needs a distinct investigation and explicit disclosure.
  Never carry proof bytes or verdicts across contracts.
- Treat all 36 historical months as retrospective. Check prior exposure before
  designating any later period prospective. Preserve the existing
  [prospective rotation protocol](../../../docs/rotation-confirmation.md).
- Define each claim's population, key, required fields, source dates, document
  citations, units, missing codes, constraints, uncertainty policy, independent
  method, budget and replay procedure. Check the proposed nine boundaries
  against the earlier history. Escalate a conflict before registration.
  A task ID is never a ledger identity.
- Use supported linear claims where possible. For a lab checker, pin the
  checker and loaded helpers, independently recompute values and membership
  from source rows, and supply the required replay adapter. Require a second
  method for every decisive verdict. Report unsupported evidence explicitly.
- Build synthetic controls before the record run. Include a golden unit and
  SAT and UNSAT coverage per claim, at least one separate UNSAT negative
  control, missing and malformed inputs, bad joins and altered membership
  with unchanged totals. Test both readers, certificate rejection, clean
  replay, peak memory, spill and runtime using invented data.
- Use a fresh, dedicated worked-example author. Follow `EXAMPLE.md` exactly.
  Never give that author this plan, the proposed test answers, the contract
  contents, lab code, ledger or results. Resolve objections independently.
  Have the author record the example, then a different operator validate
  and freeze. Verify the exact frozen digest against its ledger event before
  opening real inputs.

### Execution and restart

Keep immutable inputs and append-only receipts outside Git. Keep real
identifiers private. Use one ledger and one absolute private data root per
investigation across sessions and versions. Never share a data root. A
checkpoint is a navigation aid. The engine's ledger and state govern resumption.

| Private record | Minimum contents |
|---|---|
| Run manifest | Task, scope, investigation and contract digest, commit, lock, engine, source digests, rules, readers, parameters and upstream evidence digests |
| Population and exclusions | Expected claim/unit keys, physical source locators, raw values, multiplicity, date, eligibility, exclusion reasons and unresolved coverage |
| Decisions and differences | Key, scenario, value and unit, numerator and denominator where relevant, both methods, verdict, reason, evidence digest, earlier value and explanation |
| Checkpoint | Last completed ledger phase, verified input and output hashes, checks and failures, remaining blockers, next permitted action and owner decisions |

1. Register and acquire only the frozen inputs. Decode with independent
   readers, compare membership and raw cells including duplicate counts,
   and reconcile every derived copy to its origin. Detect missing keys even
   if arithmetic balances. Keep the arithmetic verdict and the roster block
   separately where the checker cannot enforce variable membership.
2. Within each method, reuse a verified partition only if its source, code,
   schema, contract and parameters match. Never count the same parsed cache
   as a second extraction. Aggregate from checked partitions and compare with
   a direct computation. For changes to clocks or aircraft identity, recompute
   the whole affected chain across month boundaries and verify agreement with
   a clean run. If reuse is unsupported, follow the engine's full phase order.
3. On interruption, preserve attempts, ledger and budget state. Check hashes
   and the last successful event before resuming the supported phase. A log,
   partial directory or stale cache is insufficient. Stop on drift and
   record the cause. Never reset history to obtain a clean run.

### Acceptance per investigation

- Reconcile expected and observed keys in both directions. Report SAT and
  UNSAT as conditional decisions. Preserve UNKNOWN for inconclusive evidence,
  UNAVAILABLE for absent evidence and a distinct reason for inapplicability.
  A verified UNSAT can be the finding. Block totals that depend on a
  contradicted premise. Block affected promotion on TIMEOUT, ERROR, missing
  required support, unresolved roster or method disagreement, or failed replay.
- Qualify each claim against its own coverage requirement. Compare every
  reported value with its baseline. Record both figures and the cause or
  uncertainty. Obtain owner review before promoting changed results.
- Require independent challenge, candidate checks and a fresh verifier session
  dedicated to attestation. Promote only eligible results through the approved
  procedure. Verify the replay kit's actual status, coverage and digests.
  Keep the full kit private. A replay cannot prove raw-source completeness.

## Ranked research questions

Each score is a planning judgment out of 10. Scientific value measures how
much the answer could change confidence in a statistic. Novelty measures the
additional contribution over the publication, existing exploratory work and
known external audits. Feasibility measures what the retained evidence can
support. Novelty is provisional. Check prior work again before claiming priority.

Weighted score = 0.40 × scientific value + 0.35 × novelty + 0.25 × feasibility.
Sort by the unrounded score, then round half up to two decimals for display.
The final column names the producer of the evidence for each question.

| Rank | Research question | Scientific value | Novelty | Feasibility | Score | Investigation |
|---:|---|---:|---:|---:|---:|---:|
| 1 | Can the published statistics all describe one population of flights? | 10 | 10 | 9 | 9.75 | J1, J2 |
| 2 | How many recorded aircraft histories are physically impossible under every admissible interpretation? | 10 | 9.5 | 9 | 9.58 | R2 |
| 3 | How much controlled data corruption survives conventional validation? | 9.5 | 10 | 9 | 9.55 | B |
| 4 | Can reported delay causes be reconciled with preceding aircraft movements? | 10 | 10 | 8 | 9.50 | D2 |
| 5 | What is the minimum number of records or published values that must change to restore consistency? | 9.5 | 9.5 | 9 | 9.38 | J3 |
| 6 | How robust are official performance rankings to data uncertainty? | 9.5 | 9 | 9 | 9.20 | J4 |
| 7 | How much can aircraft identity ambiguity change downstream statistics? | 9.5 | 9.5 | 8 | 9.13 | R1, R2, D2 |
| 8 | Do airlines measure delay causes comparably? | 10 | 8.5 | 8 | 8.98 | D1 |
| 9 | Are published flight timestamps internally and physically consistent? | 8.5 | 8.5 | 10 | 8.88 | R1 |
| 10 | How much information is lost through aggregation and rounding? | 8.5 | 9 | 9 | 8.80 | J1 |
| 11 | Are missing and zero-valued records systematically concentrated? | 9 | 8 | 9.5 | 8.78 | D1 |
| 12 | Can reporting anomalies be detected at regulatory thresholds? | 8.5 | 7.5 | 9.5 | 8.40 | D1 |

## Research specifications

### A0 v3 baseline

Use v3's verified records and refer gaps to its operator. Preserve the published
baseline, the [frozen protocol](../../../docs/protocol.md), the November trial,
all prior preparations and their distinct histories. Carry forward the
36-month retrospective scope, including the full history of known outcomes.

- Confirm that the v3 inventory maps every reported number to its source,
  population, calculation, units and evidence. Separate day-level consistency checks from published
  carrier-month, calendar-period and whole-study claims.
- Independently verify the 939 regression cases and 744 fresh cases against
  their own pins and coverage. Reconcile copied tables with originating rows
  by key, multiplicity and value. Verify every expected member of each total.
- Keep the three original rounding tests separate. Compare the flight-level
  reconstruction, zero-record sensitivity, case studies and historical
  extraction receipts under their actual evidence limits.
- Require a reviewed difference register and independent replay before using
  any new result as a baseline. Preserve both sides of any unresolved conflict.

**Output.** An inventory tying every reported value to its verdict or stated
limitation, with exact edition identifiers for downstream comparisons.
Carry unchanged v3 results with their original attribution. Route changed
inputs or methods through the relevant v4 investigation and retain the delta.

### J1–J4 Statistical reconciliation and sensitivity

**Primary question, rank 1.** How often do separate checks pass while no
single allocation or population satisfies the corresponding displays together?

1. Complete [J1](#j1-first-implementation-task) for the shared allocation
   question before making any claim about consistency across tables.
2. Extend the [existing table inventory](../../../docs/audit36.md) across
   operating-carrier Tables 1A, 2A, 3, 4, 5, 6A and 7A. Map populations,
   airport sets, local time slots, definitions, footnotes, denominators and
   revisions first. Only equate measures with compatible definitions. Keep
   marketing-carrier tables and unsupported populations outside the claim.
3. Distinguish internal compatibility among displays from agreement with the
   actual BTS rows. Hold the retained flight membership fixed for the latter.
   Report a feasible example or an independently checked set of conflicting
   constraints. Count distinct affected units even when several tables repeat
   the same discrepancy.

**J3 · Minimum repairs, rank 5.** Solve separately for the fewest affected records,
the fewest edited fields and the least numeric change in declared units.
Specify mutable fields, protected inputs and allowed changes before solving.
Report a feasible repair and an independently verified lower bound. If they
do not meet, report the range. Identify fields required in every optimal
repair, alternatives and conclusions invariant across them. Never apply
hypothetical repairs to the originals or treat them as proven corrections.

**J4 · Rank robustness, rank 6.** Extend the [June cancellation exercise](../../ranking.md)
to eligible months. Hold the peer set and denominator fixed within each
scenario. Compute attainable rank intervals, ties and the smallest change
that reverses a comparison. Evaluate population changes separately.

**J1 · Information loss, rank 10.** Bound each individual cause allocation
under counts alone, percentages alone and their intersection. For feasible
intervals tighten each lower bound to the larger of its own lower bound and
`L − sum(other upper bounds)`. Tighten each upper bound analogously using
the smaller of its own upper bound and `L − sum(other lower bounds)`.
Report widths in flight equivalents and shares of a positive declared
denominator. Predefine materiality and retain the full ranges. J2 compares
these limits with the flight reconstruction where populations agree.

**Output.** Counts of jointly compatible, incompatible and unresolved units,
the additional contradictions found by joint testing, and bounds on the
consequences for published statistics.

### R1–R2 Time, aircraft identity and physical feasibility

**Primary question, rank 2.** How many recorded histories remain incompatible
after admitting every prespecified clock, identity and movement alternative?

- Start with [aircraft rotations](../../../docs/rotations.md) and
  [tracking methods](../../../docs/rotation-tracking.md). Count distinct
  affected flights, aircraft histories and connected groups of conflicts.
  Preserve the number eligible, unassessed and ambiguous at each stage.
- Check overlapping airborne intervals, departures before prior landings,
  incompatible locations and insufficient repositioning time. Separate
  direct contradictions from conflicts conditional on speed or turnaround
  assumptions. A gap in recorded movements may admit unobserved positioning.
- **Timestamps, rank 9.** Reconcile scheduled and actual elapsed time,
  departure and arrival delay, taxi time and airborne minutes. Test overnight
  boundaries, local time zones, daylight-saving alternatives, minute precision,
  returns, diversions and adjacent months. Preserve impossible and ambiguous
  timestamps with their original values.
- **Aircraft identity, rank 7.** Compare recorded registrations with available
  dated registry evidence and independently matched broadcasts. Preserve
  unmatched and competing candidates. Recompute predecessor assignments and
  delay estimates over feasible identities using the [impact study](../../../docs/impact-study.md).
  Check selected cases separately from matched controls. Restrict conclusions
  to the coverage actually observed.

**Output.** A lower bound on incompatible histories under each stated model,
the assumptions needed to resolve each conflict, and the change in downstream
statistics across admissible histories. A contradictory record pair cannot
by itself identify the incorrect field or the actual aircraft.

### D1–D2 Cause recording and inherited delays

**Primary question, rank 4.** For how many reported late-aircraft delays do
the recorded minutes exceed the allowance of every feasible predecessor?

Use the [historical rule register](../../../docs/rotation-rules.md) for each
period. The [2026 BTS directive](https://www.bts.gov/explore-topics-and-geography/modes/aviation/number-40-technical-directive-reporting-time)
describes the preceding-flight limit, scheduled turn time and a swap
exception. Apply the corresponding earlier directives to earlier years.

- Evaluate on-time predecessors, excess minutes, scheduled turn constraints
  and alternatives from R2. Separate ordinary fits, cases needing an
  exception or an unobserved leg, and cases lacking sufficient evidence.
  Derive combined bounds using jointly possible histories. Independent
  per-flight extremes may be mutually incompatible.
- **Comparability, rank 8.** Compare single-cause and multiple-cause
  reporting, recorded minute conservation, recovery and arrival growth
  across carriers within shared routes, months, departure windows and delay
  ranges. Quantify sensitivity to permitted reporting choices. Differences
  in recorded patterns cannot establish which procedure a carrier used.
  The [DOT Inspector General audit](https://www.oig.dot.gov/library-item/46490)
  motivates this question.
- **Zeros and missingness, rank 11.** Use a fixed order for incomplete, negative,
  five-zero, other nonconserving and complete conserving records. Track
  exceptions and unknown eligibility separately from field values. Compare
  eligible peers by carrier, period and landing marker. Check the full
  179-record historical population against the narrower tracking sample.
  Preserve unresolved return evidence and report minutes as well as records.
- **Thresholds, rank 12.** Cross-check actual minutes, flags and delay groups
  around the inclusive 15-minute threshold. Prespecify nearby comparison
  thresholds, time precision, matched populations and multiple-testing
  controls. Distinguish contradictory fields from a concentration of
  observations near a cutoff. Neither establishes intent.

**Output.** A count and minute breakdown by level of evidential support,
with complete denominators, exception scenarios, coverage and unresolved
cases. No regulatory or causal conclusion follows from a discrepancy alone.

### B Validation benchmark

**Primary question, rank 3.** Which errors escape each layer of assurance,
and how much additional detection does the next layer deliver?

Use isolated synthetic fixtures and private disposable copies of retained
data. Keep the unmodified baseline, intervention manifest, random seeds,
locations, magnitudes and expected effects separate from the validators.
Include single and combined changes, benign transformations, clean controls
and cases withheld from method development.

| Controlled change | Property being tested |
|---|---|
| Duplicate, omit or substitute a row | Identity, population completeness and multiplicity |
| Change a carrier or aircraft identifier | Cross-record linkage and affected aggregates |
| Shift a timestamp | Arithmetic, clock conventions and physical chronology |
| Reallocate minutes while conserving the total | Cause attribution and consistency with other records |
| Replace missing values with zero | Eligibility and missing-value handling |
| Introduce compensating errors that preserve totals | Whether aggregate checks can conceal changes in membership or individual values |

Compare schema validation, arithmetic checks, cross-record checks, cross-table
reconciliation, independent reconstruction and formal verification. Run
each layer alone and cumulatively on the same cases. Measure detection,
localization, false alarms on known-valid controls, unresolved outcomes,
runtime, memory and replay cost by error type and magnitude.

Separate the number of cases flagged from the number of violated rules.
Use cases as the denominator, stratify by intervention, and compare each
modified case with its untouched counterpart. Count an unchanged pre-existing
warning separately. Hold out entire linked groups to prevent the same aircraft
history or report from appearing on both sides of the evaluation.

Report both the fraction of all injected changes detected and the fraction
detectable under the declared constraints. A valid alternative may be
indistinguishable from the original. A formal proof of a narrow rule may
agree with a simpler checker. Compare their assurance guarantees separately
from their detection rates. Existing anomalies in natural data do not supply
ground-truth labels. Never infer real-world error prevalence from injection
frequencies.

**Output.** A reproducible benchmark showing which checks catch each error
class, the residual blind spots and the cost of independent verification.
Evaluate transfer to TitanSkies, MedCanary and Clinical Trials Verification
only after defining equivalent domain-specific constraints and controls.

## Scope decisions

Keep delay prediction, generic carrier rankings, route optimization and
descriptive congestion studies outside this plan. Study schedule changes
only where they affect the measurement or comparability of punctuality.
Do not infer intentional misreporting, passenger harm or operational causes
from inconsistent records.

The long-term objective is a repeatable, independent check of later releases.
Preserve each revision separately, review changes to reporting definitions
and file layouts, and verify exact coverage before comparing editions.
Any future monitoring, acquisition or expansion beyond the retained data
requires a separate decision.

## Retained evidence

The [published second edition](https://travelcanary.org/research/tc-2026-001/v2/)
and [evidence guide](../v2/README.md) establish the historical baseline.
The [original launch study](../../README.md) used 36 reports and the last
12 flight archives. The later recount covers all 36 flight months. Keep these
scopes distinct when comparing results with [v3](../v3/README.md).

| Retained input | Coverage and use |
|---|---|
| US Department of Transportation (DOT) Air Travel Consumer Reports | 36 monthly PDFs, November 2023 through October 2026. Use flight month, operating carrier and the exact report edition. |
| Bureau of Transportation Statistics (BTS) on-time performance | 36 monthly archives, 21,136,886 flight records, 15 reporting airlines, 503 observed carrier-months. Absent carrier-months have no reported row. |
| Supplementary evidence | Selected aircraft broadcasts (ADS-B), airport and time-zone lookups, dated registration records and earlier checks. Inventory actual coverage before using any subset. |

The flight files have 109 named columns. A field in the header can be blank
or inapplicable on a particular record.

| Field group | Count | Examples |
|---|---:|---|
| Calendar | 6 | Flight date, month, weekday |
| Identity | 5 | Reporting carrier, flight number, tail number |
| Geography | 18 | Origin and destination airports, cities, states and markets |
| Departure | 7 | Scheduled and actual gate times, delay, 15-minute indicator |
| Ground movements | 4 | Taxi out, wheels off, wheels on, taxi in |
| Arrival | 7 | Scheduled and actual arrival, delay, 15-minute indicator |
| Disruption status | 3 | Cancellation flag and code, diversion flag |
| Duration and distance | 6 | Scheduled and actual elapsed time, air time, distance |
| Cause minutes | 5 | Carrier, extreme weather, national airspace system (NAS), security, late aircraft |
| Additional ground time | 3 | First departure, total and longest additional ground time |
| Diversions and returns | 45 | Destination reached, elapsed time, intermediate airports, event times and aircraft identifiers for up to five stops |

There are no passenger counts, fares, itineraries, missed connections,
compensation records, crew assignments or maintenance logs in these files.
The flight records alone do not provide continuous trajectories, detailed
weather, aircraft capacity or definitive swap histories. Keep any result
requiring unavailable evidence unresolved.

### Historical findings that motivate the plan

Use these as historical comparisons and disclose them as prior exposure.
Never force new results to match them. These figures are distinct from the
synthetic fixtures in J1.

| DOT outcome | Operations | Share of 21,136,906 scheduled operations |
|---|---:|---:|
| On time | 16,276,855 | 77.01% |
| At least 15 minutes late, implied by subtraction | 4,488,582 | 21.24% |
| Cancelled | 314,094 | 1.49% |
| Diverted | 57,375 | 0.27% |

The five printed causes sum to 4,488,352 flight equivalents. Their shares
below use that sum as the denominator. One late flight can contribute to
several causes under [BTS proration](https://transtats.bts.gov/ot_delay/ot_delaycause1.asp).

| Printed cause | Flight equivalents | Share |
|---|---:|---:|
| Late aircraft | 1,654,331 | 36.86% |
| Carrier | 1,408,386 | 31.38% |
| NAS | 1,247,330 | 27.79% |
| Extreme weather | 167,955 | 3.74% |
| Security | 10,350 | 0.23% |

- **Rounding.** Of 503 carrier-months, 288 matched exactly, 205 more fit
  ordinary rounding, and 10 failed even at one flight equivalent per cause.
  Nine involved Southwest and one JetBlue. Only Southwest in October 2026
  also failed the separate percentage test. The 21 incompatible decisions
  across three policies represent 10 distinct rows.
- **Attribution.** BTS recorded 4,488,576 late arrivals. Of these, 4,488,393
  had complete nonnegative causes summing to the arrival delay, four had
  missing causes and 179 Southwest records had five explicit zeros despite
  37,375 minutes of delay. Removing those zero records from the target in a
  sensitivity analysis made all nine Southwest rows fit. Their actual
  eligibility remains an open question.
- **Independent reconstruction.** Four of 2,515 individual cause counts
  differed from the complete-case reconstruction by more than half a flight.
  JetBlue in November 2025 had a 37-flight gap. Its printed carrier count
  was 1,412 against approximately 1,448.47 reconstructed flight equivalents.
  Delta in April 2024 accounts for the 20-operation and six-late-arrival
  differences between sources. Check editions before interpreting either case.
- **Return evidence.** The [March–October 2026 subset](../../flight-records.md)
  contains 165 Southwest five-zero records, totaling 33,806 minutes with a
  median of 193 minutes. No comparable five-zero record appeared among
  862,818 late peer records. The [tracking follow-up](../../tracking.md)
  found an airborne-to-ground transition near the origin within the specified
  window for 112 of the 165. Selection on five zeros prevents estimating
  fleet-wide return rates. Code 9 alone cannot establish a return or exemption.
