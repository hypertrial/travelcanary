# TravelCanary aviation v2

TravelCanary helps travelers and journalists check published US airline statistics. The viewer is read only. The worker acquires, checks and stages evidence. Any automatic release must preserve all prior claims, pass the production gate and use an approved revision. Existing v1 local editions remain readable at /legacy.

## Study design

Use flight dates and reporting operating carriers. Official observations require both extractors to agree on DOT Air Travel Consumer Report Table 7A. Check Tables 1A and 6A separately when recognized. Use BTS Reporting Carrier On-Time Performance archives for flight checks. Preserve each source edition, digest and acquisition method. A manual import records operator attestation. An extract cannot establish PDF coverage.

The frozen comparison spans November 2023 through October 2026. January through October 2026 was the original discovery sample. The March through October Southwest pattern, code 9 and ranking sensitivity are exploratory findings. Compare all reporting peers in each month. Treat November 2026 onward as prospective. Require 36 consecutive report months and at least the latest 12 corresponding flight months for launch. Backfill the remaining archives independently.

## Model

Scheduled minus on-time, canceled and diverted gives implied late arrivals under an exhaustive partition. Permit nonnegative allocations adding to that total. Admit both tie endpoints within half a flight equivalent per cause, separately within one unit, and separately within 0.005 percentage points of scheduled operations. Require agreement between exact Python fractions, Z3 real arithmetic and Lean interval decisions. SAT permits a fit and UNSAT excludes one under those assumptions. UNAVAILABLE denotes absent evidence, UNKNOWN is inconclusive, TIMEOUT and ERROR block publication. A cause test is inapplicable for a canceled or diverted record. The frozen protocol for this study is `docs/protocol.md` (v1), bound by `docs/protocol.sha256` and git history.

A blank flight number stays blank. Flag it and use the source row and remaining unique fields to locate the observation. A unique combination of recorded fields does not prove distinct physical flights. Reject duplicate identities and missing dates, carriers, routes or scheduled departure times. A missing number does not determine whether the arrival was on time.

Check flight identity, date, status, 15-minute boundary, elapsed time, delay arithmetic, and cause conservation. Separate missing fields from explicit zeros. Prorate complete cause vectors by recorded delay and compare against the rounded monthly counts. Report complete-case fits separately from full reconciliation. Agreement of the four aggregate population counts cannot establish identical historical membership.

Under the conditional mapping of BTS field AF to DivAirportLandings, a 9 indicates an ultimately canceled air return. A trip completed after a return may instead qualify as diverted, in which case cause fields may be exempt. Do not infer an actual cancellation, diversion, agency calculation, fault or violation from the export. The June sensitivity exercise holds all denominators and peer counts fixed. Compare ranks by exact cross multiplication. The formal proof covers each hypothetical count through 19. Changing the diversion flag alone leaves cancellation rates unchanged.

Directive 41 introduces a sixth cause for 2027. The rule registry records the change. Reject the new export until its actual CSV and PDF layouts and end-to-end evidence have been reviewed and tested.

## Release constraints

Demo, research and official editions remain visibly distinct. Check all immutable artifacts and validate the manifest with the deployed schema before replacing a pointer. Preserve cited editions. A failed refresh retains the last valid edition, with freshness measured from the last successful source check. No automated deletion of originals or cited results. See docs/hosting.md for guarded promotion, spend controls and recovery.

## Flagship acceptance

Use the local TitanSkies b16cd15 dashboard as the read-only design reference. Compare the deployed dashboard separately. Keep a 1060 px centered reading width, dark #07121b ground, #f4f8f9 text, #a4bac8 secondary text, #233642 rules, #ffda60 canary accent and #7ed9ed calculation contrast. Use Manrope for headings and tabular figures, Inter for prose, visible keyboard focus, compact controls and Chicago title case. Pair the recorded and assigned minutes even at 320 px.

    Canary and credit                       About   GitHub
    Where Did the Delay Go?                 Period and frequency
    Arrival delay | Assigned delay          Reporting caveat
    Read the Finding
    Check the Evidence
    Explore Flights
    Source coverage | Last checked          Supporting links

