# Delay Audit Edition 2 Evidence Verification

Use these checks for `paper-tc-2026-001-v2`. The candidate must use the exact edition 1 `evidence.zip`, SHA-256 `cc56964110d2b524f4f66577cb9a20b26098bc7bc2f95b9b92285f9421ec7bc3`. It includes the earlier companion methods and decisions. The edition 1 inventory, methods and portable replay are reused without modification. See [edition 1](../v1/README.md) for scope and limitations; portable replay cannot establish observation truth or original acquisition.

From the reviewed methods checkout, with Python 3.10+:

```sh
python3 -I -B research/delay-audit/v2/prepare_release.py --evidence /path/evidence.zip --output /path/new-candidate
python3 -I -B research/delay-audit/v2/verify_release.py offline --directory /path/new-candidate --sha256sums-sha256 '<independently-reviewed-SHA256SUMS-digest>'
```

The exact candidate assets are `evidence.zip` and `SHA256SUMS`. The checksum list is byte-identical to edition 1, with SHA-256 `f6949705e03b5f46e14b5e0919db8fcb3d402b0a9bbbe9f89c4dd2042d90b67a`. Independently review the commit and checksum, and separately authorize publication. Use the commit and digest recorded in the [paper catalog](../../../PAPERS.md) for a published edition.

After an authorized immutable publication, use the reviewed commit and independently approved checksum:

```sh
python3 -I -B research/delay-audit/v2/verify_release.py remote --commit '<full-reviewed-commit>' --sha256sums-sha256 '<independently-approved-SHA256SUMS-digest>'
gh release verify paper-tc-2026-001-v2 --repo hypertrial/travelcanary
```

The separate workflow runs fixture tests on changes and the public verification and attestation checks only when manually dispatched. It does not publish.
