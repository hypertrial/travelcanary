# Static publication

`publication/manifest.json` starts as a draft without numerical claims. Validate it offline with `.venv/bin/python -m aviation.publication`; this works without Git metadata. Candidate and reviewed manifests bind their source URLs and SHA-256 digests, science inputs, links, evidence, figure, and canonical claim metadata. Validation checks these bindings and regenerates the figure and derived rates from the CSV. The committed PNG must match its exact SHA-256 digest. The regenerated chart must match its dimensions and every RGB pixel. PNG compression can differ across platforms, so approval retains the exact candidate image. Validation does not retrieve original sources or prove the provenance of a manifest.

To prepare a candidate, first stage an official study in the private store using the original-source workflow. Run `.venv/bin/python -m aviation.publication --candidate`. This reruns original-source qualification and the independent DuckDB archive cross-check without downloading data. The manifest is marked `candidate`, not reviewed. Inspect the evidence, figure, text and caveat, and obtain owner approval before publication. To record that approval, run `.venv/bin/python -m aviation.publication --approve YYYY-MM-DD`. This rechecks the originals and requires the regenerated claims, sources, inputs and artifacts to match the candidate. A changed candidate requires new review. The date records approval; the command does not obtain it.

The CSV contains monthly explicit-zero counts and eligible late-arrival denominators for Southwest and all reporting peers. The PNG plots the corresponding rates per 1,000, with month and scale labels. Result and alternative text derive from those counts; the example comes from the qualified featured flight. The table also includes missing-cause counts and the number of Southwest zero records with code 9. A return code does not establish actual flight status, and possible air returns may be exempt from cause reporting.

Keep source archives and private study state outside git. A candidate may be reviewed locally in the research repository. Obtain approval before recording it as reviewed and before pushing. After the reviewed research revision is public, import its manifest and figure into the website using `scripts/promote` in the website repository. Only an explicitly reviewed publication can go live. A checksum detects later changes but does not replace source qualification, independent checks or editorial review.

## Include the aircraft tracking investigation

Set `TRAVELCANARY_DATA` to a disposable copy of the qualified study store. Set `TRACKING_ROOT` to the separate private directory containing the [prepared archives](../aviation/adsb/README.md). Check that both directories and `TMPDIR` are on the mounted external SSD. Run the following commands separately, with evidence review and owner approval between them.

```sh
.venv/bin/python -m aviation.publication --candidate --tracking-root "${TRACKING_ROOT:?}"
.venv/bin/python -m aviation.publication --approve YYYY-MM-DD --tracking-root "${TRACKING_ROOT:?}"
```

Both commands recheck the original study and run the indexed replay against the saved comparison. A tracking edition requires the tracking root for regeneration. Each replay creates a new private directory on the SSD. The manifest binds the versioned aggregate counts, two rounded local timelines, monthly comparison, explanatory text, sources and code. Offline validation checks the fixed edition and the aggregate CSV. Only a new approved candidate may change these claims. The prior reviewed edition remains available at its original Git revision.