Feature WN 247 LAS–SNA on June 1, 2026 permanently when supported by the edition. Keep monthly selection independent. Publish only values derived from checked records and distinguish research, official and synthetic data throughout. Explain possible exemptions beside the comparison. Use recorded ArrDel15=1, Cancelled=0 and Diverted=0 in a validated, consistently classified population for the monthly denominator. Count exactly five present zero-valued fields. Report missing causes, exclusions and possible air returns separately, retaining possible exemptions in the recorded rate. Never turn an unavailable population into a zero. Distinguish this rate from minutes, rounded monthly gaps and coverage. Derive events only from recorded fields, preserving raw values, chronology uncertainty, source location and rule version.

Share edition-bound selections, filters, expanded sections and pagination. Restrict online search and exports to published flagged records. Keep complete population queries private and local. Retain cited v2 editions and legacy access. Bind new summary, search, trend, detail, replay and revision artifacts to the same publication. Reject changed claims pending explicit review. Reproduce source values with two independent Table 7A field extraction implementations. A reviewed reparse must preserve prior observations. No private originals, research state or generated publications in version control or app bundles.

Verify with scripts/verify-fast, clean scripts/verify and a separate mandatory release suite. Require original-source reproduction and qualification, independent reviews, signed image checks when configured, clean Mac and multiarch Docker exercises, offline demo and replay, rollback, interrupted refresh, budget suspension, protected preview and two scheduled runs including a weekly sweep. Compare 320×568, 390×844, 430×932, 768×1024, 1280×800, 1440×900 and 1920×1080. Require WCAG 2.2 AA, keyboard, touch, 200% zoom and screen-reader review. Target LCP ≤2.5s, interaction and loaded filtering ≤200ms, CLS ≤0.1 and initial compressed study data ≤100 KB. Missing or inconclusive mandatory evidence blocks release. Keep tracking off. Obtain owner approval for claims, repository publication and cutover.

## Responsive reader navigation

All v2 reading pages share the dashboard masthead and footer. Internal reader links retain a cited edition. Record pages keep their contextual return action. A round trip through monthly evidence retains the edition and all filters, including All Airlines when the chart displays one carrier. A direct monthly link defaults to the route’s month and airline. Test both entry paths in Chromium and WebKit. Missing pages provide a route home. Coverage exposes source status and downloads before monthly records. Narrow screens show every monthly metric with its label without sideways scrolling. Missing delays have no unit. These presentation changes preserve the recorded late-arrival denominator, separate return counts, provenance notices and all source values.

Check pinned navigation, keyboard access, recovery and narrow table layout in Playwright. Compare the same research edition at 320, 390, 768 and 1440 pixels and run the clean verification gate.

## Original-source qualification and deployment boundary

Keep the reviewed DOT PDF URL as the primary authority. Request explicit HTML and PDF media types from DOT. Use a wildcard Accept header for BTS, which rejects ZIP-specific negotiation. Use these same headers for diagnostic GETs and conditional reads. Recognize reviewed direct links and combined monthly and year-to-date labels only when the periods agree. Require complete discovery before advancing freshness. Use library copies for comparison only. Never treat catalog retrieval as successful primary discovery, replace a newer revision with an older copy, or silently promote transcriptions. Record source provenance in each citation. Verify failure handling, checksum mismatches, stale editions, real PDF extraction and reconstruction in disposable storage.

Use the separate private hypertrial/travelcanary-vercel wrapper with its travelcanary gitlink pinned to a reviewed application commit. The application is public and the older repository remains private as travelcanary-legacy. Verify the detached submodule before staging a protected preview of that exact tree. No source credentials, originals or live private state belong in build uploads. Verify the SHA, preview protection, status, linked evidence, independent replay and release gates before public cutover.

### Small-screen layout stability

Keep the featured flight and date readable while fonts load at 320 CSS pixels. Reserve space for the open explorer while its data loads. Verify initial layout and delayed touch interactions on the protected official edition against a layout shift target of 0.1.

### Reproduction order

Publish flagged flights in month order, then canonical carrier name order, retaining CSV order within a carrier. Fresh extraction and the validated cache must produce identical ordered records. Check both paths and compare their complete release identities without relaxing the digest.

### Source monitoring before domain cutover

While the status site retains the domain, monitor the public Blob edition directly without credentials. Require an approved revision, a matching manifest digest, official coverage, and a successful source check within 36 hours. A failed or stale publication must fail monitoring. After cutover clear the temporary origin to resume the domain health check. Test live success and rejection of damaged or stale data.
