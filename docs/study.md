## Question

Whether nonnegative cause allocations can fit the displayed figures and add to the implied late-arrival total (scheduled minus on-time, canceled and diverted) under the three rounding policies `counts`, `wide` and `percentages` in `aviation/verify.py` (`POLICIES`). The explicit-zero flight investigation (`aviation/study.py` `finding()`) and the cancellation-rank sensitivity (`aviation/study.py` `scenario()`) are sensitivity analyses outside this question.

## Frozen protocol

`docs/protocol.md` version v1 is the single frozen protocol, bound by the SHA-256 in `docs/protocol.sha256` plus git history and checked by `make verify`. It binds the frozen comparison of November 2023 through October 2026, the original discovery sample of January through October 2026, and the prospective period from November 2026 onward, exactly as stated in `PRODUCT_SPEC.md` (Study design) and matched by the prospective period starting 2026-11 in `aviation/analysis.py` `study()`.

## Exact arithmetic

`aviation/verify.py` computes exact rational endpoints with `fractions.Fraction` in `exact()` and exact integral endpoints in `interval_query()` after clearing the denominator, with no quantization of inputs. Exact `Fraction` arithmetic is also used in `aviation/analysis.py`, `aviation/study.py`, `aviation/flights.py` (`number()`) and `aviation/record.py`.

## Independent solver

`aviation/verify.py` `smt()` solves each query independently with Z3 (`z3.SolverFor("QF_LRA")`, separate real cause variables, emitted as SMT-LIB). `evaluate()` requires Python, Z3 and Lean to agree, or the status is ERROR (UNAVAILABLE, UNKNOWN, TIMEOUT and ERROR never pass as SAT). The named equivalent cross-check is `aviation/independent.py`, a DuckDB SQL re-aggregation of the flight archives that compares eligible, explicit-zero and return-code totals against the study without using the production flight parser.

## Lean recheck

`proofs/TravelCanary.lean` proves the interval decision procedure (`feasibility`, `feasible_iff_attainable` and the attainability bounds) together with the ranking and sensitivity theorems; `aviation/verify.py` `identity()` binds those theorem names (`PROOF_NAMES`) and the Lean source hash (policy `delay-v1`, Lean 4.35.0). `scripts/lean-toolchain` installs Lean 4.35.0, and `aviation/verify.py` `lean_batch()` invokes the compiled checker on the same-scale integer targets and bounds as an independent recheck of the Python and Z3 verdicts.

## Limits

A discrepancy does not identify missing flights, explain a cause, or assign responsibility. Incompatibility is conditional on the stated assumptions (exhaustive partition, nonnegative allocations, rounding policy); SAT permits the reported figures under a policy and UNSAT excludes that combination under the policy. See `docs/protocol.md` (Limits) and `ASSUMPTIONS` in `aviation/verify.py`.

## Replay

`docs/replay.md` describes offline replay of a bundle: check it against its external SHA-256 content address (`SHA256SUMS`), `uv sync --frozen`, install the Lean toolchain with `scripts/lean-toolchain`, then run `replay.py` (`scripts/replay.py`, shipped in the kit built by `aviation/publish.py` `kit()`). A synthetic kit describes only generated examples. Reproduction from the original PDFs and ZIPs is separate and needs files outside git; replay does not reacquire flight archives.

## Boundary

In git: code (`aviation/`, `scripts/`, `proofs/`) and synthetic fixtures (the synthetic demo kit). Outside git: the original DOT PDFs and BTS flight archives, and the private baseline CSV (hash-pinned; `make baseline` fails without it). Only the curated aggregate publication is versioned. Keep originals, research state and complete editions outside Git (`PRODUCT_SPEC.md`).
