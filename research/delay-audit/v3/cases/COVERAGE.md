# Coverage

1456 controls, 76 golden units, 21 join cases, 0 open cases.
Verdicts come from `documents/manual.md` and hand arithmetic (`notes.json`). No checker or reader was run, so nothing here
is shown to pass, and the claim that a deletion flips a pair is by design, not by a mutation run.

## Independence

The author printed the equations, filters and radii of `contract.json` while looking for the case format. That is more
than the task allowed. Expected verdicts were taken from the manual, but the choice of probes (for example the lower
bounds C=-1 and D=-1) was informed by the contract.
The worked example was later rewritten by an independent author, after manual sections 25-27, and states rules
(as reported by the operator; the author of these cases has not read it).
Section 27 says it states what the contract does, so cases resting on it are not an independent check of the contract.

## Not pinned

- The derivations of `ambiguous` and `unattributed_minutes` (sections 11, 12): claims read the derived fields, so only a reader check can test them.
- Out-of-definition values of `ambiguous` and `unattributed_minutes`: derived fields, not probed.
- Blank-in-some and blank-in-all (section 27): one summed field per record table, not every field.
- Population rules: which units a claim covers (sections 6, 20; ROWS section 6). A golden unit name carries no population.
- A text that is not a number in a record table: the manual states no verdict (readers stop on it).
- Published whole and minimum conditions are pinned for the first whole field of each table only; minimum zero on one dot field per claim.
- Month codes of the subset filters are swept for WN, OO and F9, carrier codes for 2026-05 and 2025-09. Not every carrier with every month.
- Carrier lists of `southwest-gap-sum`: one row per carrier is present, but no case drops one code at a time.
- Joins: `joins.json` is not a Bettong format. The join is a gate over a run, not a verdict; it needs a harness that does not exist here. Each case checks one link (the total's other record tables have no members). Study level is built for `cms_zero` only.

## Claim by term or condition

Names are controls in `controls.json`, without the claim prefix.

| claim | term or condition | case A | case B |
| --- | --- | --- | --- |
| boundary-two-flights | term dot.scheduled | base (SAT) | term-scheduled (UNSAT) |
| boundary-two-flights | term dot.on_time | base (SAT) | term-on_time (UNSAT) |
| boundary-two-flights | term dot.cancelled | base (SAT) | term-cancelled (UNSAT) |
| boundary-two-flights | term dot.diverted | base (SAT) | term-diverted (UNSAT) |
| boundary-two-flights | term dot.carrier_delay | base (SAT) | term-carrier_delay (UNSAT) |
| boundary-two-flights | term dot.weather | base (SAT) | term-weather (UNSAT) |
| boundary-two-flights | term dot.nas | base (SAT) | term-nas (UNSAT) |
| boundary-two-flights | term dot.security | base (SAT) | term-security (UNSAT) |
| boundary-two-flights | term dot.late_aircraft | base (SAT) | term-late_aircraft (UNSAT) |
| boundary-two-flights | exact counts (no tolerance) | base (SAT) | half (UNSAT) |
| boundary-two-flights | exact counts below | base (SAT) | one-short (UNSAT) |
| boundary-two-flights | presence dot.scheduled | base (SAT) | blank-dot-scheduled (UNAVAILABLE) |
| boundary-two-flights | presence dot.on_time | base (SAT) | blank-dot-on_time (UNAVAILABLE) |
| boundary-two-flights | presence dot.cancelled | base (SAT) | blank-dot-cancelled (UNAVAILABLE) |
| boundary-two-flights | presence dot.diverted | base (SAT) | blank-dot-diverted (UNAVAILABLE) |
| boundary-two-flights | presence dot.carrier_delay | base (SAT) | blank-dot-carrier_delay (UNAVAILABLE) |
| boundary-two-flights | presence dot.weather | base (SAT) | blank-dot-weather (UNAVAILABLE) |
| boundary-two-flights | presence dot.nas | base (SAT) | blank-dot-nas (UNAVAILABLE) |
| boundary-two-flights | presence dot.security | base (SAT) | blank-dot-security (UNAVAILABLE) |
| boundary-two-flights | presence dot.late_aircraft | base (SAT) | blank-dot-late_aircraft (UNAVAILABLE) |
| boundary-two-flights | one dot row present | base (SAT) | norow-dot (UNAVAILABLE) |
| boundary-two-flights | dot row not repeated | base (SAT) | repeat-dot (UNKNOWN) |
| boundary-two-flights | dot.scheduled is a number | base (SAT) | text-dot (UNAVAILABLE) |
| boundary-two-flights | dot.scheduled whole | base (SAT) | frac-dot (UNKNOWN) |
| boundary-two-flights | dot minimum zero | base (SAT) | negative-dot (UNKNOWN) |
| boundary-two-flights | the constant 10 | base (SAT) | no-ten (UNSAT) |
| cancelled-match | term cm_counts.cancelled | base (SAT) | term-cm-counts-cancelled (UNSAT) |
| cancelled-match | term dot.cancelled | base (SAT) | term-dot-cancelled (UNSAT) |
| cancelled-match | presence cm_counts.cancelled | base (SAT) | blank-cm_counts-cancelled (UNAVAILABLE) |
| cancelled-match | one cm_counts row present | base (SAT) | norow-cm_counts (UNAVAILABLE) |
| cancelled-match | cm_counts row not repeated | base (SAT) | repeat-cm_counts (UNKNOWN) |
| cancelled-match | cm_counts.cancelled is a number | base (SAT) | text-cm_counts (UNAVAILABLE) |
| cancelled-match | presence dot.cancelled | base (SAT) | blank-dot-cancelled (UNAVAILABLE) |
| cancelled-match | one dot row present | base (SAT) | norow-dot (UNAVAILABLE) |
| cancelled-match | dot row not repeated | base (SAT) | repeat-dot (UNKNOWN) |
| cancelled-match | dot.cancelled is a number | base (SAT) | text-dot (UNAVAILABLE) |
| cancelled-match | cm_counts.cancelled whole | base (SAT) | frac-cm_counts (UNKNOWN) |
| cancelled-match | dot.cancelled whole | base (SAT) | frac-dot (UNKNOWN) |
| cancelled-match | dot minimum zero | base (SAT) | negative-dot (UNKNOWN) |
| case-delta | case.scheduled = dot.scheduled | base (SAT) | case-scheduled-is-dot-scheduled (UNSAT) |
| case-delta | dot.scheduled = outcomes + case.late | base (SAT) | dot-scheduled-is-outcomes---case-late (UNSAT) |
| case-delta | case.bts_rows = cm_counts.rows | base (SAT) | case-bts-rows-is-cm-counts-rows (UNSAT) |
| case-delta | case.bts_late = cm_late.late_arrivals | base (SAT) | case-bts-late-is-cm-late-late-arrivals (UNSAT) |
| case-delta | case.scheduled = bts_rows + rows_diff | base (SAT) | case-scheduled-is-bts-rows---rows-diff (UNSAT) |
| case-delta | case.late = bts_late + late_diff | base (SAT) | case-late-is-bts-late---late-diff (UNSAT) |
| case-delta | presence case.scheduled | base (SAT) | blank-case-scheduled (UNAVAILABLE) |
| case-delta | presence case.late | base (SAT) | blank-case-late (UNAVAILABLE) |
| case-delta | presence case.bts_rows | base (SAT) | blank-case-bts_rows (UNAVAILABLE) |
| case-delta | presence case.bts_late | base (SAT) | blank-case-bts_late (UNAVAILABLE) |
| case-delta | presence case.rows_diff | base (SAT) | blank-case-rows_diff (UNAVAILABLE) |
| case-delta | presence case.late_diff | base (SAT) | blank-case-late_diff (UNAVAILABLE) |
| case-delta | one case row present | base (SAT) | norow-case (UNAVAILABLE) |
| case-delta | case row not repeated | base (SAT) | repeat-case (UNKNOWN) |
| case-delta | case.scheduled is a number | base (SAT) | text-case (UNAVAILABLE) |
| case-delta | presence dot.scheduled | base (SAT) | blank-dot-scheduled (UNAVAILABLE) |
| case-delta | presence dot.on_time | base (SAT) | blank-dot-on_time (UNAVAILABLE) |
| case-delta | presence dot.cancelled | base (SAT) | blank-dot-cancelled (UNAVAILABLE) |
| case-delta | presence dot.diverted | base (SAT) | blank-dot-diverted (UNAVAILABLE) |
| case-delta | one dot row present | base (SAT) | norow-dot (UNAVAILABLE) |
| case-delta | dot row not repeated | base (SAT) | repeat-dot (UNKNOWN) |
| case-delta | dot.scheduled is a number | base (SAT) | text-dot (UNAVAILABLE) |
| case-delta | presence cm_counts.rows | base (SAT) | blank-cm_counts-rows (UNAVAILABLE) |
| case-delta | one cm_counts row present | base (SAT) | norow-cm_counts (UNAVAILABLE) |
| case-delta | cm_counts row not repeated | base (SAT) | repeat-cm_counts (UNKNOWN) |
| case-delta | cm_counts.rows is a number | base (SAT) | text-cm_counts (UNAVAILABLE) |
| case-delta | presence cm_late.late_arrivals | base (SAT) | blank-cm_late-late_arrivals (UNAVAILABLE) |
| case-delta | one cm_late row present | base (SAT) | norow-cm_late (UNAVAILABLE) |
| case-delta | cm_late row not repeated | base (SAT) | repeat-cm_late (UNKNOWN) |
| case-delta | cm_late.late_arrivals is a number | base (SAT) | text-cm_late (UNAVAILABLE) |
| case-delta | case.scheduled whole | base (SAT) | frac-case (UNKNOWN) |
| case-delta | dot.scheduled whole | base (SAT) | frac-dot (UNKNOWN) |
| case-delta | dot minimum zero | base (SAT) | negative-dot (UNKNOWN) |
| case-delta | cm_counts.rows whole | base (SAT) | frac-cm_counts (UNKNOWN) |
| case-delta | cm_late.late_arrivals whole | base (SAT) | frac-cm_late (UNKNOWN) |
| case-jetblue | case.scheduled = dot.scheduled | base (SAT) | case-scheduled-is-dot-scheduled (UNSAT) |
| case-jetblue | case.on_time = dot.on_time | base (SAT) | case-on-time-is-dot-on-time (UNSAT) |
| case-jetblue | case.cancelled = dot.cancelled | base (SAT) | case-cancelled-is-dot-cancelled (UNSAT) |
| case-jetblue | case.diverted = dot.diverted | base (SAT) | case-diverted-is-dot-diverted (UNSAT) |
| case-jetblue | dot.scheduled = outcomes + case.late | base (SAT) | dot-scheduled-is-outcomes---case-late (UNSAT) |
| case-jetblue | case.late = cm_late.late_arrivals | base (SAT) | case-late-is-cm-late-late-arrivals (UNSAT) |
| case-jetblue | presence case.scheduled | base (SAT) | blank-case-scheduled (UNAVAILABLE) |
| case-jetblue | presence case.on_time | base (SAT) | blank-case-on_time (UNAVAILABLE) |
| case-jetblue | presence case.cancelled | base (SAT) | blank-case-cancelled (UNAVAILABLE) |
| case-jetblue | presence case.diverted | base (SAT) | blank-case-diverted (UNAVAILABLE) |
| case-jetblue | presence case.late | base (SAT) | blank-case-late (UNAVAILABLE) |
| case-jetblue | one case row present | base (SAT) | norow-case (UNAVAILABLE) |
| case-jetblue | case row not repeated | base (SAT) | repeat-case (UNKNOWN) |
| case-jetblue | case.scheduled is a number | base (SAT) | text-case (UNAVAILABLE) |
| case-jetblue | presence dot.scheduled | base (SAT) | blank-dot-scheduled (UNAVAILABLE) |
| case-jetblue | presence dot.on_time | base (SAT) | blank-dot-on_time (UNAVAILABLE) |
| case-jetblue | presence dot.cancelled | base (SAT) | blank-dot-cancelled (UNAVAILABLE) |
| case-jetblue | presence dot.diverted | base (SAT) | blank-dot-diverted (UNAVAILABLE) |
| case-jetblue | one dot row present | base (SAT) | norow-dot (UNAVAILABLE) |
| case-jetblue | dot row not repeated | base (SAT) | repeat-dot (UNKNOWN) |
| case-jetblue | dot.scheduled is a number | base (SAT) | text-dot (UNAVAILABLE) |
| case-jetblue | presence cm_late.late_arrivals | base (SAT) | blank-cm_late-late_arrivals (UNAVAILABLE) |
| case-jetblue | one cm_late row present | base (SAT) | norow-cm_late (UNAVAILABLE) |
| case-jetblue | cm_late row not repeated | base (SAT) | repeat-cm_late (UNKNOWN) |
| case-jetblue | cm_late.late_arrivals is a number | base (SAT) | text-cm_late (UNAVAILABLE) |
| case-jetblue | case.scheduled whole | base (SAT) | frac-case (UNKNOWN) |
| case-jetblue | dot.scheduled whole | base (SAT) | frac-dot (UNKNOWN) |
| case-jetblue | dot minimum zero | base (SAT) | negative-dot (UNKNOWN) |
| case-jetblue | cm_late.late_arrivals whole | base (SAT) | frac-cm_late (UNKNOWN) |
| case-range | range_low + half = S*pct/100 | base (SAT) | range-low---half-is-S-pct-100 (UNSAT) |
| case-range | range_high = S*pct/100 + half | base (SAT) | range-high-is-S-pct-100---half (UNSAT) |
| case-range | presence case.range_low | base (SAT) | blank-case-range_low (UNAVAILABLE) |
| case-range | presence case.range_high | base (SAT) | blank-case-range_high (UNAVAILABLE) |
| case-range | one case row present | base (SAT) | norow-case (UNAVAILABLE) |
| case-range | case row not repeated | base (SAT) | repeat-case (UNKNOWN) |
| case-range | case.range_low is a number | base (SAT) | text-case (UNAVAILABLE) |
| case-range | presence dot.scheduled | base (SAT) | blank-dot-scheduled (UNAVAILABLE) |
| case-range | presence dot.carrier_delay | base (SAT) | blank-dot-carrier_delay (UNAVAILABLE) |
| case-range | presence dot.carrier_delay_pct | base (SAT) | blank-dot-carrier_delay_pct (UNAVAILABLE) |
| case-range | one dot row present | base (SAT) | norow-dot (UNAVAILABLE) |
| case-range | dot row not repeated | base (SAT) | repeat-dot (UNKNOWN) |
| case-range | dot.scheduled is a number | base (SAT) | text-dot (UNAVAILABLE) |
| case-range | dot.scheduled whole | base (SAT) | frac-dot (UNKNOWN) |
| case-range | dot minimum zero | base (SAT) | negative-dot (UNKNOWN) |
| case-range | range_low >= carrier_delay + 1/2 | on-half (SAT) | over-half (UNSAT) |
| case-southwest | case.scheduled = dot.scheduled | base (SAT) | case-scheduled-is-dot-scheduled (UNSAT) |
| case-southwest | case.on_time = dot.on_time | base (SAT) | case-on-time-is-dot-on-time (UNSAT) |
| case-southwest | case.cancelled = dot.cancelled | base (SAT) | case-cancelled-is-dot-cancelled (UNSAT) |
| case-southwest | case.diverted = dot.diverted | base (SAT) | case-diverted-is-dot-diverted (UNSAT) |
| case-southwest | dot.scheduled = outcomes + case.late | base (SAT) | dot-scheduled-is-outcomes---case-late (UNSAT) |
| case-southwest | case.pct_sum = five percentages | base (SAT) | case-pct-sum-is-five-percentages (UNSAT) |
| case-southwest | case.pct_upper = pct_sum + 0.025 | base (SAT) | case-pct-upper-is-pct-sum---0-025 (UNSAT) |
| case-southwest | case.pct_centre = sum S*pct/100 | base (SAT) | case-pct-centre-is-sum-S-pct-100 (UNSAT) |
| case-southwest | case.late = S*upper/100 + shortfall | base (SAT) | case-late-is-S-upper-100---shortfall (UNSAT) |
| case-southwest | case.late = late_pct*S/100 | base (SAT) | case-late-is-late-pct-S-100 (UNSAT) |
| case-southwest | presence case.scheduled | base (SAT) | blank-case-scheduled (UNAVAILABLE) |
| case-southwest | presence case.on_time | base (SAT) | blank-case-on_time (UNAVAILABLE) |
| case-southwest | presence case.cancelled | base (SAT) | blank-case-cancelled (UNAVAILABLE) |
| case-southwest | presence case.diverted | base (SAT) | blank-case-diverted (UNAVAILABLE) |
| case-southwest | presence case.late | base (SAT) | blank-case-late (UNAVAILABLE) |
| case-southwest | presence case.late_pct | base (SAT) | blank-case-late_pct (UNAVAILABLE) |
| case-southwest | presence case.pct_sum | base (SAT) | blank-case-pct_sum (UNAVAILABLE) |
| case-southwest | presence case.pct_upper | base (SAT) | blank-case-pct_upper (UNAVAILABLE) |
| case-southwest | presence case.pct_centre | base (SAT) | blank-case-pct_centre (UNAVAILABLE) |
| case-southwest | presence case.shortfall | base (SAT) | blank-case-shortfall (UNAVAILABLE) |
| case-southwest | one case row present | base (SAT) | norow-case (UNAVAILABLE) |
| case-southwest | case row not repeated | base (SAT) | repeat-case (UNKNOWN) |
| case-southwest | case.scheduled is a number | base (SAT) | text-case (UNAVAILABLE) |
| case-southwest | presence dot.scheduled | base (SAT) | blank-dot-scheduled (UNAVAILABLE) |
| case-southwest | presence dot.on_time | base (SAT) | blank-dot-on_time (UNAVAILABLE) |
| case-southwest | presence dot.cancelled | base (SAT) | blank-dot-cancelled (UNAVAILABLE) |
| case-southwest | presence dot.diverted | base (SAT) | blank-dot-diverted (UNAVAILABLE) |
| case-southwest | presence dot.carrier_delay_pct | base (SAT) | blank-dot-carrier_delay_pct (UNAVAILABLE) |
| case-southwest | presence dot.weather_pct | base (SAT) | blank-dot-weather_pct (UNAVAILABLE) |
| case-southwest | presence dot.nas_pct | base (SAT) | blank-dot-nas_pct (UNAVAILABLE) |
| case-southwest | presence dot.security_pct | base (SAT) | blank-dot-security_pct (UNAVAILABLE) |
| case-southwest | presence dot.late_aircraft_pct | base (SAT) | blank-dot-late_aircraft_pct (UNAVAILABLE) |
| case-southwest | one dot row present | base (SAT) | norow-dot (UNAVAILABLE) |
| case-southwest | dot row not repeated | base (SAT) | repeat-dot (UNKNOWN) |
| case-southwest | dot.scheduled is a number | base (SAT) | text-dot (UNAVAILABLE) |
| case-southwest | case.scheduled whole | base (SAT) | frac-case (UNKNOWN) |
| case-southwest | dot.scheduled whole | base (SAT) | frac-dot (UNKNOWN) |
| case-southwest | dot minimum zero | base (SAT) | negative-dot (UNKNOWN) |
| case-southwest | late_pct allowance upper end | edge-low-print (SAT) | edge-two-below (UNSAT) |
| case-southwest | late_pct allowance lower end | edge-high-print (SAT) | edge-two-above (UNSAT) |
| case-substitute | term dot.scheduled | base (SAT) | term-dot-scheduled (UNSAT) |
| case-substitute | term dot.on_time | base (SAT) | term-dot-on-time (UNSAT) |
| case-substitute | term dot.cancelled | base (SAT) | term-dot-cancelled (UNSAT) |
| case-substitute | term dot.diverted | base (SAT) | term-dot-diverted (UNSAT) |
| case-substitute | term dot.weather | base (SAT) | term-dot-weather (UNSAT) |
| case-substitute | term dot.nas | base (SAT) | term-dot-nas (UNSAT) |
| case-substitute | term dot.security | base (SAT) | term-dot-security (UNSAT) |
| case-substitute | term dot.late_aircraft | base (SAT) | term-dot-late-aircraft (UNSAT) |
| case-substitute | term case.substitute | base (SAT) | term-case-substitute (UNSAT) |
| case-substitute | term case.new_gap | base (SAT) | term-case-new-gap (UNSAT) |
| case-substitute | presence case.substitute | base (SAT) | blank-case-substitute (UNAVAILABLE) |
| case-substitute | presence case.new_gap | base (SAT) | blank-case-new_gap (UNAVAILABLE) |
| case-substitute | one case row present | base (SAT) | norow-case (UNAVAILABLE) |
| case-substitute | case row not repeated | base (SAT) | repeat-case (UNKNOWN) |
| case-substitute | case.substitute is a number | base (SAT) | text-case (UNAVAILABLE) |
| case-substitute | presence dot.scheduled | base (SAT) | blank-dot-scheduled (UNAVAILABLE) |
| case-substitute | presence dot.on_time | base (SAT) | blank-dot-on_time (UNAVAILABLE) |
| case-substitute | presence dot.cancelled | base (SAT) | blank-dot-cancelled (UNAVAILABLE) |
| case-substitute | presence dot.diverted | base (SAT) | blank-dot-diverted (UNAVAILABLE) |
| case-substitute | presence dot.weather | base (SAT) | blank-dot-weather (UNAVAILABLE) |
| case-substitute | presence dot.nas | base (SAT) | blank-dot-nas (UNAVAILABLE) |
| case-substitute | presence dot.security | base (SAT) | blank-dot-security (UNAVAILABLE) |
| case-substitute | presence dot.late_aircraft | base (SAT) | blank-dot-late_aircraft (UNAVAILABLE) |
| case-substitute | one dot row present | base (SAT) | norow-dot (UNAVAILABLE) |
| case-substitute | dot row not repeated | base (SAT) | repeat-dot (UNKNOWN) |
| case-substitute | dot.scheduled is a number | base (SAT) | text-dot (UNAVAILABLE) |
| case-substitute | case.substitute whole | base (SAT) | frac-case (UNKNOWN) |
| case-substitute | dot.scheduled whole | base (SAT) | frac-dot (UNKNOWN) |
| case-substitute | dot minimum zero | base (SAT) | negative-dot (UNKNOWN) |
| case-substitute | printed carrier_delay left out | carrier-blank (SAT) | carrier-included (UNSAT) |
| case-table4 | case.carrier_delay = dot.carrier_delay | base (SAT) | case-carrier-delay-is-dot-carrier-delay (UNSAT) |
| case-table4 | case.weather = dot.weather | base (SAT) | case-weather-is-dot-weather (UNSAT) |
| case-table4 | case.nas = dot.nas | base (SAT) | case-nas-is-dot-nas (UNSAT) |
| case-table4 | case.security = dot.security | base (SAT) | case-security-is-dot-security (UNSAT) |
| case-table4 | case.late_aircraft = dot.late_aircraft | base (SAT) | case-late-aircraft-is-dot-late-aircraft (UNSAT) |
| case-table4 | case.carrier_delay_pct = dot.carrier_delay_pct | base (SAT) | case-carrier-delay-pct-is-dot-carrier-delay-pct (UNSAT) |
| case-table4 | case.weather_pct = dot.weather_pct | base (SAT) | case-weather-pct-is-dot-weather-pct (UNSAT) |
| case-table4 | case.nas_pct = dot.nas_pct | base (SAT) | case-nas-pct-is-dot-nas-pct (UNSAT) |
| case-table4 | case.security_pct = dot.security_pct | base (SAT) | case-security-pct-is-dot-security-pct (UNSAT) |
| case-table4 | case.late_aircraft_pct = dot.late_aircraft_pct | base (SAT) | case-late-aircraft-pct-is-dot-late-aircraft-pct (UNSAT) |
| case-table4 | cause_sum = five counts | base (SAT) | cause-sum-is-five-counts (UNSAT) |
| case-table4 | pct_sum = five percentages | base (SAT) | pct-sum-is-five-percentages (UNSAT) |
| case-table4 | presence case.carrier_delay | base (SAT) | blank-case-carrier_delay (UNAVAILABLE) |
| case-table4 | presence case.weather | base (SAT) | blank-case-weather (UNAVAILABLE) |
| case-table4 | presence case.nas | base (SAT) | blank-case-nas (UNAVAILABLE) |
| case-table4 | presence case.security | base (SAT) | blank-case-security (UNAVAILABLE) |
| case-table4 | presence case.late_aircraft | base (SAT) | blank-case-late_aircraft (UNAVAILABLE) |
| case-table4 | presence case.carrier_delay_pct | base (SAT) | blank-case-carrier_delay_pct (UNAVAILABLE) |
| case-table4 | presence case.weather_pct | base (SAT) | blank-case-weather_pct (UNAVAILABLE) |
| case-table4 | presence case.nas_pct | base (SAT) | blank-case-nas_pct (UNAVAILABLE) |
| case-table4 | presence case.security_pct | base (SAT) | blank-case-security_pct (UNAVAILABLE) |
| case-table4 | presence case.late_aircraft_pct | base (SAT) | blank-case-late_aircraft_pct (UNAVAILABLE) |
| case-table4 | presence case.cause_sum | base (SAT) | blank-case-cause_sum (UNAVAILABLE) |
| case-table4 | presence case.pct_sum | base (SAT) | blank-case-pct_sum (UNAVAILABLE) |
| case-table4 | one case row present | base (SAT) | norow-case (UNAVAILABLE) |
| case-table4 | case row not repeated | base (SAT) | repeat-case (UNKNOWN) |
| case-table4 | case.carrier_delay is a number | base (SAT) | text-case (UNAVAILABLE) |
| case-table4 | presence dot.carrier_delay | base (SAT) | blank-dot-carrier_delay (UNAVAILABLE) |
| case-table4 | presence dot.weather | base (SAT) | blank-dot-weather (UNAVAILABLE) |
| case-table4 | presence dot.nas | base (SAT) | blank-dot-nas (UNAVAILABLE) |
| case-table4 | presence dot.security | base (SAT) | blank-dot-security (UNAVAILABLE) |
| case-table4 | presence dot.late_aircraft | base (SAT) | blank-dot-late_aircraft (UNAVAILABLE) |
| case-table4 | presence dot.carrier_delay_pct | base (SAT) | blank-dot-carrier_delay_pct (UNAVAILABLE) |
| case-table4 | presence dot.weather_pct | base (SAT) | blank-dot-weather_pct (UNAVAILABLE) |
| case-table4 | presence dot.nas_pct | base (SAT) | blank-dot-nas_pct (UNAVAILABLE) |
| case-table4 | presence dot.security_pct | base (SAT) | blank-dot-security_pct (UNAVAILABLE) |
| case-table4 | presence dot.late_aircraft_pct | base (SAT) | blank-dot-late_aircraft_pct (UNAVAILABLE) |
| case-table4 | one dot row present | base (SAT) | norow-dot (UNAVAILABLE) |
| case-table4 | dot row not repeated | base (SAT) | repeat-dot (UNKNOWN) |
| case-table4 | dot.carrier_delay is a number | base (SAT) | text-dot (UNAVAILABLE) |
| case-table4 | case.cause_sum whole | base (SAT) | frac-case (UNKNOWN) |
| case-table4 | dot minimum zero | base (SAT) | negative-dot (UNKNOWN) |
| case-yx | case.ambiguous = cm_counts.ambiguous_outcome | base (SAT) | case-ambiguous-is-cm-counts-ambiguous-outcome (UNSAT) |
| case-yx | presence case.ambiguous | base (SAT) | blank-case-ambiguous (UNAVAILABLE) |
| case-yx | one case row present | base (SAT) | norow-case (UNAVAILABLE) |
| case-yx | case row not repeated | base (SAT) | repeat-case (UNKNOWN) |
| case-yx | case.ambiguous is a number | base (SAT) | text-case (UNAVAILABLE) |
| case-yx | presence cm_counts.ambiguous_outcome | base (SAT) | blank-cm_counts-ambiguous_outcome (UNAVAILABLE) |
| case-yx | one cm_counts row present | base (SAT) | norow-cm_counts (UNAVAILABLE) |
| case-yx | cm_counts row not repeated | base (SAT) | repeat-cm_counts (UNKNOWN) |
| case-yx | cm_counts.ambiguous_outcome is a number | base (SAT) | text-cm_counts (UNAVAILABLE) |
| case-yx | case.ambiguous whole | base (SAT) | frac-case (UNKNOWN) |
| case-yx | cm_counts.ambiguous_outcome whole | base (SAT) | frac-cm_counts (UNKNOWN) |
| cm-counts | equation rows: published | base (SAT) | pub-rows (UNSAT) |
| cm-counts | equation rows: sum over every day | base (SAT) | day-rows (UNSAT) |
| cm-counts | equation ambiguous_outcome: published | base (SAT) | pub-ambiguous_outcome (UNSAT) |
| cm-counts | equation ambiguous_outcome: sum over every day | base (SAT) | day-ambiguous_outcome (UNSAT) |
| cm-counts | equation cancelled: published | base (SAT) | pub-cancelled (UNSAT) |
| cm-counts | equation cancelled: sum over every day | base (SAT) | day-cancelled (UNSAT) |
| cm-counts | equation diverted: published | base (SAT) | pub-diverted (UNSAT) |
| cm-counts | equation diverted: sum over every day | base (SAT) | day-diverted (UNSAT) |
| cm-counts | presence cm_counts.rows | base (SAT) | blank-cm_counts-rows (UNAVAILABLE) |
| cm-counts | presence cm_counts.ambiguous_outcome | base (SAT) | blank-cm_counts-ambiguous_outcome (UNAVAILABLE) |
| cm-counts | presence cm_counts.cancelled | base (SAT) | blank-cm_counts-cancelled (UNAVAILABLE) |
| cm-counts | presence cm_counts.diverted | base (SAT) | blank-cm_counts-diverted (UNAVAILABLE) |
| cm-counts | one cm_counts row present | base (SAT) | norow-cm_counts (UNAVAILABLE) |
| cm-counts | cm_counts row not repeated | base (SAT) | repeat-cm_counts (UNKNOWN) |
| cm-counts | cm_counts.rows is a number | base (SAT) | text-cm_counts (UNAVAILABLE) |
| cm-counts | cm_counts.rows whole | base (SAT) | frac-cm_counts (UNKNOWN) |
| cm-counts | section 27: blank-some | base (SAT) | blank-some (UNKNOWN) |
| cm-counts | section 27: blank-all | base (SAT) | blank-all (UNAVAILABLE) |
| cm-counts | section 27: no-records | base (SAT) | no-records (UNAVAILABLE) |
| cm-late | equation late_arrivals: published | base (SAT) | pub-late_arrivals (UNSAT) |
| cm-late | equation late_arrivals: sum over every day | base (SAT) | day-late_arrivals (UNSAT) |
| cm-late | equation late_code_9: published | base (SAT) | pub-late_code_9 (UNSAT) |
| cm-late | equation late_code_9: sum over every day | base (SAT) | day-late_code_9 (UNSAT) |
| cm-late | equation late_missing_any_cause: published | base (SAT) | pub-late_missing_any_cause (UNSAT) |
| cm-late | equation late_missing_any_cause: sum over every day | base (SAT) | day-late_missing_any_cause (UNSAT) |
| cm-late | equation late_cause_conserving: published | base (SAT) | pub-late_cause_conserving (UNSAT) |
| cm-late | equation late_cause_conserving: sum over every day | base (SAT) | day-late_cause_conserving (UNSAT) |
| cm-late | wn_window_late: carrier WN | wn_window_late-in-WN-2026-05 (SAT) | wn_window_late-claimed-out-AA-2026-05 (UNSAT) |
| cm-late | wn_window_late: carrier WN (dropped when inside) | wn_window_late-in-WN-2026-05 (SAT) | wn_window_late-zero-in-WN-2026-05 (UNSAT) |
| cm-late | wn_window_late: window from 2026-03 | wn_window_late-in-WN-2026-03 (SAT) | wn_window_late-claimed-out-WN-2026-02 (UNSAT) |
| cm-late | wn_window_late: window from 2026-03 (dropped when inside) | wn_window_late-in-WN-2026-03 (SAT) | wn_window_late-zero-in-WN-2026-03 (UNSAT) |
| cm-late | wn_window_late: window through 2026-10 | wn_window_late-in-WN-2026-10 (SAT) | wn_window_late-claimed-out-WN-2025-10 (UNSAT) |
| cm-late | wn_window_late: window through 2026-10 (dropped when inside) | wn_window_late-in-WN-2026-10 (SAT) | wn_window_late-zero-in-WN-2026-10 (UNSAT) |
| cm-late | other_window_late: carrier not WN | other_window_late-in-AA-2026-05 (SAT) | other_window_late-claimed-out-WN-2026-05 (UNSAT) |
| cm-late | other_window_late: carrier not WN (dropped when inside) | other_window_late-in-AA-2026-05 (SAT) | other_window_late-zero-in-AA-2026-05 (UNSAT) |
| cm-late | other_window_late: window | other_window_late-in-AA-2026-03 (SAT) | other_window_late-claimed-out-AA-2026-02 (UNSAT) |
| cm-late | other_window_late: window (dropped when inside) | other_window_late-in-AA-2026-03 (SAT) | other_window_late-zero-in-AA-2026-03 (UNSAT) |
| cm-late | f9_missing: carrier F9 | f9_missing-in-F9-2023-11 (SAT) | f9_missing-claimed-out-AA-2023-11 (UNSAT) |
| cm-late | f9_missing: carrier F9 (dropped when inside) | f9_missing-in-F9-2023-11 (SAT) | f9_missing-zero-in-F9-2023-11 (UNSAT) |
| cm-late | oo_code9: carrier OO | oo_code9-in-OO-2023-11 (SAT) | oo_code9-claimed-out-AA-2023-11 (UNSAT) |
| cm-late | oo_code9: carrier OO (dropped when inside) | oo_code9-in-OO-2023-11 (SAT) | oo_code9-zero-in-OO-2023-11 (UNSAT) |
| cm-late | needs a dotrows row | base (SAT) | no-dotrows (UNAVAILABLE) |
| cm-late | carrier listed in section 9 | base (SAT) | bad-carrier (UNKNOWN) |
| cm-late | month inside 2023-11..2026-10 (2023-10) | base (SAT) | month-2023-10 (UNKNOWN) |
| cm-late | month inside 2023-11..2026-10 (2026-11) | base (SAT) | month-2026-11 (UNKNOWN) |
| cm-late | presence cm_late.late_arrivals | base (SAT) | blank-cm_late-late_arrivals (UNAVAILABLE) |
| cm-late | presence cm_late.late_code_9 | base (SAT) | blank-cm_late-late_code_9 (UNAVAILABLE) |
| cm-late | presence cm_late.late_missing_any_cause | base (SAT) | blank-cm_late-late_missing_any_cause (UNAVAILABLE) |
| cm-late | presence cm_late.late_cause_conserving | base (SAT) | blank-cm_late-late_cause_conserving (UNAVAILABLE) |
| cm-late | presence cm_late.wn_window_late | base (SAT) | blank-cm_late-wn_window_late (UNAVAILABLE) |
| cm-late | presence cm_late.other_window_late | base (SAT) | blank-cm_late-other_window_late (UNAVAILABLE) |
| cm-late | presence cm_late.f9_missing | base (SAT) | blank-cm_late-f9_missing (UNAVAILABLE) |
| cm-late | presence cm_late.oo_code9 | base (SAT) | blank-cm_late-oo_code9 (UNAVAILABLE) |
| cm-late | one cm_late row present | base (SAT) | norow-cm_late (UNAVAILABLE) |
| cm-late | cm_late row not repeated | base (SAT) | repeat-cm_late (UNKNOWN) |
| cm-late | cm_late.late_arrivals is a number | base (SAT) | text-cm_late (UNAVAILABLE) |
| cm-late | cm_late.late_arrivals whole | base (SAT) | frac-cm_late (UNKNOWN) |
| cm-late | section 27: two-dotrows | base (SAT) | two-dotrows (UNKNOWN) |
| cm-late | section 27: blank-some-days_late | base (SAT) | blank-some-days_late (UNKNOWN) |
| cm-late | section 27: no-records-days_late | base (SAT) | no-records-days_late (UNAVAILABLE) |
| cm-late | section 27: blank-some-days_late_causes | base (SAT) | blank-some-days_late_causes (UNKNOWN) |
| cm-late | section 27: no-records-days_late_causes | base (SAT) | no-records-days_late_causes (UNAVAILABLE) |
| cm-zero | equation late_five_zero: published | base (SAT) | pub-late_five_zero (UNSAT) |
| cm-zero | equation late_five_zero: sum over every day | base (SAT) | day-late_five_zero (UNSAT) |
| cm-zero | equation late_five_zero_code_9: published | base (SAT) | pub-late_five_zero_code_9 (UNSAT) |
| cm-zero | equation late_five_zero_code_9: sum over every day | base (SAT) | day-late_five_zero_code_9 (UNSAT) |
| cm-zero | equation five_zero_arrival_delay_minutes: published | base (SAT) | pub-five_zero_arrival_delay_minutes (UNSAT) |
| cm-zero | equation five_zero_arrival_delay_minutes: sum over every day | base (SAT) | day-five_zero_arrival_delay_minutes (UNSAT) |
| cm-zero | wn_window_zero: carrier WN | wn_window_zero-in-WN-2026-05 (SAT) | wn_window_zero-claimed-out-AA-2026-05 (UNSAT) |
| cm-zero | wn_window_zero: carrier WN (dropped when inside) | wn_window_zero-in-WN-2026-05 (SAT) | wn_window_zero-zero-in-WN-2026-05 (UNSAT) |
| cm-zero | wn_window_zero: window | wn_window_zero-in-WN-2026-03 (SAT) | wn_window_zero-claimed-out-WN-2026-02 (UNSAT) |
| cm-zero | wn_window_zero: window (dropped when inside) | wn_window_zero-in-WN-2026-03 (SAT) | wn_window_zero-zero-in-WN-2026-03 (UNSAT) |
| cm-zero | other_window_zero: carrier not WN | other_window_zero-in-AA-2026-05 (SAT) | other_window_zero-claimed-out-WN-2026-05 (UNSAT) |
| cm-zero | other_window_zero: carrier not WN (dropped when inside) | other_window_zero-in-AA-2026-05 (SAT) | other_window_zero-zero-in-AA-2026-05 (UNSAT) |
| cm-zero | other_window_zero: window | other_window_zero-in-AA-2026-03 (SAT) | other_window_zero-claimed-out-AA-2026-02 (UNSAT) |
| cm-zero | other_window_zero: window (dropped when inside) | other_window_zero-in-AA-2026-03 (SAT) | other_window_zero-zero-in-AA-2026-03 (UNSAT) |
| cm-zero | sep_oct_2025_zero: 2025-09 in, 2025-08 out | sep_oct_2025_zero-in-AA-2025-09 (SAT) | sep_oct_2025_zero-claimed-out-AA-2025-08 (UNSAT) |
| cm-zero | sep_oct_2025_zero: 2025-09 in, 2025-08 out (dropped when inside) | sep_oct_2025_zero-in-AA-2025-09 (SAT) | sep_oct_2025_zero-zero-in-AA-2025-09 (UNSAT) |
| cm-zero | sep_oct_2025_zero: 2025-10 in, 2025-11 out | sep_oct_2025_zero-in-WN-2025-10 (SAT) | sep_oct_2025_zero-claimed-out-WN-2025-11 (UNSAT) |
| cm-zero | sep_oct_2025_zero: 2025-10 in, 2025-11 out (dropped when inside) | sep_oct_2025_zero-in-WN-2025-10 (SAT) | sep_oct_2025_zero-zero-in-WN-2025-10 (UNSAT) |
| cm-zero | wn_zero: carrier WN, all months | wn_zero-in-WN-2023-11 (SAT) | wn_zero-claimed-out-AA-2023-11 (UNSAT) |
| cm-zero | wn_zero: carrier WN, all months (dropped when inside) | wn_zero-in-WN-2023-11 (SAT) | wn_zero-zero-in-WN-2023-11 (UNSAT) |
| cm-zero | oo_zero_code9: carrier OO | oo_zero_code9-in-OO-2023-11 (SAT) | oo_zero_code9-claimed-out-AA-2023-11 (UNSAT) |
| cm-zero | oo_zero_code9: carrier OO (dropped when inside) | oo_zero_code9-in-OO-2023-11 (SAT) | oo_zero_code9-zero-in-OO-2023-11 (UNSAT) |
| cm-zero | needs a dotrows row | base (SAT) | no-dotrows (UNAVAILABLE) |
| cm-zero | carrier listed in section 9 | base (SAT) | bad-carrier (UNKNOWN) |
| cm-zero | month inside 2023-11..2026-10 (2023-10) | base (SAT) | month-2023-10 (UNKNOWN) |
| cm-zero | month inside 2023-11..2026-10 (2026-11) | base (SAT) | month-2026-11 (UNKNOWN) |
| cm-zero | presence cm_zero.late_five_zero | base (SAT) | blank-cm_zero-late_five_zero (UNAVAILABLE) |
| cm-zero | presence cm_zero.late_five_zero_code_9 | base (SAT) | blank-cm_zero-late_five_zero_code_9 (UNAVAILABLE) |
| cm-zero | presence cm_zero.five_zero_arrival_delay_minutes | base (SAT) | blank-cm_zero-five_zero_arrival_delay_minutes (UNAVAILABLE) |
| cm-zero | presence cm_zero.wn_window_zero | base (SAT) | blank-cm_zero-wn_window_zero (UNAVAILABLE) |
| cm-zero | presence cm_zero.other_window_zero | base (SAT) | blank-cm_zero-other_window_zero (UNAVAILABLE) |
| cm-zero | presence cm_zero.sep_oct_2025_zero | base (SAT) | blank-cm_zero-sep_oct_2025_zero (UNAVAILABLE) |
| cm-zero | presence cm_zero.wn_zero | base (SAT) | blank-cm_zero-wn_zero (UNAVAILABLE) |
| cm-zero | presence cm_zero.oo_zero_code9 | base (SAT) | blank-cm_zero-oo_zero_code9 (UNAVAILABLE) |
| cm-zero | one cm_zero row present | base (SAT) | norow-cm_zero (UNAVAILABLE) |
| cm-zero | cm_zero row not repeated | base (SAT) | repeat-cm_zero (UNKNOWN) |
| cm-zero | cm_zero.late_five_zero is a number | base (SAT) | text-cm_zero (UNAVAILABLE) |
| cm-zero | cm_zero.late_five_zero whole | base (SAT) | frac-cm_zero (UNKNOWN) |
| cm-zero | section 27: two-dotrows | base (SAT) | two-dotrows (UNKNOWN) |
| cm-zero | section 27: blank-some-days_zero | base (SAT) | blank-some-days_zero (UNKNOWN) |
| cm-zero | section 27: no-records-days_zero | base (SAT) | no-records-days_zero (UNAVAILABLE) |
| counts | term dot.scheduled | base (SAT) | term-scheduled (UNSAT) |
| counts | term dot.on_time | base (SAT) | term-on_time (UNSAT) |
| counts | term dot.cancelled | base (SAT) | term-cancelled (UNSAT) |
| counts | term dot.diverted | base (SAT) | term-diverted (UNSAT) |
| counts | term dot.carrier_delay | base (SAT) | term-carrier_delay (UNSAT) |
| counts | term dot.weather | base (SAT) | term-weather (UNSAT) |
| counts | term dot.nas | base (SAT) | term-nas (UNSAT) |
| counts | term dot.security | base (SAT) | term-security (UNSAT) |
| counts | term dot.late_aircraft | base (SAT) | term-late_aircraft (UNSAT) |
| counts | upper tolerance edge | upper-on (SAT) | upper-out (UNSAT) |
| counts | lower tolerance edge | lower-on (SAT) | lower-out (UNSAT) |
| counts | allocations stop at zero | clip-in (SAT) | clip-out (UNSAT) |
| counts | presence dot.scheduled | base (SAT) | blank-dot-scheduled (UNAVAILABLE) |
| counts | presence dot.on_time | base (SAT) | blank-dot-on_time (UNAVAILABLE) |
| counts | presence dot.cancelled | base (SAT) | blank-dot-cancelled (UNAVAILABLE) |
| counts | presence dot.diverted | base (SAT) | blank-dot-diverted (UNAVAILABLE) |
| counts | presence dot.carrier_delay | base (SAT) | blank-dot-carrier_delay (UNAVAILABLE) |
| counts | presence dot.weather | base (SAT) | blank-dot-weather (UNAVAILABLE) |
| counts | presence dot.nas | base (SAT) | blank-dot-nas (UNAVAILABLE) |
| counts | presence dot.security | base (SAT) | blank-dot-security (UNAVAILABLE) |
| counts | presence dot.late_aircraft | base (SAT) | blank-dot-late_aircraft (UNAVAILABLE) |
| counts | one dot row present | base (SAT) | norow-dot (UNAVAILABLE) |
| counts | dot row not repeated | base (SAT) | repeat-dot (UNKNOWN) |
| counts | dot.scheduled is a number | base (SAT) | text-dot (UNAVAILABLE) |
| counts | dot.scheduled whole | base (SAT) | frac-dot (UNKNOWN) |
| counts | dot minimum zero | base (SAT) | negative-dot (UNKNOWN) |
| counts-net-zeros | term dot.scheduled | base (SAT) | term-scheduled (UNSAT) |
| counts-net-zeros | term dot.on_time | base (SAT) | term-on_time (UNSAT) |
| counts-net-zeros | term dot.cancelled | base (SAT) | term-cancelled (UNSAT) |
| counts-net-zeros | term dot.diverted | base (SAT) | term-diverted (UNSAT) |
| counts-net-zeros | term dot.carrier_delay | base (SAT) | term-carrier_delay (UNSAT) |
| counts-net-zeros | term dot.weather | base (SAT) | term-weather (UNSAT) |
| counts-net-zeros | term dot.nas | base (SAT) | term-nas (UNSAT) |
| counts-net-zeros | term dot.security | base (SAT) | term-security (UNSAT) |
| counts-net-zeros | term dot.late_aircraft | base (SAT) | term-late_aircraft (UNSAT) |
| counts-net-zeros | upper tolerance edge | upper-on (SAT) | upper-out (UNSAT) |
| counts-net-zeros | lower tolerance edge | lower-on (SAT) | lower-out (UNSAT) |
| counts-net-zeros | allocations stop at zero | clip-in (SAT) | clip-out (UNSAT) |
| counts-net-zeros | presence dot.scheduled | base (SAT) | blank-dot-scheduled (UNAVAILABLE) |
| counts-net-zeros | presence dot.on_time | base (SAT) | blank-dot-on_time (UNAVAILABLE) |
| counts-net-zeros | presence dot.cancelled | base (SAT) | blank-dot-cancelled (UNAVAILABLE) |
| counts-net-zeros | presence dot.diverted | base (SAT) | blank-dot-diverted (UNAVAILABLE) |
| counts-net-zeros | presence dot.carrier_delay | base (SAT) | blank-dot-carrier_delay (UNAVAILABLE) |
| counts-net-zeros | presence dot.weather | base (SAT) | blank-dot-weather (UNAVAILABLE) |
| counts-net-zeros | presence dot.nas | base (SAT) | blank-dot-nas (UNAVAILABLE) |
| counts-net-zeros | presence dot.security | base (SAT) | blank-dot-security (UNAVAILABLE) |
| counts-net-zeros | presence dot.late_aircraft | base (SAT) | blank-dot-late_aircraft (UNAVAILABLE) |
| counts-net-zeros | one dot row present | base (SAT) | norow-dot (UNAVAILABLE) |
| counts-net-zeros | dot row not repeated | base (SAT) | repeat-dot (UNKNOWN) |
| counts-net-zeros | dot.scheduled is a number | base (SAT) | text-dot (UNAVAILABLE) |
| counts-net-zeros | presence cm_zero.late_five_zero | base (SAT) | blank-cm_zero-late_five_zero (UNAVAILABLE) |
| counts-net-zeros | one cm_zero row present | base (SAT) | norow-cm_zero (UNAVAILABLE) |
| counts-net-zeros | cm_zero row not repeated | base (SAT) | repeat-cm_zero (UNKNOWN) |
| counts-net-zeros | cm_zero.late_five_zero is a number | base (SAT) | text-cm_zero (UNAVAILABLE) |
| counts-net-zeros | dot.scheduled whole | base (SAT) | frac-dot (UNKNOWN) |
| counts-net-zeros | dot minimum zero | base (SAT) | negative-dot (UNKNOWN) |
| counts-net-zeros | cm_zero.late_five_zero whole | base (SAT) | frac-cm_zero (UNKNOWN) |
| counts-net-zeros | term cm_zero.late_five_zero | base (SAT) | zeros-more (UNSAT) |
| day-counts | equation day_counts.rows | base (SAT) | pub-rows (UNSAT) |
| day-counts | equation day_counts.ambiguous_outcome | base (SAT) | pub-ambiguous_outcome (UNSAT) |
| day-counts | equation day_counts.cancelled | base (SAT) | pub-cancelled (UNSAT) |
| day-counts | equation day_counts.diverted | base (SAT) | pub-diverted (UNSAT) |
| day-counts | same content at two positions counts twice | twice (SAT) | twice-once (UNSAT) |
| day-counts | cancelled: C = 1 (C=0 not counted) | cancelled-C-=-1-0.00_0.00_0 (SAT) | cancelled-C-=-1-0.00_0.00_0-flip (UNSAT) |
| day-counts | cancelled: C = 1 (C=2 not counted) | cancelled-C-=-1-2.00_0.00_1 (SAT) | cancelled-C-=-1-2.00_0.00_1-flip (UNSAT) |
| day-counts | cancelled: D = 0 | cancelled-D-=-0-1.00_1.00_1 (SAT) | cancelled-D-=-0-1.00_1.00_1-flip (UNSAT) |
| day-counts | cancelled: D present | cancelled-D-present-1.00_blank_1 (SAT) | cancelled-D-present-1.00_blank_1-flip (UNSAT) |
| day-counts | cancelled: D not other value | cancelled-D-not-other-value-1.00_-1.00_1 (SAT) | cancelled-D-not-other-value-1.00_-1.00_1-flip (UNSAT) |
| day-counts | diverted: D = 1 (D=2 not counted) | diverted-D-=-1-0.00_2.00_1 (SAT) | diverted-D-=-1-0.00_2.00_1-flip (UNSAT) |
| day-counts | diverted: D = 1 (D=0 not counted) | diverted-D-=-1-0.00_0.00_0 (SAT) | diverted-D-=-1-0.00_0.00_0-flip (UNSAT) |
| day-counts | diverted: C = 0 | diverted-C-=-0-1.00_1.00_1 (SAT) | diverted-C-=-0-1.00_1.00_1-flip (UNSAT) |
| day-counts | diverted: C present | diverted-C-present-blank_1.00_1 (SAT) | diverted-C-present-blank_1.00_1-flip (UNSAT) |
| day-counts | diverted: C not other value | diverted-C-not-other-value--1.00_1.00_1 (SAT) | diverted-C-not-other-value--1.00_1.00_1-flip (UNSAT) |
| day-counts | ambiguous = 1 (ambiguous=0 not counted) | ambiguous-=-1-0.00_0.00_0 (SAT) | ambiguous-=-1-0.00_0.00_0-flip (UNSAT) |
| day-counts | presence day_counts.rows | base (SAT) | blank-day_counts-rows (UNAVAILABLE) |
| day-counts | presence day_counts.ambiguous_outcome | base (SAT) | blank-day_counts-ambiguous_outcome (UNAVAILABLE) |
| day-counts | presence day_counts.cancelled | base (SAT) | blank-day_counts-cancelled (UNAVAILABLE) |
| day-counts | presence day_counts.diverted | base (SAT) | blank-day_counts-diverted (UNAVAILABLE) |
| day-counts | one day_counts row present | base (SAT) | norow-day_counts (UNAVAILABLE) |
| day-counts | day_counts row not repeated | base (SAT) | repeat-day_counts (UNKNOWN) |
| day-counts | day_counts.rows is a number | base (SAT) | text-day_counts (UNAVAILABLE) |
| day-counts | day_counts.rows whole | base (SAT) | frac-day_counts (UNKNOWN) |
| day-counts | ambiguous present | blank-ambiguous (SAT) | ambiguous-one (UNSAT) |
| day-counts | section 27: no-flight-rows | base (SAT) | no-flight-rows (UNAVAILABLE) |
| day-late | equation day_late.late_arrivals | base (SAT) | pub-late_arrivals (UNSAT) |
| day-late | equation day_late.late_code_9 | base (SAT) | pub-late_code_9 (UNSAT) |
| day-late | cancelled = 0 (C=1) | no-cancelled-is-0--Cis1 (SAT) | probe-late (UNSAT) |
| day-late | cancelled = 0 (C=-1) | no-cancelled-is-0--Cis-1 (SAT) | probe-late (UNSAT) |
| day-late | cancelled present | no-cancelled-present (SAT) | probe-late (UNSAT) |
| day-late | diverted = 0 (D=1) | no-diverted-is-0--Dis1 (SAT) | probe-late (UNSAT) |
| day-late | diverted = 0 (D=-1) | no-diverted-is-0--Dis-1 (SAT) | probe-late (UNSAT) |
| day-late | diverted present | no-diverted-present (SAT) | probe-late (UNSAT) |
| day-late | arr_delay >= 15 | no-arr-delay-ge-15 (SAT) | probe-late (UNSAT) |
| day-late | arr_delay present | no-arr-delay-present (SAT) | probe-late (UNSAT) |
| day-late | arr_del15 = 1 (F=0) | no-arr-del15-is-1--Fis0 (SAT) | probe-late (UNSAT) |
| day-late | arr_del15 = 1 (F=2) | no-arr-del15-is-1--Fis2 (SAT) | probe-late (UNSAT) |
| day-late | arr_del15 present | no-arr-del15-present (SAT) | probe-late (UNSAT) |
| day-late | late_code_9: landings = 9 (3 rejected) | landings-3 (SAT) | landings-9 (UNSAT) |
| day-late | late_code_9: landings = 9 (10 rejected) | landings-10 (SAT) | landings-9 (UNSAT) |
| day-late | late_code_9: landings present | landings-blank (SAT) | landings-9 (UNSAT) |
| day-late | presence day_late.late_arrivals | base (SAT) | blank-day_late-late_arrivals (UNAVAILABLE) |
| day-late | presence day_late.late_code_9 | base (SAT) | blank-day_late-late_code_9 (UNAVAILABLE) |
| day-late | one day_late row present | base (SAT) | norow-day_late (UNAVAILABLE) |
| day-late | day_late row not repeated | base (SAT) | repeat-day_late (UNKNOWN) |
| day-late | day_late.late_arrivals is a number | base (SAT) | text-day_late (UNAVAILABLE) |
| day-late | day_late.late_arrivals whole | base (SAT) | frac-day_late (UNKNOWN) |
| day-late | section 27: no-flight-rows | base (SAT) | no-flight-rows (UNAVAILABLE) |
| day-late-causes | equation missing + complete-present = late | base (SAT) | pub-missing (UNSAT) |
| day-late-causes | equation late_cause_conserving | base (SAT) | pub-conserving (UNSAT) |
| day-late-causes | conserving: unattributed = 0 (positive) | base (SAT) | unattr-zero (UNSAT) |
| day-late-causes | conserving: unattributed = 0 (negative) | unattr-negative (SAT) | unattr-exact (UNSAT) |
| day-late-causes | conserving: carrierdelay >= 0 | negative-carrierdelay (SAT) | nonneg-carrierdelay (UNSAT) |
| day-late-causes | carrierdelay present | blank-carrierdelay (SAT) | filled-carrierdelay (UNSAT) |
| day-late-causes | conserving: weatherdelay >= 0 | negative-weatherdelay (SAT) | nonneg-weatherdelay (UNSAT) |
| day-late-causes | weatherdelay present | blank-weatherdelay (SAT) | filled-weatherdelay (UNSAT) |
| day-late-causes | conserving: nasdelay >= 0 | negative-nasdelay (SAT) | nonneg-nasdelay (UNSAT) |
| day-late-causes | nasdelay present | blank-nasdelay (SAT) | filled-nasdelay (UNSAT) |
| day-late-causes | conserving: securitydelay >= 0 | negative-securitydelay (SAT) | nonneg-securitydelay (UNSAT) |
| day-late-causes | securitydelay present | blank-securitydelay (SAT) | filled-securitydelay (UNSAT) |
| day-late-causes | conserving: lateaircraftdelay >= 0 | negative-lateaircraftdelay (SAT) | nonneg-lateaircraftdelay (UNSAT) |
| day-late-causes | lateaircraftdelay present | blank-lateaircraftdelay (SAT) | filled-lateaircraftdelay (UNSAT) |
| day-late-causes | cancelled = 0 (C=1) | no-cancelled-is-0--Cis1 (SAT) | probe-late (UNSAT) |
| day-late-causes | cancelled = 0 (C=-1) | no-cancelled-is-0--Cis-1 (SAT) | probe-late (UNSAT) |
| day-late-causes | cancelled present | no-cancelled-present (SAT) | probe-late (UNSAT) |
| day-late-causes | diverted = 0 (D=1) | no-diverted-is-0--Dis1 (SAT) | probe-late (UNSAT) |
| day-late-causes | diverted = 0 (D=-1) | no-diverted-is-0--Dis-1 (SAT) | probe-late (UNSAT) |
| day-late-causes | diverted present | no-diverted-present (SAT) | probe-late (UNSAT) |
| day-late-causes | arr_delay >= 15 | no-arr-delay-ge-15 (SAT) | probe-late (UNSAT) |
| day-late-causes | arr_delay present | no-arr-delay-present (SAT) | probe-late (UNSAT) |
| day-late-causes | arr_del15 = 1 (F=0) | no-arr-del15-is-1--Fis0 (SAT) | probe-late (UNSAT) |
| day-late-causes | arr_del15 = 1 (F=2) | no-arr-del15-is-1--Fis2 (SAT) | probe-late (UNSAT) |
| day-late-causes | arr_del15 present | no-arr-del15-present (SAT) | probe-late (UNSAT) |
| day-late-causes | presence day_late_causes.late_missing_any_cause | base (SAT) | blank-day_late_causes-late_missing_any_cause (UNAVAILABLE) |
| day-late-causes | presence day_late_causes.late_cause_conserving | base (SAT) | blank-day_late_causes-late_cause_conserving (UNAVAILABLE) |
| day-late-causes | one day_late_causes row present | base (SAT) | norow-day_late_causes (UNAVAILABLE) |
| day-late-causes | day_late_causes row not repeated | base (SAT) | repeat-day_late_causes (UNKNOWN) |
| day-late-causes | day_late_causes.late_missing_any_cause is a number | base (SAT) | text-day_late_causes (UNAVAILABLE) |
| day-late-causes | day_late_causes.late_missing_any_cause whole | base (SAT) | frac-day_late_causes (UNKNOWN) |
| day-late-causes | unattributed_minutes present | blank-unattributed (SAT) | zero-unattributed (UNSAT) |
| day-late-causes | section 27: no-flight-rows | base (SAT) | no-flight-rows (UNAVAILABLE) |
| day-zero | equation day_zero.late_five_zero (exact) | base (SAT) | pub-late_five_zero (UNSAT) |
| day-zero | equation day_zero.late_five_zero_code_9 (exact) | base (SAT) | pub-late_five_zero_code_9 (UNSAT) |
| day-zero | equation day_zero.five_zero_arrival_delay_minutes (exact) | base (SAT) | pub-five_zero_arrival_delay_minutes (UNSAT) |
| day-zero | minutes summed over all records, not only five-zero ones | base (SAT) | zeros-only-sum (UNSAT) |
| day-zero | minutes include negative unattributed | negative-in-sum (SAT) | negative-left-out (UNSAT) |
| day-zero | carrierdelay <= 0 | positive-carrierdelay (SAT) | zero-carrierdelay (UNSAT) |
| day-zero | carrierdelay >= 0 | negative-carrierdelay (SAT) | zero-carrierdelay (UNSAT) |
| day-zero | carrierdelay present | blank-carrierdelay (SAT) | zero-carrierdelay (UNSAT) |
| day-zero | weatherdelay <= 0 | positive-weatherdelay (SAT) | zero-weatherdelay (UNSAT) |
| day-zero | weatherdelay >= 0 | negative-weatherdelay (SAT) | zero-weatherdelay (UNSAT) |
| day-zero | weatherdelay present | blank-weatherdelay (SAT) | zero-weatherdelay (UNSAT) |
| day-zero | nasdelay <= 0 | positive-nasdelay (SAT) | zero-nasdelay (UNSAT) |
| day-zero | nasdelay >= 0 | negative-nasdelay (SAT) | zero-nasdelay (UNSAT) |
| day-zero | nasdelay present | blank-nasdelay (SAT) | zero-nasdelay (UNSAT) |
| day-zero | securitydelay <= 0 | positive-securitydelay (SAT) | zero-securitydelay (UNSAT) |
| day-zero | securitydelay >= 0 | negative-securitydelay (SAT) | zero-securitydelay (UNSAT) |
| day-zero | securitydelay present | blank-securitydelay (SAT) | zero-securitydelay (UNSAT) |
| day-zero | lateaircraftdelay <= 0 | positive-lateaircraftdelay (SAT) | zero-lateaircraftdelay (UNSAT) |
| day-zero | lateaircraftdelay >= 0 | negative-lateaircraftdelay (SAT) | zero-lateaircraftdelay (UNSAT) |
| day-zero | lateaircraftdelay present | blank-lateaircraftdelay (SAT) | zero-lateaircraftdelay (UNSAT) |
| day-zero | cancelled = 0 (C=1) | no-cancelled-is-0--Cis1 (SAT) | probe-late (UNSAT) |
| day-zero | cancelled = 0 (C=-1) | no-cancelled-is-0--Cis-1 (SAT) | probe-late (UNSAT) |
| day-zero | cancelled present | no-cancelled-present (SAT) | probe-late (UNSAT) |
| day-zero | diverted = 0 (D=1) | no-diverted-is-0--Dis1 (SAT) | probe-late (UNSAT) |
| day-zero | diverted = 0 (D=-1) | no-diverted-is-0--Dis-1 (SAT) | probe-late (UNSAT) |
| day-zero | diverted present | no-diverted-present (SAT) | probe-late (UNSAT) |
| day-zero | arr_delay >= 15 | no-arr-delay-ge-15 (SAT) | probe-late (UNSAT) |
| day-zero | arr_delay present | no-arr-delay-present (SAT) | probe-late (UNSAT) |
| day-zero | arr_del15 = 1 (F=0) | no-arr-del15-is-1--Fis0 (SAT) | probe-late (UNSAT) |
| day-zero | arr_del15 = 1 (F=2) | no-arr-del15-is-1--Fis2 (SAT) | probe-late (UNSAT) |
| day-zero | arr_del15 present | no-arr-del15-present (SAT) | probe-late (UNSAT) |
| day-zero | code 9: landings = 9 and present (3) | landings-3 (SAT) | landings-9 (UNSAT) |
| day-zero | code 9: landings = 9 and present (10) | landings-10 (SAT) | landings-9 (UNSAT) |
| day-zero | code 9: landings = 9 and present (blank) | landings-blank (SAT) | landings-9 (UNSAT) |
| day-zero | presence day_zero.late_five_zero | base (SAT) | blank-day_zero-late_five_zero (UNAVAILABLE) |
| day-zero | presence day_zero.late_five_zero_code_9 | base (SAT) | blank-day_zero-late_five_zero_code_9 (UNAVAILABLE) |
| day-zero | presence day_zero.five_zero_arrival_delay_minutes | base (SAT) | blank-day_zero-five_zero_arrival_delay_minutes (UNAVAILABLE) |
| day-zero | one day_zero row present | base (SAT) | norow-day_zero (UNAVAILABLE) |
| day-zero | day_zero row not repeated | base (SAT) | repeat-day_zero (UNKNOWN) |
| day-zero | day_zero.late_five_zero is a number | base (SAT) | text-day_zero (UNAVAILABLE) |
| day-zero | day_zero.late_five_zero whole | base (SAT) | frac-day_zero (UNKNOWN) |
| day-zero | section 27: blank-one-unattributed | base (SAT) | blank-one-unattributed (UNKNOWN) |
| day-zero | section 27: blank-all-unattributed | base (SAT) | blank-all-unattributed (UNAVAILABLE) |
| day-zero | section 27: no-flight-rows | base (SAT) | no-flight-rows (UNAVAILABLE) |
| diverted-match | term cm_counts.diverted | base (SAT) | term-cm-counts-diverted (UNSAT) |
| diverted-match | term dot.diverted | base (SAT) | term-dot-diverted (UNSAT) |
| diverted-match | presence cm_counts.diverted | base (SAT) | blank-cm_counts-diverted (UNAVAILABLE) |
| diverted-match | one cm_counts row present | base (SAT) | norow-cm_counts (UNAVAILABLE) |
| diverted-match | cm_counts row not repeated | base (SAT) | repeat-cm_counts (UNKNOWN) |
| diverted-match | cm_counts.diverted is a number | base (SAT) | text-cm_counts (UNAVAILABLE) |
| diverted-match | presence dot.diverted | base (SAT) | blank-dot-diverted (UNAVAILABLE) |
| diverted-match | one dot row present | base (SAT) | norow-dot (UNAVAILABLE) |
| diverted-match | dot row not repeated | base (SAT) | repeat-dot (UNKNOWN) |
| diverted-match | dot.diverted is a number | base (SAT) | text-dot (UNAVAILABLE) |
| diverted-match | cm_counts.diverted whole | base (SAT) | frac-cm_counts (UNKNOWN) |
| diverted-match | dot.diverted whole | base (SAT) | frac-dot (UNKNOWN) |
| diverted-match | dot minimum zero | base (SAT) | negative-dot (UNKNOWN) |
| dot-study | equation dot_total.rows | base (SAT) | equation-dot-total-rows (UNSAT) |
| dot-study | equation dot_total.scheduled | base (SAT) | equation-dot-total-scheduled (UNSAT) |
| dot-study | equation dot_total.on_time | base (SAT) | equation-dot-total-on-time (UNSAT) |
| dot-study | equation dot_total.cancelled | base (SAT) | equation-dot-total-cancelled (UNSAT) |
| dot-study | equation dot_total.diverted | base (SAT) | equation-dot-total-diverted (UNSAT) |
| dot-study | sum scheduled = outcomes + late | base (SAT) | sum-scheduled-is-outcomes---late (UNSAT) |
| dot-study | cause_sum = five column sums | base (SAT) | cause-sum-is-five-column-sums (UNSAT) |
| dot-study | late = cause_sum + gap | base (SAT) | late-is-cause-sum---gap (UNSAT) |
| dot-study | presence dot_total.rows | base (SAT) | blank-dot_total-rows (UNAVAILABLE) |
| dot-study | presence dot_total.scheduled | base (SAT) | blank-dot_total-scheduled (UNAVAILABLE) |
| dot-study | presence dot_total.on_time | base (SAT) | blank-dot_total-on_time (UNAVAILABLE) |
| dot-study | presence dot_total.cancelled | base (SAT) | blank-dot_total-cancelled (UNAVAILABLE) |
| dot-study | presence dot_total.diverted | base (SAT) | blank-dot_total-diverted (UNAVAILABLE) |
| dot-study | presence dot_total.late | base (SAT) | blank-dot_total-late (UNAVAILABLE) |
| dot-study | presence dot_total.cause_sum | base (SAT) | blank-dot_total-cause_sum (UNAVAILABLE) |
| dot-study | presence dot_total.gap | base (SAT) | blank-dot_total-gap (UNAVAILABLE) |
| dot-study | one dot_total row present | base (SAT) | norow-dot_total (UNAVAILABLE) |
| dot-study | dot_total row not repeated | base (SAT) | repeat-dot_total (UNKNOWN) |
| dot-study | dot_total.rows is a number | base (SAT) | text-dot_total (UNAVAILABLE) |
| dot-study | dot_total.rows whole | base (SAT) | frac-dot_total (UNKNOWN) |
| dot-study | cause column dotrows.carrier_delay | base (SAT) | column-carrier_delay (UNSAT) |
| dot-study | cause column dotrows.weather | base (SAT) | column-weather (UNSAT) |
| dot-study | cause column dotrows.nas | base (SAT) | column-nas (UNSAT) |
| dot-study | cause column dotrows.security | base (SAT) | column-security (UNSAT) |
| dot-study | cause column dotrows.late_aircraft | base (SAT) | column-late_aircraft (UNSAT) |
| dot-study | section 27: blank-one-row | base (SAT) | blank-one-row (UNKNOWN) |
| dotrows-dot | equation scheduled: dotrows side | base (SAT) | row-scheduled (UNSAT) |
| dotrows-dot | equation scheduled: dot side | base (SAT) | dot-scheduled (UNSAT) |
| dotrows-dot | presence dotrows.scheduled | base (SAT) | blank-dotrows-scheduled (UNAVAILABLE) |
| dotrows-dot | equation on_time: dotrows side | base (SAT) | row-on_time (UNSAT) |
| dotrows-dot | equation on_time: dot side | base (SAT) | dot-on_time (UNSAT) |
| dotrows-dot | presence dotrows.on_time | base (SAT) | blank-dotrows-on_time (UNAVAILABLE) |
| dotrows-dot | equation cancelled: dotrows side | base (SAT) | row-cancelled (UNSAT) |
| dotrows-dot | equation cancelled: dot side | base (SAT) | dot-cancelled (UNSAT) |
| dotrows-dot | presence dotrows.cancelled | base (SAT) | blank-dotrows-cancelled (UNAVAILABLE) |
| dotrows-dot | equation diverted: dotrows side | base (SAT) | row-diverted (UNSAT) |
| dotrows-dot | equation diverted: dot side | base (SAT) | dot-diverted (UNSAT) |
| dotrows-dot | presence dotrows.diverted | base (SAT) | blank-dotrows-diverted (UNAVAILABLE) |
| dotrows-dot | equation carrier_delay: dotrows side | base (SAT) | row-carrier_delay (UNSAT) |
| dotrows-dot | equation carrier_delay: dot side | base (SAT) | dot-carrier_delay (UNSAT) |
| dotrows-dot | presence dotrows.carrier_delay | base (SAT) | blank-dotrows-carrier_delay (UNAVAILABLE) |
| dotrows-dot | equation carrier_delay_pct: dotrows side | base (SAT) | row-carrier_delay_pct (UNSAT) |
| dotrows-dot | equation carrier_delay_pct: dot side | base (SAT) | dot-carrier_delay_pct (UNSAT) |
| dotrows-dot | presence dotrows.carrier_delay_pct | base (SAT) | blank-dotrows-carrier_delay_pct (UNAVAILABLE) |
| dotrows-dot | equation weather: dotrows side | base (SAT) | row-weather (UNSAT) |
| dotrows-dot | equation weather: dot side | base (SAT) | dot-weather (UNSAT) |
| dotrows-dot | presence dotrows.weather | base (SAT) | blank-dotrows-weather (UNAVAILABLE) |
| dotrows-dot | equation weather_pct: dotrows side | base (SAT) | row-weather_pct (UNSAT) |
| dotrows-dot | equation weather_pct: dot side | base (SAT) | dot-weather_pct (UNSAT) |
| dotrows-dot | presence dotrows.weather_pct | base (SAT) | blank-dotrows-weather_pct (UNAVAILABLE) |
| dotrows-dot | equation nas: dotrows side | base (SAT) | row-nas (UNSAT) |
| dotrows-dot | equation nas: dot side | base (SAT) | dot-nas (UNSAT) |
| dotrows-dot | presence dotrows.nas | base (SAT) | blank-dotrows-nas (UNAVAILABLE) |
| dotrows-dot | equation nas_pct: dotrows side | base (SAT) | row-nas_pct (UNSAT) |
| dotrows-dot | equation nas_pct: dot side | base (SAT) | dot-nas_pct (UNSAT) |
| dotrows-dot | presence dotrows.nas_pct | base (SAT) | blank-dotrows-nas_pct (UNAVAILABLE) |
| dotrows-dot | equation security: dotrows side | base (SAT) | row-security (UNSAT) |
| dotrows-dot | equation security: dot side | base (SAT) | dot-security (UNSAT) |
| dotrows-dot | presence dotrows.security | base (SAT) | blank-dotrows-security (UNAVAILABLE) |
| dotrows-dot | equation security_pct: dotrows side | base (SAT) | row-security_pct (UNSAT) |
| dotrows-dot | equation security_pct: dot side | base (SAT) | dot-security_pct (UNSAT) |
| dotrows-dot | presence dotrows.security_pct | base (SAT) | blank-dotrows-security_pct (UNAVAILABLE) |
| dotrows-dot | equation late_aircraft: dotrows side | base (SAT) | row-late_aircraft (UNSAT) |
| dotrows-dot | equation late_aircraft: dot side | base (SAT) | dot-late_aircraft (UNSAT) |
| dotrows-dot | presence dotrows.late_aircraft | base (SAT) | blank-dotrows-late_aircraft (UNAVAILABLE) |
| dotrows-dot | equation late_aircraft_pct: dotrows side | base (SAT) | row-late_aircraft_pct (UNSAT) |
| dotrows-dot | equation late_aircraft_pct: dot side | base (SAT) | dot-late_aircraft_pct (UNSAT) |
| dotrows-dot | presence dotrows.late_aircraft_pct | base (SAT) | blank-dotrows-late_aircraft_pct (UNAVAILABLE) |
| dotrows-dot | carrier not tested (unlisted) | carrier-unlisted (SAT) | carrier-unlisted-off (UNSAT) |
| dotrows-dot | carrier not tested (blank) | carrier-blank (SAT) | carrier-blank-off (UNSAT) |
| dotrows-dot | month not tested (unlisted) | month-unlisted (SAT) | month-unlisted-off (UNSAT) |
| dotrows-dot | month not tested (blank) | month-blank (SAT) | month-blank-off (UNSAT) |
| dotrows-dot | dotrows minimum zero | base (SAT) | negative-dotrows (UNKNOWN) |
| dotrows-dot | presence dot.scheduled | base (SAT) | blank-dot-scheduled (UNAVAILABLE) |
| dotrows-dot | presence dot.on_time | base (SAT) | blank-dot-on_time (UNAVAILABLE) |
| dotrows-dot | presence dot.cancelled | base (SAT) | blank-dot-cancelled (UNAVAILABLE) |
| dotrows-dot | presence dot.diverted | base (SAT) | blank-dot-diverted (UNAVAILABLE) |
| dotrows-dot | presence dot.carrier_delay | base (SAT) | blank-dot-carrier_delay (UNAVAILABLE) |
| dotrows-dot | presence dot.carrier_delay_pct | base (SAT) | blank-dot-carrier_delay_pct (UNAVAILABLE) |
| dotrows-dot | presence dot.weather | base (SAT) | blank-dot-weather (UNAVAILABLE) |
| dotrows-dot | presence dot.weather_pct | base (SAT) | blank-dot-weather_pct (UNAVAILABLE) |
| dotrows-dot | presence dot.nas | base (SAT) | blank-dot-nas (UNAVAILABLE) |
| dotrows-dot | presence dot.nas_pct | base (SAT) | blank-dot-nas_pct (UNAVAILABLE) |
| dotrows-dot | presence dot.security | base (SAT) | blank-dot-security (UNAVAILABLE) |
| dotrows-dot | presence dot.security_pct | base (SAT) | blank-dot-security_pct (UNAVAILABLE) |
| dotrows-dot | presence dot.late_aircraft | base (SAT) | blank-dot-late_aircraft (UNAVAILABLE) |
| dotrows-dot | presence dot.late_aircraft_pct | base (SAT) | blank-dot-late_aircraft_pct (UNAVAILABLE) |
| dotrows-dot | one dot row present | base (SAT) | norow-dot (UNAVAILABLE) |
| dotrows-dot | dot row not repeated | base (SAT) | repeat-dot (UNKNOWN) |
| dotrows-dot | dot.scheduled is a number | base (SAT) | text-dot (UNAVAILABLE) |
| dotrows-dot | dot.scheduled whole | base (SAT) | frac-dot (UNKNOWN) |
| dotrows-dot | dot minimum zero | base (SAT) | negative-dot (UNKNOWN) |
| dotrows-dot | section 27: two-dotrows | base (SAT) | two-dotrows (UNKNOWN) |
| dotrows-dot | section 27: no-records-dotrows | base (SAT) | no-records-dotrows (UNAVAILABLE) |
| excluded-share | excluded_rows = count of study_implied with |gap|>=10 | base (SAT) | claimed-eight (UNSAT) |
| excluded-share | equation excluded_pct | base (SAT) | pct-off (UNSAT) |
| excluded-share | gap >= 10 counts 10 | base (SAT) | gap-row0-is-9 (UNSAT) |
| excluded-share | gap <= -10 counts -10 | base (SAT) | gap-row1-is--9 (UNSAT) |
| excluded-share | 9 is not counted | base (SAT) | gap-row8-is-10 (UNSAT) |
| excluded-share | -9 is not counted | base (SAT) | gap-row9-is--10 (UNSAT) |
| excluded-share | allowance half a unit (true value below print) | edge-low-in (SAT) | edge-low-out (UNSAT) |
| excluded-share | allowance half a unit (true value above print) | edge-high-in (SAT) | edge-high-out (UNSAT) |
| excluded-share | study_implied.gap whole | base (SAT) | frac-gap (UNKNOWN) |
| excluded-share | presence share.excluded_rows | base (SAT) | blank-share-excluded_rows (UNAVAILABLE) |
| excluded-share | presence share.excluded_pct | base (SAT) | blank-share-excluded_pct (UNAVAILABLE) |
| excluded-share | one share row present | base (SAT) | norow-share (UNAVAILABLE) |
| excluded-share | share row not repeated | base (SAT) | repeat-share (UNKNOWN) |
| excluded-share | share.excluded_rows is a number | base (SAT) | text-share (UNAVAILABLE) |
| excluded-share | share.excluded_rows whole | base (SAT) | frac-share (UNKNOWN) |
| excluded-share | section 27: 502-rows-dotrows | base (SAT) | 502-rows-dotrows (UNKNOWN) |
| excluded-share | section 27: 504-rows-dotrows | base (SAT) | 504-rows-dotrows (UNKNOWN) |
| excluded-share | section 27: 502-rows-study_implied | base (SAT) | 502-rows-study_implied (UNKNOWN) |
| excluded-share | section 27: 504-rows-study_implied | base (SAT) | 504-rows-study_implied (UNKNOWN) |
| excluded-share | section 27: no-records-study_implied | base (SAT) | no-records-study_implied (UNAVAILABLE) |
| excluded-share | section 27: no-records-dotrows | base (SAT) | no-records-dotrows (UNAVAILABLE) |
| excluded-share | section 27: blank-some-gap | base (SAT) | blank-some-gap (UNKNOWN) |
| excluded-share | section 27: blank-every-gap | base (SAT) | blank-every-gap (UNKNOWN) |
| gap-1 | scheduled equation: dot.scheduled | base (SAT) | term-scheduled (UNSAT) |
| gap-1 | scheduled equation: dot.on_time | base (SAT) | term-on_time (UNSAT) |
| gap-1 | scheduled equation: dot.cancelled | base (SAT) | term-cancelled (UNSAT) |
| gap-1 | scheduled equation: dot.diverted | base (SAT) | term-diverted (UNSAT) |
| gap-1 | cause_sum equation: dot.carrier_delay | base (SAT) | term-carrier_delay (UNSAT) |
| gap-1 | cause_sum equation: dot.weather | base (SAT) | term-weather (UNSAT) |
| gap-1 | cause_sum equation: dot.nas | base (SAT) | term-nas (UNSAT) |
| gap-1 | cause_sum equation: dot.security | base (SAT) | term-security (UNSAT) |
| gap-1 | cause_sum equation: dot.late_aircraft | base (SAT) | term-late_aircraft (UNSAT) |
| gap-1 | core equation late = cause_sum + gap | base (SAT) | core (UNSAT) |
| gap-1 | gap equation (gap=0 rejected) | base (SAT) | gap+0 (UNSAT) |
| gap-1 | gap equation (gap=2 rejected) | base (SAT) | gap+2 (UNSAT) |
| gap-1 | gap equation (gap=-2 rejected) | base (SAT) | gap-2 (UNSAT) |
| gap-1 | presence dot.scheduled | base (SAT) | blank-dot-scheduled (UNAVAILABLE) |
| gap-1 | presence dot.on_time | base (SAT) | blank-dot-on_time (UNAVAILABLE) |
| gap-1 | presence dot.cancelled | base (SAT) | blank-dot-cancelled (UNAVAILABLE) |
| gap-1 | presence dot.diverted | base (SAT) | blank-dot-diverted (UNAVAILABLE) |
| gap-1 | presence dot.carrier_delay | base (SAT) | blank-dot-carrier_delay (UNAVAILABLE) |
| gap-1 | presence dot.weather | base (SAT) | blank-dot-weather (UNAVAILABLE) |
| gap-1 | presence dot.nas | base (SAT) | blank-dot-nas (UNAVAILABLE) |
| gap-1 | presence dot.security | base (SAT) | blank-dot-security (UNAVAILABLE) |
| gap-1 | presence dot.late_aircraft | base (SAT) | blank-dot-late_aircraft (UNAVAILABLE) |
| gap-1 | one dot row present | base (SAT) | norow-dot (UNAVAILABLE) |
| gap-1 | dot row not repeated | base (SAT) | repeat-dot (UNKNOWN) |
| gap-1 | dot.scheduled is a number | base (SAT) | text-dot (UNAVAILABLE) |
| gap-1 | presence implied.late | base (SAT) | blank-implied-late (UNAVAILABLE) |
| gap-1 | presence implied.cause_sum | base (SAT) | blank-implied-cause_sum (UNAVAILABLE) |
| gap-1 | presence implied.gap | base (SAT) | blank-implied-gap (UNAVAILABLE) |
| gap-1 | one implied row present | base (SAT) | norow-implied (UNAVAILABLE) |
| gap-1 | implied row not repeated | base (SAT) | repeat-implied (UNKNOWN) |
| gap-1 | implied.late is a number | base (SAT) | text-implied (UNAVAILABLE) |
| gap-1 | dot.scheduled whole | base (SAT) | frac-dot (UNKNOWN) |
| gap-1 | dot minimum zero | base (SAT) | negative-dot (UNKNOWN) |
| gap-1 | implied.late whole | base (SAT) | frac-implied (UNKNOWN) |
| gap-1 | second reading gap = -1 | minus (SAT) | gap-2 (UNSAT) |
| gap-10-37 | scheduled equation: dot.scheduled | base (SAT) | term-scheduled (UNSAT) |
| gap-10-37 | scheduled equation: dot.on_time | base (SAT) | term-on_time (UNSAT) |
| gap-10-37 | scheduled equation: dot.cancelled | base (SAT) | term-cancelled (UNSAT) |
| gap-10-37 | scheduled equation: dot.diverted | base (SAT) | term-diverted (UNSAT) |
| gap-10-37 | cause_sum equation: dot.carrier_delay | base (SAT) | term-carrier_delay (UNSAT) |
| gap-10-37 | cause_sum equation: dot.weather | base (SAT) | term-weather (UNSAT) |
| gap-10-37 | cause_sum equation: dot.nas | base (SAT) | term-nas (UNSAT) |
| gap-10-37 | cause_sum equation: dot.security | base (SAT) | term-security (UNSAT) |
| gap-10-37 | cause_sum equation: dot.late_aircraft | base (SAT) | term-late_aircraft (UNSAT) |
| gap-10-37 | core equation late = cause_sum + gap | base (SAT) | core (UNSAT) |
| gap-10-37 | gap equation (gap=0 rejected) | base (SAT) | gap+0 (UNSAT) |
| gap-10-37 | gap equation (gap=-20 rejected) | base (SAT) | gap-20 (UNSAT) |
| gap-10-37 | presence dot.scheduled | base (SAT) | blank-dot-scheduled (UNAVAILABLE) |
| gap-10-37 | presence dot.on_time | base (SAT) | blank-dot-on_time (UNAVAILABLE) |
| gap-10-37 | presence dot.cancelled | base (SAT) | blank-dot-cancelled (UNAVAILABLE) |
| gap-10-37 | presence dot.diverted | base (SAT) | blank-dot-diverted (UNAVAILABLE) |
| gap-10-37 | presence dot.carrier_delay | base (SAT) | blank-dot-carrier_delay (UNAVAILABLE) |
| gap-10-37 | presence dot.weather | base (SAT) | blank-dot-weather (UNAVAILABLE) |
| gap-10-37 | presence dot.nas | base (SAT) | blank-dot-nas (UNAVAILABLE) |
| gap-10-37 | presence dot.security | base (SAT) | blank-dot-security (UNAVAILABLE) |
| gap-10-37 | presence dot.late_aircraft | base (SAT) | blank-dot-late_aircraft (UNAVAILABLE) |
| gap-10-37 | one dot row present | base (SAT) | norow-dot (UNAVAILABLE) |
| gap-10-37 | dot row not repeated | base (SAT) | repeat-dot (UNKNOWN) |
| gap-10-37 | dot.scheduled is a number | base (SAT) | text-dot (UNAVAILABLE) |
| gap-10-37 | presence implied.late | base (SAT) | blank-implied-late (UNAVAILABLE) |
| gap-10-37 | presence implied.cause_sum | base (SAT) | blank-implied-cause_sum (UNAVAILABLE) |
| gap-10-37 | presence implied.gap | base (SAT) | blank-implied-gap (UNAVAILABLE) |
| gap-10-37 | one implied row present | base (SAT) | norow-implied (UNAVAILABLE) |
| gap-10-37 | implied row not repeated | base (SAT) | repeat-implied (UNKNOWN) |
| gap-10-37 | implied.late is a number | base (SAT) | text-implied (UNAVAILABLE) |
| gap-10-37 | dot.scheduled whole | base (SAT) | frac-dot (UNKNOWN) |
| gap-10-37 | dot minimum zero | base (SAT) | negative-dot (UNKNOWN) |
| gap-10-37 | implied.late whole | base (SAT) | frac-implied (UNKNOWN) |
| gap-10-37 | gap >= 10 | low-on (SAT) | low-out (UNSAT) |
| gap-10-37 | gap <= 37 | high-on (SAT) | high-out (UNSAT) |
| gap-2 | scheduled equation: dot.scheduled | base (SAT) | term-scheduled (UNSAT) |
| gap-2 | scheduled equation: dot.on_time | base (SAT) | term-on_time (UNSAT) |
| gap-2 | scheduled equation: dot.cancelled | base (SAT) | term-cancelled (UNSAT) |
| gap-2 | scheduled equation: dot.diverted | base (SAT) | term-diverted (UNSAT) |
| gap-2 | cause_sum equation: dot.carrier_delay | base (SAT) | term-carrier_delay (UNSAT) |
| gap-2 | cause_sum equation: dot.weather | base (SAT) | term-weather (UNSAT) |
| gap-2 | cause_sum equation: dot.nas | base (SAT) | term-nas (UNSAT) |
| gap-2 | cause_sum equation: dot.security | base (SAT) | term-security (UNSAT) |
| gap-2 | cause_sum equation: dot.late_aircraft | base (SAT) | term-late_aircraft (UNSAT) |
| gap-2 | core equation late = cause_sum + gap | base (SAT) | core (UNSAT) |
| gap-2 | gap equation (gap=0 rejected) | base (SAT) | gap+0 (UNSAT) |
| gap-2 | gap equation (gap=1 rejected) | base (SAT) | gap+1 (UNSAT) |
| gap-2 | gap equation (gap=3 rejected) | base (SAT) | gap+3 (UNSAT) |
| gap-2 | gap equation (gap=-1 rejected) | base (SAT) | gap-1 (UNSAT) |
| gap-2 | presence dot.scheduled | base (SAT) | blank-dot-scheduled (UNAVAILABLE) |
| gap-2 | presence dot.on_time | base (SAT) | blank-dot-on_time (UNAVAILABLE) |
| gap-2 | presence dot.cancelled | base (SAT) | blank-dot-cancelled (UNAVAILABLE) |
| gap-2 | presence dot.diverted | base (SAT) | blank-dot-diverted (UNAVAILABLE) |
| gap-2 | presence dot.carrier_delay | base (SAT) | blank-dot-carrier_delay (UNAVAILABLE) |
| gap-2 | presence dot.weather | base (SAT) | blank-dot-weather (UNAVAILABLE) |
| gap-2 | presence dot.nas | base (SAT) | blank-dot-nas (UNAVAILABLE) |
| gap-2 | presence dot.security | base (SAT) | blank-dot-security (UNAVAILABLE) |
| gap-2 | presence dot.late_aircraft | base (SAT) | blank-dot-late_aircraft (UNAVAILABLE) |
| gap-2 | one dot row present | base (SAT) | norow-dot (UNAVAILABLE) |
| gap-2 | dot row not repeated | base (SAT) | repeat-dot (UNKNOWN) |
| gap-2 | dot.scheduled is a number | base (SAT) | text-dot (UNAVAILABLE) |
| gap-2 | presence implied.late | base (SAT) | blank-implied-late (UNAVAILABLE) |
| gap-2 | presence implied.cause_sum | base (SAT) | blank-implied-cause_sum (UNAVAILABLE) |
| gap-2 | presence implied.gap | base (SAT) | blank-implied-gap (UNAVAILABLE) |
| gap-2 | one implied row present | base (SAT) | norow-implied (UNAVAILABLE) |
| gap-2 | implied row not repeated | base (SAT) | repeat-implied (UNKNOWN) |
| gap-2 | implied.late is a number | base (SAT) | text-implied (UNAVAILABLE) |
| gap-2 | dot.scheduled whole | base (SAT) | frac-dot (UNKNOWN) |
| gap-2 | dot minimum zero | base (SAT) | negative-dot (UNKNOWN) |
| gap-2 | implied.late whole | base (SAT) | frac-implied (UNKNOWN) |
| gap-2 | second reading gap = -2 | minus (SAT) | gap-3 (UNSAT) |
| gap-zero | scheduled equation: dot.scheduled | base (SAT) | term-scheduled (UNSAT) |
| gap-zero | scheduled equation: dot.on_time | base (SAT) | term-on_time (UNSAT) |
| gap-zero | scheduled equation: dot.cancelled | base (SAT) | term-cancelled (UNSAT) |
| gap-zero | scheduled equation: dot.diverted | base (SAT) | term-diverted (UNSAT) |
| gap-zero | cause_sum equation: dot.carrier_delay | base (SAT) | term-carrier_delay (UNSAT) |
| gap-zero | cause_sum equation: dot.weather | base (SAT) | term-weather (UNSAT) |
| gap-zero | cause_sum equation: dot.nas | base (SAT) | term-nas (UNSAT) |
| gap-zero | cause_sum equation: dot.security | base (SAT) | term-security (UNSAT) |
| gap-zero | cause_sum equation: dot.late_aircraft | base (SAT) | term-late_aircraft (UNSAT) |
| gap-zero | core equation late = cause_sum + gap | base (SAT) | core (UNSAT) |
| gap-zero | gap equation (gap=1 rejected) | base (SAT) | gap+1 (UNSAT) |
| gap-zero | gap equation (gap=-1 rejected) | base (SAT) | gap-1 (UNSAT) |
| gap-zero | presence dot.scheduled | base (SAT) | blank-dot-scheduled (UNAVAILABLE) |
| gap-zero | presence dot.on_time | base (SAT) | blank-dot-on_time (UNAVAILABLE) |
| gap-zero | presence dot.cancelled | base (SAT) | blank-dot-cancelled (UNAVAILABLE) |
| gap-zero | presence dot.diverted | base (SAT) | blank-dot-diverted (UNAVAILABLE) |
| gap-zero | presence dot.carrier_delay | base (SAT) | blank-dot-carrier_delay (UNAVAILABLE) |
| gap-zero | presence dot.weather | base (SAT) | blank-dot-weather (UNAVAILABLE) |
| gap-zero | presence dot.nas | base (SAT) | blank-dot-nas (UNAVAILABLE) |
| gap-zero | presence dot.security | base (SAT) | blank-dot-security (UNAVAILABLE) |
| gap-zero | presence dot.late_aircraft | base (SAT) | blank-dot-late_aircraft (UNAVAILABLE) |
| gap-zero | one dot row present | base (SAT) | norow-dot (UNAVAILABLE) |
| gap-zero | dot row not repeated | base (SAT) | repeat-dot (UNKNOWN) |
| gap-zero | dot.scheduled is a number | base (SAT) | text-dot (UNAVAILABLE) |
| gap-zero | presence implied.late | base (SAT) | blank-implied-late (UNAVAILABLE) |
| gap-zero | presence implied.cause_sum | base (SAT) | blank-implied-cause_sum (UNAVAILABLE) |
| gap-zero | presence implied.gap | base (SAT) | blank-implied-gap (UNAVAILABLE) |
| gap-zero | one implied row present | base (SAT) | norow-implied (UNAVAILABLE) |
| gap-zero | implied row not repeated | base (SAT) | repeat-implied (UNKNOWN) |
| gap-zero | implied.late is a number | base (SAT) | text-implied (UNAVAILABLE) |
| gap-zero | dot.scheduled whole | base (SAT) | frac-dot (UNKNOWN) |
| gap-zero | dot minimum zero | base (SAT) | negative-dot (UNKNOWN) |
| gap-zero | implied.late whole | base (SAT) | frac-implied (UNKNOWN) |
| gap-zero | gap = 0 alone (late = cause_sum holds) | base (SAT) | gap-field-only (UNSAT) |
| percentages | term dot.on_time | base (SAT) | term-on_time (UNSAT) |
| percentages | term dot.cancelled | base (SAT) | term-cancelled (UNSAT) |
| percentages | term dot.diverted | base (SAT) | term-diverted (UNSAT) |
| percentages | term dot.scheduled (total) | base (SAT) | term-scheduled (UNSAT) |
| percentages | term dot.carrier_delay_pct | base (SAT) | term-carrier_delay_pct (UNSAT) |
| percentages | term dot.weather_pct | base (SAT) | term-weather_pct (UNSAT) |
| percentages | term dot.nas_pct | base (SAT) | term-nas_pct (UNSAT) |
| percentages | term dot.security_pct | base (SAT) | term-security_pct (UNSAT) |
| percentages | term dot.late_aircraft_pct | base (SAT) | term-late_aircraft_pct (UNSAT) |
| percentages | upper tolerance edge | upper-on (SAT) | upper-out (UNSAT) |
| percentages | upper edge one flight | upper-inside (SAT) | upper-over (UNSAT) |
| percentages | lower tolerance edge | lower-on (SAT) | lower-out (UNSAT) |
| percentages | allocations stop at zero | clip-in (SAT) | clip-out (UNSAT) |
| percentages | presence dot.scheduled | base (SAT) | blank-dot-scheduled (UNAVAILABLE) |
| percentages | presence dot.on_time | base (SAT) | blank-dot-on_time (UNAVAILABLE) |
| percentages | presence dot.cancelled | base (SAT) | blank-dot-cancelled (UNAVAILABLE) |
| percentages | presence dot.diverted | base (SAT) | blank-dot-diverted (UNAVAILABLE) |
| percentages | presence dot.carrier_delay_pct | base (SAT) | blank-dot-carrier_delay_pct (UNAVAILABLE) |
| percentages | presence dot.weather_pct | base (SAT) | blank-dot-weather_pct (UNAVAILABLE) |
| percentages | presence dot.nas_pct | base (SAT) | blank-dot-nas_pct (UNAVAILABLE) |
| percentages | presence dot.security_pct | base (SAT) | blank-dot-security_pct (UNAVAILABLE) |
| percentages | presence dot.late_aircraft_pct | base (SAT) | blank-dot-late_aircraft_pct (UNAVAILABLE) |
| percentages | one dot row present | base (SAT) | norow-dot (UNAVAILABLE) |
| percentages | dot row not repeated | base (SAT) | repeat-dot (UNKNOWN) |
| percentages | dot.scheduled is a number | base (SAT) | text-dot (UNAVAILABLE) |
| percentages | dot.scheduled whole | base (SAT) | frac-dot (UNKNOWN) |
| percentages | dot minimum zero | base (SAT) | negative-dot (UNKNOWN) |
| period | sum scheduled = outcomes + dot_late | base (SAT) | sum-scheduled-is-outcomes---dot-late (UNSAT) |
| period | period.rows = sum cms_counts.rows | base (SAT) | period-rows-is-sum-cms-counts-rows (UNSAT) |
| period | period.late_arrivals = sum cms_late | base (SAT) | period-late-arrivals-is-sum-cms-late (UNSAT) |
| period | presence period.carrier_months | base (SAT) | blank-period-carrier_months (UNAVAILABLE) |
| period | presence period.rows | base (SAT) | blank-period-rows (UNAVAILABLE) |
| period | presence period.dot_late | base (SAT) | blank-period-dot_late (UNAVAILABLE) |
| period | presence period.late_arrivals | base (SAT) | blank-period-late_arrivals (UNAVAILABLE) |
| period | one period row present | base (SAT) | norow-period (UNAVAILABLE) |
| period | period row not repeated | base (SAT) | repeat-period (UNKNOWN) |
| period | period.carrier_months is a number | base (SAT) | text-period (UNAVAILABLE) |
| period | period.carrier_months whole | base (SAT) | frac-period (UNKNOWN) |
| period | equation carrier_months | base (SAT) | claimed-three (UNSAT) |
| period | carrier_months = count(dotrows) alone | base (SAT) | extra-dotrow (UNSAT) |
| period | section 27: cms-extra-row-cms_counts | base (SAT) | cms-extra-row-cms_counts (UNKNOWN) |
| period | section 27: cms-extra-row-cms_late | base (SAT) | cms-extra-row-cms_late (UNKNOWN) |
| period | section 27: blank-one-row | base (SAT) | blank-one-row (UNKNOWN) |
| rows-match | term cm_counts.rows | base (SAT) | term-cm-counts-rows (UNSAT) |
| rows-match | term dot.scheduled | base (SAT) | term-dot-scheduled (UNSAT) |
| rows-match | presence cm_counts.rows | base (SAT) | blank-cm_counts-rows (UNAVAILABLE) |
| rows-match | one cm_counts row present | base (SAT) | norow-cm_counts (UNAVAILABLE) |
| rows-match | cm_counts row not repeated | base (SAT) | repeat-cm_counts (UNKNOWN) |
| rows-match | cm_counts.rows is a number | base (SAT) | text-cm_counts (UNAVAILABLE) |
| rows-match | presence dot.scheduled | base (SAT) | blank-dot-scheduled (UNAVAILABLE) |
| rows-match | one dot row present | base (SAT) | norow-dot (UNAVAILABLE) |
| rows-match | dot row not repeated | base (SAT) | repeat-dot (UNKNOWN) |
| rows-match | dot.scheduled is a number | base (SAT) | text-dot (UNAVAILABLE) |
| rows-match | cm_counts.rows whole | base (SAT) | frac-cm_counts (UNKNOWN) |
| rows-match | dot.scheduled whole | base (SAT) | frac-dot (UNKNOWN) |
| rows-match | dot minimum zero | base (SAT) | negative-dot (UNKNOWN) |
| southwest-gap-sum | equation gap_sum | base (SAT) | pub (UNSAT) |
| southwest-gap-sum | filter carrier WN | base (SAT) | all-carriers (UNSAT) |
| southwest-gap-sum | filter window months | base (SAT) | all-months (UNSAT) |
| southwest-gap-sum | window includes 2026-03 | base (SAT) | without-2026-03 (UNSAT) |
| southwest-gap-sum | window includes 2026-04 | base (SAT) | without-2026-04 (UNSAT) |
| southwest-gap-sum | window includes 2026-05 | base (SAT) | without-2026-05 (UNSAT) |
| southwest-gap-sum | window includes 2026-06 | base (SAT) | without-2026-06 (UNSAT) |
| southwest-gap-sum | window includes 2026-07 | base (SAT) | without-2026-07 (UNSAT) |
| southwest-gap-sum | window includes 2026-08 | base (SAT) | without-2026-08 (UNSAT) |
| southwest-gap-sum | window includes 2026-09 | base (SAT) | without-2026-09 (UNSAT) |
| southwest-gap-sum | window includes 2026-10 | base (SAT) | without-2026-10 (UNSAT) |
| southwest-gap-sum | term dotrows.scheduled | base (SAT) | term-scheduled (UNSAT) |
| southwest-gap-sum | term dotrows.on_time | base (SAT) | term-on_time (UNSAT) |
| southwest-gap-sum | term dotrows.cancelled | base (SAT) | term-cancelled (UNSAT) |
| southwest-gap-sum | term dotrows.diverted | base (SAT) | term-diverted (UNSAT) |
| southwest-gap-sum | term dotrows.carrier_delay | base (SAT) | term-carrier_delay (UNSAT) |
| southwest-gap-sum | term dotrows.weather | base (SAT) | term-weather (UNSAT) |
| southwest-gap-sum | term dotrows.nas | base (SAT) | term-nas (UNSAT) |
| southwest-gap-sum | term dotrows.security | base (SAT) | term-security (UNSAT) |
| southwest-gap-sum | term dotrows.late_aircraft | base (SAT) | term-late_aircraft (UNSAT) |
| southwest-gap-sum | presence wn_gaps.gap_sum | base (SAT) | blank-wn_gaps-gap_sum (UNAVAILABLE) |
| southwest-gap-sum | one wn_gaps row present | base (SAT) | norow-wn_gaps (UNAVAILABLE) |
| southwest-gap-sum | wn_gaps row not repeated | base (SAT) | repeat-wn_gaps (UNKNOWN) |
| southwest-gap-sum | wn_gaps.gap_sum is a number | base (SAT) | text-wn_gaps (UNAVAILABLE) |
| southwest-gap-sum | wn_gaps.gap_sum whole | base (SAT) | frac-wn_gaps (UNKNOWN) |
| southwest-gap-sum | section 27: 502-rows | base (SAT) | 502-rows (UNKNOWN) |
| study-counts | equation rows | base (SAT) | pub-rows (UNSAT) |
| study-counts | rows: sum reaches row 503 | base (SAT) | row-rows (UNSAT) |
| study-counts | equation ambiguous_outcome | base (SAT) | pub-ambiguous_outcome (UNSAT) |
| study-counts | ambiguous_outcome: sum reaches row 503 | base (SAT) | row-ambiguous_outcome (UNSAT) |
| study-counts | presence study_counts.rows | base (SAT) | blank-study_counts-rows (UNAVAILABLE) |
| study-counts | presence study_counts.ambiguous_outcome | base (SAT) | blank-study_counts-ambiguous_outcome (UNAVAILABLE) |
| study-counts | one study_counts row present | base (SAT) | norow-study_counts (UNAVAILABLE) |
| study-counts | study_counts row not repeated | base (SAT) | repeat-study_counts (UNKNOWN) |
| study-counts | study_counts.rows is a number | base (SAT) | text-study_counts (UNAVAILABLE) |
| study-counts | study_counts.rows whole | base (SAT) | frac-study_counts (UNKNOWN) |
| study-counts | section 27: 502-rows | base (SAT) | 502-rows (UNKNOWN) |
| study-counts | section 27: blank-one-row | base (SAT) | blank-one-row (UNKNOWN) |
| study-late | equation late_arrivals | base (SAT) | pub-late_arrivals (UNSAT) |
| study-late | late_arrivals: sum reaches row 503 | base (SAT) | row-late_arrivals (UNSAT) |
| study-late | equation late_code_9 | base (SAT) | pub-late_code_9 (UNSAT) |
| study-late | late_code_9: sum reaches row 503 | base (SAT) | row-late_code_9 (UNSAT) |
| study-late | equation late_missing_any_cause | base (SAT) | pub-late_missing_any_cause (UNSAT) |
| study-late | late_missing_any_cause: sum reaches row 503 | base (SAT) | row-late_missing_any_cause (UNSAT) |
| study-late | equation late_cause_conserving | base (SAT) | pub-late_cause_conserving (UNSAT) |
| study-late | late_cause_conserving: sum reaches row 503 | base (SAT) | row-late_cause_conserving (UNSAT) |
| study-late | presence study_late.late_arrivals | base (SAT) | blank-study_late-late_arrivals (UNAVAILABLE) |
| study-late | presence study_late.late_code_9 | base (SAT) | blank-study_late-late_code_9 (UNAVAILABLE) |
| study-late | presence study_late.late_missing_any_cause | base (SAT) | blank-study_late-late_missing_any_cause (UNAVAILABLE) |
| study-late | presence study_late.late_cause_conserving | base (SAT) | blank-study_late-late_cause_conserving (UNAVAILABLE) |
| study-late | one study_late row present | base (SAT) | norow-study_late (UNAVAILABLE) |
| study-late | study_late row not repeated | base (SAT) | repeat-study_late (UNKNOWN) |
| study-late | study_late.late_arrivals is a number | base (SAT) | text-study_late (UNAVAILABLE) |
| study-late | study_late.late_arrivals whole | base (SAT) | frac-study_late (UNKNOWN) |
| study-late | section 27: 502-rows | base (SAT) | 502-rows (UNKNOWN) |
| study-late | section 27: blank-one-row | base (SAT) | blank-one-row (UNKNOWN) |
| study-zero | equation late_five_zero | base (SAT) | pub-late_five_zero (UNSAT) |
| study-zero | late_five_zero: sum reaches row 503 | base (SAT) | row-late_five_zero (UNSAT) |
| study-zero | equation late_five_zero_code_9 | base (SAT) | pub-late_five_zero_code_9 (UNSAT) |
| study-zero | late_five_zero_code_9: sum reaches row 503 | base (SAT) | row-late_five_zero_code_9 (UNSAT) |
| study-zero | equation five_zero_arrival_delay_minutes | base (SAT) | pub-five_zero_arrival_delay_minutes (UNSAT) |
| study-zero | five_zero_arrival_delay_minutes: sum reaches row 503 | base (SAT) | row-five_zero_arrival_delay_minutes (UNSAT) |
| study-zero | presence study_zero.late_five_zero | base (SAT) | blank-study_zero-late_five_zero (UNAVAILABLE) |
| study-zero | presence study_zero.late_five_zero_code_9 | base (SAT) | blank-study_zero-late_five_zero_code_9 (UNAVAILABLE) |
| study-zero | presence study_zero.five_zero_arrival_delay_minutes | base (SAT) | blank-study_zero-five_zero_arrival_delay_minutes (UNAVAILABLE) |
| study-zero | one study_zero row present | base (SAT) | norow-study_zero (UNAVAILABLE) |
| study-zero | study_zero row not repeated | base (SAT) | repeat-study_zero (UNKNOWN) |
| study-zero | study_zero.late_five_zero is a number | base (SAT) | text-study_zero (UNAVAILABLE) |
| study-zero | study_zero.late_five_zero whole | base (SAT) | frac-study_zero (UNKNOWN) |
| study-zero | section 27: 502-rows | base (SAT) | 502-rows (UNKNOWN) |
| study-zero | section 27: blank-one-row | base (SAT) | blank-one-row (UNKNOWN) |
| subsets | equation wn_window_late | base (SAT) | pub-wn_window_late (UNSAT) |
| subsets | equation other_window_late | base (SAT) | pub-other_window_late (UNSAT) |
| subsets | equation f9_missing | base (SAT) | pub-f9_missing (UNSAT) |
| subsets | equation oo_code9 | base (SAT) | pub-oo_code9 (UNSAT) |
| subsets | equation wn_window_zero | base (SAT) | pub-wn_window_zero (UNSAT) |
| subsets | equation other_window_zero | base (SAT) | pub-other_window_zero (UNSAT) |
| subsets | equation sep_oct_2025_zero | base (SAT) | pub-sep_oct_2025_zero (UNSAT) |
| subsets | equation wn_zero | base (SAT) | pub-wn_zero (UNSAT) |
| subsets | equation oo_zero_code9 | base (SAT) | pub-oo_zero_code9 (UNSAT) |
| subsets | presence subsets.wn_window_late | base (SAT) | blank-subsets-wn_window_late (UNAVAILABLE) |
| subsets | presence subsets.other_window_late | base (SAT) | blank-subsets-other_window_late (UNAVAILABLE) |
| subsets | presence subsets.f9_missing | base (SAT) | blank-subsets-f9_missing (UNAVAILABLE) |
| subsets | presence subsets.oo_code9 | base (SAT) | blank-subsets-oo_code9 (UNAVAILABLE) |
| subsets | presence subsets.wn_window_zero | base (SAT) | blank-subsets-wn_window_zero (UNAVAILABLE) |
| subsets | presence subsets.other_window_zero | base (SAT) | blank-subsets-other_window_zero (UNAVAILABLE) |
| subsets | presence subsets.sep_oct_2025_zero | base (SAT) | blank-subsets-sep_oct_2025_zero (UNAVAILABLE) |
| subsets | presence subsets.wn_zero | base (SAT) | blank-subsets-wn_zero (UNAVAILABLE) |
| subsets | presence subsets.oo_zero_code9 | base (SAT) | blank-subsets-oo_zero_code9 (UNAVAILABLE) |
| subsets | one subsets row present | base (SAT) | norow-subsets (UNAVAILABLE) |
| subsets | subsets row not repeated | base (SAT) | repeat-subsets (UNKNOWN) |
| subsets | subsets.wn_window_late is a number | base (SAT) | text-subsets (UNAVAILABLE) |
| subsets | subsets.wn_window_late whole | base (SAT) | frac-subsets (UNKNOWN) |
| subsets | section 27: 502-rows-cms_late | base (SAT) | 502-rows-cms_late (UNKNOWN) |
| subsets | section 27: 502-rows-cms_zero | base (SAT) | 502-rows-cms_zero (UNKNOWN) |
| table3 | case.late = implied.late | base (SAT) | case-late-is-implied-late (UNSAT) |
| table3 | case.cause_sum = implied.cause_sum | base (SAT) | case-cause-sum-is-implied-cause-sum (UNSAT) |
| table3 | case.gap = implied.gap | base (SAT) | case-gap-is-implied-gap (UNSAT) |
| table3 | case.zeros = cm_zero.late_five_zero | base (SAT) | case-zeros-is-cm-zero-late-five-zero (UNSAT) |
| table3 | case.gap = zeros + gap_less_z | base (SAT) | case-gap-is-zeros---gap-less-z (UNSAT) |
| table3 | presence case.late | base (SAT) | blank-case-late (UNAVAILABLE) |
| table3 | presence case.cause_sum | base (SAT) | blank-case-cause_sum (UNAVAILABLE) |
| table3 | presence case.gap | base (SAT) | blank-case-gap (UNAVAILABLE) |
| table3 | presence case.zeros | base (SAT) | blank-case-zeros (UNAVAILABLE) |
| table3 | presence case.gap_less_z | base (SAT) | blank-case-gap_less_z (UNAVAILABLE) |
| table3 | one case row present | base (SAT) | norow-case (UNAVAILABLE) |
| table3 | case row not repeated | base (SAT) | repeat-case (UNKNOWN) |
| table3 | case.late is a number | base (SAT) | text-case (UNAVAILABLE) |
| table3 | presence implied.late | base (SAT) | blank-implied-late (UNAVAILABLE) |
| table3 | presence implied.cause_sum | base (SAT) | blank-implied-cause_sum (UNAVAILABLE) |
| table3 | presence implied.gap | base (SAT) | blank-implied-gap (UNAVAILABLE) |
| table3 | one implied row present | base (SAT) | norow-implied (UNAVAILABLE) |
| table3 | implied row not repeated | base (SAT) | repeat-implied (UNKNOWN) |
| table3 | implied.late is a number | base (SAT) | text-implied (UNAVAILABLE) |
| table3 | presence cm_zero.late_five_zero | base (SAT) | blank-cm_zero-late_five_zero (UNAVAILABLE) |
| table3 | one cm_zero row present | base (SAT) | norow-cm_zero (UNAVAILABLE) |
| table3 | cm_zero row not repeated | base (SAT) | repeat-cm_zero (UNKNOWN) |
| table3 | cm_zero.late_five_zero is a number | base (SAT) | text-cm_zero (UNAVAILABLE) |
| table3 | case.late whole | base (SAT) | frac-case (UNKNOWN) |
| table3 | implied.late whole | base (SAT) | frac-implied (UNKNOWN) |
| table3 | cm_zero.late_five_zero whole | base (SAT) | frac-cm_zero (UNKNOWN) |
| tolerance-percentage | term dot.on_time | base (SAT) | term-on_time (UNSAT) |
| tolerance-percentage | term dot.cancelled | base (SAT) | term-cancelled (UNSAT) |
| tolerance-percentage | term dot.diverted | base (SAT) | term-diverted (UNSAT) |
| tolerance-percentage | term dot.scheduled (total) | base (SAT) | term-scheduled (UNSAT) |
| tolerance-percentage | term dot.carrier_delay_pct | base (SAT) | term-carrier_delay_pct (UNSAT) |
| tolerance-percentage | term dot.weather_pct | base (SAT) | term-weather_pct (UNSAT) |
| tolerance-percentage | term dot.nas_pct | base (SAT) | term-nas_pct (UNSAT) |
| tolerance-percentage | term dot.security_pct | base (SAT) | term-security_pct (UNSAT) |
| tolerance-percentage | term dot.late_aircraft_pct | base (SAT) | term-late_aircraft_pct (UNSAT) |
| tolerance-percentage | upper tolerance edge | upper-on (SAT) | upper-out (UNSAT) |
| tolerance-percentage | upper edge one flight | upper-inside (SAT) | upper-over (UNSAT) |
| tolerance-percentage | lower tolerance edge | lower-on (SAT) | lower-out (UNSAT) |
| tolerance-percentage | allocations stop at zero | clip-in (SAT) | clip-out (UNSAT) |
| tolerance-percentage | presence dot.scheduled | base (SAT) | blank-dot-scheduled (UNAVAILABLE) |
| tolerance-percentage | presence dot.on_time | base (SAT) | blank-dot-on_time (UNAVAILABLE) |
| tolerance-percentage | presence dot.cancelled | base (SAT) | blank-dot-cancelled (UNAVAILABLE) |
| tolerance-percentage | presence dot.diverted | base (SAT) | blank-dot-diverted (UNAVAILABLE) |
| tolerance-percentage | presence dot.carrier_delay_pct | base (SAT) | blank-dot-carrier_delay_pct (UNAVAILABLE) |
| tolerance-percentage | presence dot.weather_pct | base (SAT) | blank-dot-weather_pct (UNAVAILABLE) |
| tolerance-percentage | presence dot.nas_pct | base (SAT) | blank-dot-nas_pct (UNAVAILABLE) |
| tolerance-percentage | presence dot.security_pct | base (SAT) | blank-dot-security_pct (UNAVAILABLE) |
| tolerance-percentage | presence dot.late_aircraft_pct | base (SAT) | blank-dot-late_aircraft_pct (UNAVAILABLE) |
| tolerance-percentage | one dot row present | base (SAT) | norow-dot (UNAVAILABLE) |
| tolerance-percentage | dot row not repeated | base (SAT) | repeat-dot (UNKNOWN) |
| tolerance-percentage | dot.scheduled is a number | base (SAT) | text-dot (UNAVAILABLE) |
| tolerance-percentage | dot.scheduled whole | base (SAT) | frac-dot (UNKNOWN) |
| tolerance-percentage | dot minimum zero | base (SAT) | negative-dot (UNKNOWN) |
| tolerance-two-flights | term dot.scheduled | base (SAT) | term-scheduled (UNSAT) |
| tolerance-two-flights | term dot.on_time | base (SAT) | term-on_time (UNSAT) |
| tolerance-two-flights | term dot.cancelled | base (SAT) | term-cancelled (UNSAT) |
| tolerance-two-flights | term dot.diverted | base (SAT) | term-diverted (UNSAT) |
| tolerance-two-flights | term dot.carrier_delay | base (SAT) | term-carrier_delay (UNSAT) |
| tolerance-two-flights | term dot.weather | base (SAT) | term-weather (UNSAT) |
| tolerance-two-flights | term dot.nas | base (SAT) | term-nas (UNSAT) |
| tolerance-two-flights | term dot.security | base (SAT) | term-security (UNSAT) |
| tolerance-two-flights | term dot.late_aircraft | base (SAT) | term-late_aircraft (UNSAT) |
| tolerance-two-flights | upper tolerance edge | upper-on (SAT) | upper-out (UNSAT) |
| tolerance-two-flights | lower tolerance edge | lower-on (SAT) | lower-out (UNSAT) |
| tolerance-two-flights | allocations stop at zero | clip-in (SAT) | clip-out (UNSAT) |
| tolerance-two-flights | presence dot.scheduled | base (SAT) | blank-dot-scheduled (UNAVAILABLE) |
| tolerance-two-flights | presence dot.on_time | base (SAT) | blank-dot-on_time (UNAVAILABLE) |
| tolerance-two-flights | presence dot.cancelled | base (SAT) | blank-dot-cancelled (UNAVAILABLE) |
| tolerance-two-flights | presence dot.diverted | base (SAT) | blank-dot-diverted (UNAVAILABLE) |
| tolerance-two-flights | presence dot.carrier_delay | base (SAT) | blank-dot-carrier_delay (UNAVAILABLE) |
| tolerance-two-flights | presence dot.weather | base (SAT) | blank-dot-weather (UNAVAILABLE) |
| tolerance-two-flights | presence dot.nas | base (SAT) | blank-dot-nas (UNAVAILABLE) |
| tolerance-two-flights | presence dot.security | base (SAT) | blank-dot-security (UNAVAILABLE) |
| tolerance-two-flights | presence dot.late_aircraft | base (SAT) | blank-dot-late_aircraft (UNAVAILABLE) |
| tolerance-two-flights | one dot row present | base (SAT) | norow-dot (UNAVAILABLE) |
| tolerance-two-flights | dot row not repeated | base (SAT) | repeat-dot (UNKNOWN) |
| tolerance-two-flights | dot.scheduled is a number | base (SAT) | text-dot (UNAVAILABLE) |
| tolerance-two-flights | dot.scheduled whole | base (SAT) | frac-dot (UNKNOWN) |
| tolerance-two-flights | allowance reaching the minimum is cut and decided | base (SAT) | negative-dot (UNSAT) |
| tolerance-two-flights | dot minimum zero | zero-fit (SAT) | zero-below (UNSAT) |
| wide | term dot.scheduled | base (SAT) | term-scheduled (UNSAT) |
| wide | term dot.on_time | base (SAT) | term-on_time (UNSAT) |
| wide | term dot.cancelled | base (SAT) | term-cancelled (UNSAT) |
| wide | term dot.diverted | base (SAT) | term-diverted (UNSAT) |
| wide | term dot.carrier_delay | base (SAT) | term-carrier_delay (UNSAT) |
| wide | term dot.weather | base (SAT) | term-weather (UNSAT) |
| wide | term dot.nas | base (SAT) | term-nas (UNSAT) |
| wide | term dot.security | base (SAT) | term-security (UNSAT) |
| wide | term dot.late_aircraft | base (SAT) | term-late_aircraft (UNSAT) |
| wide | upper tolerance edge | upper-on (SAT) | upper-out (UNSAT) |
| wide | lower tolerance edge | lower-on (SAT) | lower-out (UNSAT) |
| wide | allocations stop at zero | clip-in (SAT) | clip-out (UNSAT) |
| wide | presence dot.scheduled | base (SAT) | blank-dot-scheduled (UNAVAILABLE) |
| wide | presence dot.on_time | base (SAT) | blank-dot-on_time (UNAVAILABLE) |
| wide | presence dot.cancelled | base (SAT) | blank-dot-cancelled (UNAVAILABLE) |
| wide | presence dot.diverted | base (SAT) | blank-dot-diverted (UNAVAILABLE) |
| wide | presence dot.carrier_delay | base (SAT) | blank-dot-carrier_delay (UNAVAILABLE) |
| wide | presence dot.weather | base (SAT) | blank-dot-weather (UNAVAILABLE) |
| wide | presence dot.nas | base (SAT) | blank-dot-nas (UNAVAILABLE) |
| wide | presence dot.security | base (SAT) | blank-dot-security (UNAVAILABLE) |
| wide | presence dot.late_aircraft | base (SAT) | blank-dot-late_aircraft (UNAVAILABLE) |
| wide | one dot row present | base (SAT) | norow-dot (UNAVAILABLE) |
| wide | dot row not repeated | base (SAT) | repeat-dot (UNKNOWN) |
| wide | dot.scheduled is a number | base (SAT) | text-dot (UNAVAILABLE) |
| wide | dot.scheduled whole | base (SAT) | frac-dot (UNKNOWN) |
| wide | allowance reaching the minimum is cut and decided | base (SAT) | negative-dot (UNSAT) |
| wide | dot minimum zero | zero-fit (SAT) | zero-below (UNSAT) |
