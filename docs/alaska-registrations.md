# Alaska–Hawaiian Aircraft Registrations

**Status: Preliminary exploratory investigation · Issued 24 December 2026**

This investigation is separate from the frozen 36-month delay-cause protocol in [protocol.md](protocol.md). It does not amend that protocol or its published results. Raw flight records, tracking traces, and private research editions remain outside Git; this page publishes aggregate counts, methods, and limitations.

## Question

Between January and October 2026, did reported aircraft registrations for Alaska-coded Hawaiian flights systematically carry an Alaska (AS) suffix instead of the Hawaiian (HA) suffix, and did that pattern end abruptly around 22 April 2026?

## Finding

Yes, within the screens stated below. Before 22 April, Hawaiian aircraft repeatedly appeared in BTS records with AS-suffixed registrations. From 22 April, the manufacturer-screen failures disappeared and interisland records flipped from AS to HA suffixes between the adjacent service dates. The processing stage responsible has not been established.

| Screen | Population | Result |
| --- | --- | --- |
| Manufacturer screen | Nonblank Alaska-coded mainland records, including cancellations and diversions | Before 22 April, 7,304 of 13,257 records failed as reported and passed after changing AS to HA. From 22 April, 0 of 22,955 failed. Holding the 22 April registry fixed across the period gives the same 7,304 and 0. |
| Interisland adjacent days | AS reporting carrier, distinct island-airport endpoints, all records | 21 April: 128 AS and 0 HA. 22 April: 0 AS and 133 HA. The two-day totals reconcile exactly to the original April BTS reporting-carrier ZIP. |
| Interisland periods | AS interisland records in the retained January–October partitions | 1 January–21 April: 15,724 AS, 1 HA, and 318 missing tails. 22 April–31 October: 174 AS and 27,110 HA. |
| Tracking agreement | Accepted mainland tracking associations | Changing only flagged suffixes agrees with 1,298 of 1,298 accepted associations; 649 of those records were flagged. Tracking is selective, and the rule was developed from inspected evidence. |
| Dual-suffix ambiguity | Records where both suffixes map to a screened manufacturer | 678 records are dual-plausible. Among 669 eligible dual candidates, the independent evidence permits 0 to 669 assignment errors. These are logical bounds, not an estimated error rate. |
| Monthly-file agreement | April BTS marketing records on Alaska routes | The marketing and reporting files agree on 27,211 nonblank registrations, with 11 blank comparisons. This rules out a change confined to the TravelCanary parser for matched records. Both files can inherit the same upstream data. |

Counts from different populations must not be added. A manufacturer-screen pass does not prove which physical aircraft operated a flight.

## Leading hypothesis

The leading hypothesis is a systematic upstream registration transformation associated with Alaska–Hawaiian integration. Illustratively, a reporting process that reconstructed a registration from a fleet number and the operating-carrier code could turn a Hawaiian registration ending in HA into a same-number AS registration. Because same-number registrations exist under both suffixes, that output could pass a simple validity check while identifying the wrong aircraft.

That reconstruction is only an illustration. No mapping specification has been obtained. The available records cannot distinguish among an airline submission transformation, a temporary fleet-identification mapping, and a later BTS ingestion or normalization step, because those stages can produce identical outputs. Actual fleet reassignment and later data revision also remain possible alternatives, although tracked registration-and-address combinations observed with AS on 21 April and HA on 22 April weaken a simple fleet-replacement explanation if those matches are correct.

The timing is consistent with merger integration. Alaska states that the [single operating certificate and operational call sign began on 29 October 2025](https://news.alaskaair.com/company/Alaska-Airlines-and-Hawaiian-Airlines-Reach-Major-Integration-Milestone-A-Single-Operating-Certificate/) (retrieved 24 December 2026; SHA-256 of retrieved HTML `342db4b60d9636f070d2d3d043b0e6f0e65ec875326a44786a1f73c7150cef2f`). Alaska also states that Hawaiian moved to the [shared passenger service system on 22 April 2026](https://news.alaskaair.com/company/alaska-airlines-hawaiian-airlines-transition-to-shared-passenger-service-system-to-deliver-a-more-seamless-guest-experience/) (retrieved 24 December 2026; SHA-256 of retrieved HTML `4f772c650dc765680808220cc78fa7240c8f91dfdd2b5ddb28fa2761f48dd20d`). Neither announcement describes the BTS registration field or attributes a correction to the passenger-system migration. The change date was selected after inspecting the records, and independent evidence alone still permits multiple candidate switch dates.

## Modeled impact

Correcting the suspected island registrations changed 511 aircraft predecessor relationships in the rotation screen. Five crossed a conditional delay threshold, and joint correction restored the reported predecessor in those five cases, but none retained an evaluable joint bound. On the same 4,899 consistently evaluable records, the reported, island-corrected, and joint scenarios all left 5,262 modeled excess minutes above the cap, with changes on 0 records.

Dated registry snapshots covered only 244 of the 511 Alaska targets. The impact model assumes a causal recorded predecessor and cannot accommodate every aircraft substitution, missing leg, or identity error. No minutes were reassigned.

Accordingly, the study demonstrates no punctuality benefit in this modeled screen. It does not prove that no benefit arose through any pathway, and it provides no evidence of deliberate manipulation.

## Limitations and evidence still needed

- The study is retrospective and exploratory. April 22 was selected after inspecting the series.
- Registry extracts can be incomplete or dated after the flight. Fixed-registry sensitivity checks reduce, but do not eliminate, this concern.
- ADS-B coverage is selective. Shared broadcasts also cannot serve as fully independent operational labels.
- No search record yet has a qualifying independent operational decision: 0 of 2,949 search records are resolved under the current adjudication rules. The prospective validation test has no results.
- A simultaneous fleet-wide switch is an assumption. Staggered or route-specific changes remain possible.
- Lean and Z3 check conditional counts, pair logic, dates, and ambiguity bounds. They do not authenticate a source, establish physical aircraft identity, or attribute responsibility.

The evidence most likely to identify the stage consists of Alaska’s original monthly BTS submissions and revision history, registration-mapping specifications before and after 22 April 2026, historical dispatch and assignment records, and BTS ingestion, validation, and revision logs.

## Reproduction boundary

The public aggregate package is [alaska-evidence.csv](../publication/alaska-evidence.csv), generated and validated by [alaska_publication.py](../aviation/alaska_publication.py). Full reproduction requires the private retained BTS partitions, dated FAA registry extracts, and tracking indexes used in the exploratory editions. The detailed private studies are documented in [alaska-study.md](alaska-study.md), [alaska-followup.md](alaska-followup.md), [alaska-evidence.md](alaska-evidence.md), and [rotation-cutover.md](rotation-cutover.md). Private output directories must never be copied into Git or used as website evidence.
