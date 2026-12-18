# Study protocol

Version: v1

This file is the single frozen protocol for the TravelCanary study. The freeze rests on this file's content hash plus git history: the SHA-256 of this file is recorded in `docs/protocol.sha256`, and `make verify` checks that hash before proving the theorems. Any change to this file is a new protocol version with a new hash; earlier versions remain in git history.

## Study question

The one study question is whether nonnegative cause allocations can fit the displayed figures and add to the implied late-arrival total under the three rounding policies.

The implied late-arrival total is scheduled minus on-time, canceled and diverted, under an exhaustive partition of scheduled operations. A fit (SAT) permits the displayed figures under a policy; no fit (UNSAT) excludes a fit under that policy and its assumptions. UNAVAILABLE denotes absent evidence, UNKNOWN is inconclusive, and TIMEOUT and ERROR block publication.

## Rounding policies

The three rounding policies are those in `aviation/verify.py` (`POLICIES`, policy `delay-v1`):

- `counts`: both tie endpoints within half a flight equivalent per cause.
- `wide`: separately within one unit per cause.
- `percentages`: separately within 0.005 percentage points of scheduled operations.

Each cause allocation must be nonnegative, must fit its displayed figure within the policy allowance, and the allocations must add to the implied late-arrival total.

## Frozen window, discovery window and prospective period

- Frozen comparison: November 2023 through October 2026. The frozen comparison spans November 2023 through October 2026 (`PRODUCT_SPEC.md`, Study design).
- Discovery window: January through October 2026 was the original discovery sample (`PRODUCT_SPEC.md`, Study design).
- Prospective period: November 2026 onward is prospective (`PRODUCT_SPEC.md`, Study design: "Treat November 2026 onward as prospective"); `aviation/analysis.py` `study()` likewise starts its prospective period at 2026-11.

The discovery window falls inside the frozen comparison. The prospective period falls after the frozen comparison and is not part of the discovery sample.

## Sensitivity analyses outside the study question

The following are sensitivity analyses. They are outside the one study question above and do not change its policies or verdicts:

- The explicit-zero flight investigation (`aviation/study.py` `finding()`), which examines eligible late flights whose five cause fields are explicitly zero.
- The cancellation-rank sensitivity (`aviation/study.py` `scenario()`; the June sensitivity exercise in `PRODUCT_SPEC.md`), which holds all denominators and peer counts fixed and compares ranks by exact cross multiplication, and whose formal proof covers each hypothetical count through 19.

## Limits

A discrepancy does not identify missing flights, explain a cause, or assign responsibility.

Incompatibility is conditional on the stated assumptions, including the exhaustive partition and the rounding policy in force. It establishes neither missing flights nor responsibility (`aviation/verify.py` `ASSUMPTIONS`; `docs/replay.md`: "A discrepancy alone does not attribute responsibility").
