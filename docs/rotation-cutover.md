# Retrospective April 2026 reporting transition

This exploratory description examines all records, including cancellations and diversions, by reporting carrier, service date, route, and recorded registration suffix. The change date was chosen after inspection. It is not a causal test and suffixes are not verified aircraft identities. The eight island airports are HNL, OGG, KOA, LIH, ITO, JHM, MKK and LNY. The two-airport tracking study and the relabeling scenario have different populations and must not be equated to these totals.

The two-day comparison uses all reporting carriers on April 21 and 22. It reconciles the complete route and suffix counts to the original April ZIP. Compare interisland routes, routes with one island endpoint and routes outside the island set separately.

The published timeline supplies a plausible operational context, not a demonstrated explanation for the tail field. Alaska states that the [single operating certificate and operational call sign began October 29, 2025](https://news.alaskaair.com/company/Alaska-Airlines-and-Hawaiian-Airlines-Reach-Major-Integration-Milestone-A-Single-Operating-Certificate/). DOT independently describes the same certificate in its [April 2026 consumer report](https://www.transportation.gov/sites/dot.gov/files/2026-06/June%202026%20ATCR.pdf). Alaska states that Hawaiian moved to the [shared passenger service system on April 22, 2026](https://news.alaskaair.com/company/alaska-airlines-hawaiian-airlines-transition-to-shared-passenger-service-system-to-deliver-a-more-seamless-guest-experience/); Hawaiian discusses [harmonized flight codes and numbers](https://www.hawaiianairlines.com/content/hawaiian-is-here-to-stay). These sources do not describe the BTS registration field or attribute a correction to the transition. A reporting transformation, fleet assignment or data-revision effect remains a possible alternative; actual aircraft assignments and original submission histories would be needed to distinguish them. Existing selective tracking evidence constrains some cases but does not measure error prevalence over all rows.

Reproduce privately, from the research root, with the frozen source partitions and recovery edition:

```sh
.venv/bin/python -m scripts.rotation_cutover ../travelcanary-data/rotations-v1 ../travelcanary-data/cutover-20261220 ../travelcanary-data/rotation-cutover
.venv/bin/python -m pytest -q tests_py/test_rotation_cutover.py
```

The private output contains daily route/carrier/suffix counts across January–October 2026, flight numbers for AS/HA on the two dates, and a source hash and reconciliation summary. Route aggregation covers all carriers, not just selected controls. The calculation uses the retained partition editions; the original CSV replay independently reconciles only April 21–22, not the remaining dates. The original April ZIP and source digest belong to the same retained edition; this check does not authenticate the producer or reconstruct submission revisions.
