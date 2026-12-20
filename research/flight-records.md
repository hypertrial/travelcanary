# Explicit-zero flight records and possible returns

**Question.** Among validated late arrivals, how many records have all five delay-cause fields present and explicitly zero? This is exploratory and separate from the [frozen feasibility question](feasibility.md). BTS Reporting Carrier On-Time Performance archives supply flight records; see [BTS archive](https://www.transtats.bts.gov/PREZIP/) and [source review](../docs/science.md).

**Method.** The recorded denominator uses `ArrDel15=1`, `Cancelled=0`, `Diverted=0` and arrival delay of at least 15 minutes after source and classification checks. The numerator requires five present zero-valued cause fields. Missing causes and possible return-code records are separate counts, and possible returns remain in the recorded rate. A failed or unknown classification makes the rate unavailable. The implementation and feature eligibility checks are in [study.py](../aviation/study.py), with flight checks in [flights.py](../aviation/flights.py). The feature requires matched transition months and its specified witness; absence of a feature is not evidence of zero events.

Flight-level cause allocations are prorated by recorded delay and compared with rounded monthly counts. Complete-case fits are distinct from full reconciliation. Matching four population totals does not prove identical membership. A blank flight number stays blank and must be located using the source row and remaining fields; uniqueness does not establish a distinct physical flight.

Under the conditional AF-to-`DivAirportLandings` mapping, code 9 indicates an ultimately canceled air return. A trip completed after a return may instead qualify as diverted and cause fields may be exempt. The export does not establish actual cancellation, diversion, fault or violation. Check recorded events and chronology against source fields and applicable rules; do not infer them from the code alone.

**Reproduction.** Verify the edition-bound kit as in [replay](../docs/replay.md), then inspect `investigation.json`, per-record evidence and `coverage.json`. Replay checks supplied normalized witnesses; it does not reacquire or reparse original archives. Reproduction from originals is separate and requires the private source files. Report the edition, months, numerator, denominator, missing cases, possible returns and classification status rather than substituting zero for unavailable data.

## March through October 2026

Among 268,927 eligible Southwest late arrivals, 165 had five explicit zeros (0.0614%). All 165 had return code 9. An air-return exemption may apply, so the recorded rate cannot be interpreted as a rate of reporting errors. No eligible Southwest cause vector was missing. Among 862,818 eligible peer records, none had five explicit zeros and one had missing cause data. The [monthly table](../publication/evidence.csv) retains the available denominators.

The 165 records total 33,806 recorded arrival-delay minutes, with a median of 193 minutes. The June 1 WN 247 record from Las Vegas to Santa Ana shows 127 minutes of arrival delay, five zeros and code 9. These fields describe the export and cannot establish the sequence of events.

The displayed monthly cause totals fall short of implied late arrivals by 166 flight equivalents across these eight months. That discrepancy measures rounded aggregates. It is distinct from the 165 individual records. All 40 complete-case cause comparisons fit within half a flight equivalent, which alone cannot establish the agency's calculation.

This pattern was identified within the discovery sample. The comparison is descriptive and cannot establish misconduct, noncompliance, an operational effect or behavior in future months.
