# Lean reference checker

Run `scripts/lean-toolchain` from the repository root. On macOS ARM64 it installs Lean 4.35.0 into the ignored `.tools/lean` directory after verifying the official archive's SHA-256. It compiles the library and executable, then checks the named theorems against an explicit axiom allowlist consisting of `propext`, `Classical.choice` and `Quot.sound`.

The compiled `proofs/.lake/build/bin/canary` reads one query per line from standard input. Each line contains a nonnegative integer target followed by one or more nonnegative integer lower and upper pairs, all expressed on the same exact scale. It prints `sat` if the intervals are well formed and there is an integer selection within them that reaches the target, otherwise `unsat`. Malformed inputs exit nonzero. For rational quantities, callers must choose an exact common integer scale for the target and every bound.

The proof `feasible_iff_attainable` gives an inductive equivalence between the executed interval test and the existence of values meeting every interval and the required sum, for any number of intervals. The library also proves both aggregate rounding-error bounds, additive aggregation, exact rational ordering by cross multiplication for positive denominators, and a gate-time identity. Population conservation follows by induction over a list of four mutually exclusive outcomes, and allocation conservation follows by induction over arbitrarily many rows whose sums each equal the scale. `fractional_ranking` and `fractional_ranking_le` establish strict and non-strict ordering of ratios with positive denominators. It does not prove that source denominators or classifications are correct.

The executable checks an encoded mathematical problem. These proofs do not establish the correctness of parsing, source authentication, classification, population selection, the choice of rounding assumptions or the connection between original observations and the encoded intervals. Independent checks of those boundaries are required.

The pinned bootstrap also supports Linux AMD64 and ARM64. Six further checks cover the incompatibility of a conserved late delay with all-zero minutes, the conditional interpretation of code 9, and June 2026 ranking sensitivity. Run the axiom check for all 18 named theorems. The numerical June proof is specific to the recorded denominators, counts and peer list. It gives no evidence that any flight should be recategorized.

## Alaska registration study

The [private study runner](../docs/alaska-study.md) uses [Model.lean](alaska/Model.lean) to check pair classifications, adverse bounds and feasible transition days. Generated certificates stay in the private edition. The proofs depend on supplied classifications and do not establish aircraft identity.

## Conditional delay bounds

Run `lean Attribution.lean` from this directory. [Attribution.lean](Attribution.lean) proves how excess minutes vary across candidate bounds and why a feasible witness defeats a universal exclusion. The [impact study](../docs/impact-study.md) checks additional examples in its private edition. These proofs assume the supplied observations and model.
