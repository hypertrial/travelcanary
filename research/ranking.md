# Cancellation-rank sensitivity

**Question.** In the June 2026 exercise, how would Southwest's cancellation rank change if a hypothetical number of its eligible flagged records were added to its cancellation count? This is a sensitivity analysis, not a claim that those records were canceled. It is outside the [frozen feasibility question](feasibility.md).

**Method.** [scenario()](../aviation/study.py) holds scheduled denominators and all peer counts fixed and uses exact fractions to compare rates. It calculates the first integer addition at which the Southwest rate exceeds United's rate, then checks every addition through the affected count for ties or intervening carriers. The scenario is withheld if prerequisites or those checks fail. The formal ranking and sensitivity proofs cover hypothetical additions through 19; see [Lean proofs](../proofs/TravelCanary.lean). Changing a diversion flag alone does not change the cancellation rate.

**Reproduction and limitations.** Verify the edition-bound kit using [replay instructions](../docs/replay.md); `investigation.json` contains the feature and scenario when supported. Report the original counts, denominators, peer group, threshold, rank and edition. The hypothetical holds other values fixed and does not model any real correction, reassignment, operational effect or agency practice. A missing scenario is unavailable, not a zero threshold.

## June 2026 result

Southwest had 744 recorded cancellations among 120,933 scheduled operations, ranking second by lowest cancellation rate. United had 452 among 72,791 and ranked third. With all denominators and peer counts fixed, seven additional hypothetical Southwest cancellations would reverse those two ranks. The exact comparison checks every integer from zero to 19. The 19 records are candidates for the hypothetical exercise only. Nothing here establishes that a cancellation should be added.
