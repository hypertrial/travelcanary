# TravelCanary aviation v2

TravelCanary helps travelers and journalists check published US airline statistics. The viewer is read only. The worker acquires, checks and stages evidence. Any automatic release must preserve all prior claims, pass the production gate and use an approved revision. Existing v1 local editions remain readable at /legacy.

## Study design

Use flight dates and reporting operating carriers. Official observations require both extractors to agree on DOT Air Travel Consumer Report Table 7A. Check Tables 1A and 6A separately when recognized. Use BTS Reporting Carrier On-Time Performance archives for flight checks. Preserve each source edition, digest and acquisition method. A manual import records operator attestation. An extract cannot establish PDF coverage.

The frozen comparison spans November 2023 through October 2026. January through October 2026 was the original discovery sample. The March through October Southwest pattern, code 9 and ranking sensitivity are exploratory findings. Compare all reporting peers in each month. Treat November 2026 onward as prospective. Require 36 consecutive report months and at least the latest 12 corresponding flight months for launch. Backfill the remaining archives independently.

## Model

Scheduled minus on-time, canceled and diverted gives implied late arrivals under an exhaustive partition. Permit nonnegative allocations adding to that total. Admit both tie endpoints within half a flight equivalent per cause, separately within one unit, and separately within 0.005 percentage points of scheduled operations. Require agreement between exact Python fractions, Z3 real arithmetic and Lean interval decisions. SAT permits a fit and UNSAT excludes one under those assumptions. UNAVAILABLE denotes absent evidence, UNKNOWN is inconclusive, TIMEOUT and ERROR block publication. A cause test is inapplicable for a canceled or diverted record.

A blank flight number stays blank. Flag it and use the source row and remaining unique fields to locate the observation. A unique combination of recorded fields does not prove distinct physical flights. Reject duplicate identities and missing dates, carriers, routes or scheduled departure times. A missing number does not determine whether the arrival was on time.

Check flight identity, date, status, 15-minute boundary, elapsed time, delay arithmetic, and cause conservation. Separate missing fields from explicit zeros. Prorate complete cause vectors by recorded delay and compare against the rounded monthly counts. Report complete-case fits separately from full reconciliation. Agreement of the four aggregate population counts cannot establish identical historical membership.

Under the conditional mapping of BTS field AF to DivAirportLandings, a 9 indicates an ultimately canceled air return. A trip completed after a return may instead qualify as diverted, in which case cause fields may be exempt. Do not infer an actual cancellation, diversion, agency calculation, fault or violation from the export. The June sensitivity exercise holds all denominators and peer counts fixed. Compare ranks by exact cross multiplication. The formal proof covers each hypothetical count through 19. Changing the diversion flag alone leaves cancellation rates unchanged.

Directive 41 introduces a sixth cause for 2027. The rule registry records the change. Reject the new export until its actual CSV and PDF layouts and end-to-end evidence have been reviewed and tested.

## Release constraints

Demo, research and official editions remain visibly distinct. Check all immutable artifacts and validate the manifest with the deployed schema before replacing a pointer. Preserve cited editions. A failed refresh retains the last valid edition, with freshness measured from the last successful source check. No automated deletion of originals or cited results. See docs/hosting.md for guarded promotion, spend controls and recovery.
