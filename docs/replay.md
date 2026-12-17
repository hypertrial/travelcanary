# Replaying the airline study

Source numbers come from the US Department of Transportation Air Travel Consumer Reports, principally Table 7A. The source links and hashes in each record distinguish a supplied extract from an acquired PDF. A baseline hash covers the CSV only. The MIT license applies to verifier code. Third-party reports and data remain subject to the source terms.

First check the bundle against its external SHA-256 content address. In the unpacked directory, run the following commands on an Apple Silicon Mac with uv, Python 3.12, zstd and the developer tools. Initial setup requires the locked dependencies and Lean 4.35.0. After setup the verifier operates offline.

```sh
shasum -a 256 -c SHA256SUMS
uv sync --frozen
sh scripts/lean-toolchain
.venv/bin/python replay.py
```

Each record covers one operating carrier and month. Keep all records together for kit replay. The verifier reconstructs each monthly comparison group from those records and checks it against every carrier’s evidence. Its three queries test nearest-integer counts, a wider one-unit sensitivity allowance and percentage-point rounding. The verifier recomputes the exact rational bounds, solves fresh SMT queries and invokes the compiled Lean checker on the same-scale integer targets and bounds. Proofs apply to these mathematical models. Raw file extraction, attribution conventions, authenticated provenance and actual flight events require independent checking. Replay does not reacquire flight archives, and aggregated flight checks need the original archive to reproduce from scratch.

See coverage.json for source availability, study.json for matched controls and time windows, and evidence/ for model assumptions, input data, source dates and verdicts. The queries/ subdirectory contains one standalone SMT-LIB file per policy per observation. A SAT result permits the reported figures under the policy. An UNSAT result excludes that combination under the policy. Percentages may be derived from the same counts. A discrepancy alone does not attribute responsibility.

The v2 kit also contains investigation.json. The replay script checks explicit-zero witnesses and reconstructs the featured comparison, including the exact cancellation crossover, from the normalized evidence. This tests the interpretation of supplied values. The separate reproduce command requires archived original PDFs and ZIPs to check their extraction. A synthetic kit describes only generated examples. The Lean bootstrap supports Linux x86-64 and ARM64 as well as Apple Silicon.
