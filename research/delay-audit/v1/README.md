# Delay audit evidence verification

This guide applies to `paper-tc-2026-001-v1`; preparation does not authorize or establish a publication. Review rights, the exact files and both paper packages independently before release. The paper tag is separate from software releases. Freeze these methods and `evidence.sha256` at the reviewed full commit. The historical extractor commit `9304eacab38c9ca5699ba7531dee07d7c2ceb70d` identifies the extractor, not the study adapters: those are bound by the evidence inventory and the separate `STUDY.sha256` inside the ZIP.

From the reviewed checkout, prepare a new candidate directory (Python 3.10+):

```sh
python3 -I -B research/delay-audit/v1/prepare_release.py --evidence /path/evidence.zip --output /path/new-candidate
python3 -I -B research/delay-audit/v1/verify_release.py offline --directory /path/new-candidate --sha256sums-sha256 '<independently-reviewed-SHA256SUMS-digest>'
```

The only candidate release assets are `evidence.zip` and `SHA256SUMS`. The latter contains only the ZIP hash. Store its digest through an independent review channel; a checksum from the same release is not approval. Preparation verifies the extracted inventory and portable replay but does not approve or publish. A failed preparation removes its incomplete candidate directory.

After explicit approval and publication as an immutable release, use the verifier from that reviewed commit, the independently approved commit and digest:

```sh
python3 -I -B research/delay-audit/v1/verify_release.py remote --commit '<full-reviewed-commit>' --sha256sums-sha256 '<independently-reviewed-SHA256SUMS-digest>'
gh release verify paper-tc-2026-001-v1 --repo hypertrial/travelcanary
```

The remote verifier uses unauthenticated public downloads, checks the exact inventory, immutable release and tag, and rechecks them after replay. The hosted manual workflow performs both commands at the supplied commit; pull requests run synthetic offline fixtures only. No job publishes or uploads assets. A missing or failed attestation is not a successful release check.

The aggregate check derives implied late arrivals as scheduled minus on-time, cancelled and diverted, tests whether each set of nonnegative rounded cause intervals can sum to that target, and compares the stored decisions. The exploratory adjustment subtracts the recorded five-zero cases from the implied late-arrival target and repeats the interval test; it is separate from the primary test because it is a hypothetical sensitivity analysis, not a reclassification of flights or an agency calculation. The proration check compares retained reconstructed cause counts with the printed counts. These checks assume the stated classifications and rounding model; agreement does not prove that records represent the same flights or that an agency made an error.

The replay validates the pinned archive inventory, compares four methods byte-for-byte against this checkout and executes `verify.py` and `proration.py` in a fresh extraction. It checks derived evidence, not original acquisition, observation truth, peer review or approval. `check_certificates.py` requires the locked Bettong environment; `compare_recount.py` requires an independent recount. Consult the archive guide for those native and original-source checks. Neither runs in portable CI.
