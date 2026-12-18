# Correcting a published claim

Routine refreshes stop when a prior claim changes. Review the changed source edition, calculations, and both results independently before approving a correction. The frozen launch regression remains a separate qualification gate.

For the protected bootstrap environment, set `TRAVELCANARY_CORRECTION_JSON` to a JSON object containing `previous` with the exact current edition digest `candidateDigest` containing the result of `correctionDigest(candidateStudy)` exported by `scripts/hosted-promote.mjs`, and nonempty `explanation`, `sourceChange`, `previousResult`, and `newResult` strings. These are public editorial descriptions. Use the protected bootstrap workflow after owner approval. The publisher compares `previous` to the current pointer, rechecks the pointer ETag, appends the record to a content-addressed log, and carries that history forward. A failed check leaves the pointer untouched. Remove the temporary environment variable after the operation.

Each entry names both immutable editions and records their original and revised dates. Download the linked evidence for each edition to inspect its source hashes and numerical results. A metadata entry describes the reviewed change and does not establish the scientific finding independently.

The digest binds the approved candidate study, including every changed claim and archive provenance. Generated timestamps and derived evidence links are excluded so reproduction can regenerate them. Any substantive change after review requires a new digest and approval.
