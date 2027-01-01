# Worked example notes

Written from `documents/manual.md` only. `generate.py` writes `example.json` and one CSV per case (38 claims, 939
cases). It asserts a verdict typed by the author for every case, and the hand values below against its own evaluator.
Bettong, the readers and the checkers were not run.

## Common rules (sections 1, 2, 8, 9, 19, 27)

- All figures are exact except where a section gives an allowance. The only missing code is the empty text.
- Only the numbers of `dot` and `dotrows` have a minimum (0). No maximum. An allowance interval is cut at 0, and an
  interval wholly below 0 is UNKNOWN.
- No reported row, or a needed reported number blank: UNAVAILABLE. Repeated reported row: UNKNOWN.
- Record table with no row: UNAVAILABLE. Stated row count wrong: UNKNOWN. Summed record number blank in some rows:
  UNKNOWN; in every row: UNAVAILABLE.
- A blank flight value used by a presence condition leaves the record out. Blank `study_implied.gap`: UNKNOWN, also
  when all are blank.
- Selectors (section 27, owner decision a): `dotrows.carrier` and `dotrows.month` in cm-late, cm-zero and
  southwest-gap-sum. Blank or unlisted and needed to decide whether the row is taken: UNKNOWN, also when blank in
  every row. In southwest-gap-sum a row that the other selector already leaves out is not read.
- Zero scheduled flights (section 5, owner decision h, as rewritten): in percentages, tolerance-percentage and
  case-southwest UNKNOWN when every equation can hold and UNSAT when not. Every other claim, case-range included,
  decides a zero row by its equations. These cases state both sides of every equation; the outcome is `unknown`.
- Case ids are lower case and at most 64 characters (carrier codes in ids are lower case; unit names are not).

## Rules by claim, with the fitting case worked by hand

Base carrier-month: scheduled 100, on time 80, cancelled 3, diverted 1, causes 6, 1, 5, 0, 4 (sum 16), percentages
the same numbers with two decimals. 80 + 3 + 1 = 84.

### Allocation models

| claim | rule in words | hand work |
| --- | --- | --- |
| counts | scheduled = on time + cancelled + diverted + five cause counts, each +-1/2 | low 84+5.5+0.5+4.5+0+3.5 = 98; high 84+6.5+1.5+5.5+0.5+4.5 = 102.5; 100 inside: SAT |
| wide | same, each +-1 | 84+5+0+4+0+3 = 96; 84+7+2+6+1+5 = 105: SAT |
| percentages | same, each cause = scheduled x printed percentage / 100, percentage +-0.005; counts ignored; zero scheduled UNKNOWN | 84+5.995+0.995+4.995+0+3.995 = 99.98; 100+5x0.005 = 100.025: SAT |
| tolerance-percentage | as percentages, +-0.01 | 99.96 to 100.05: SAT |
| tolerance-two-flights | as counts, +-2 | 84+4+0+3+0+2 = 93; 84+8+3+7+2+6 = 110: SAT |
| boundary-two-flights | scheduled = on+canc+div + counts + 10, exact | 84+16+10 = 110 = 110: SAT |
| counts-net-zeros | counts model with cm_zero.late_five_zero added, exact | scheduled 102, zeros 2: 100 to 104.5 holds 102: SAT |

Near misses (contradict, fit with doubled limits): counts scheduled 103 (98 to 102.5; doubled 96 to 105). wide 106
(doubled 93 to 110). percentages carrier 6.03 (right side from 100.01; doubled from 99.99). tolerance-percentage 6.06
(from 100.02; doubled from 99.98). two-flights 111 (doubled 87 to 120). zeros 105 (doubled 98 to 107).

Percentages at the minimum (both percentage claims), scheduled 100: five percentages 0.00 with on time 96 give
100 to 100.025 (100 to 100.05 at +-0.01), SAT; on time, cancelled, diverted 0 with five times 20.00 give 99.975 to
100.025, SAT. Scheduled 0, all zero: 0 = 0 to 0 holds, so UNKNOWN. Scheduled 0, on time 5: 0 against 5, UNSAT.

Negative figures: weather -1 is UNKNOWN under counts (-1.5 to -0.5) and decided under wide (cut to 0 to 0; right side
96 to 103, SAT), as section 19 says.

### Gap claims (section 16)

Each has: scheduled = on+canc+div+late; cause_sum = sum of the five printed counts; late = cause_sum + gap.

| claim | gap condition | hand work |
| --- | --- | --- |
| gap-zero | gap = 0; third equation written late = cause_sum | 100=84+16; 16=16; 16=16; 0=0: SAT |
| gap-1 | plus: gap = 1; minus: gap = -1 | carrier 5: 100=100; 15=15; 16=15+1; 1=1: plus SAT. carrier 7: 17, -1 |
| gap-2 | plus: gap = 2; minus: gap = -2 | carrier 4: 100=100; 14=14; 16=14+2; 2=2. carrier 8: 18, -2 |
| gap-10-37 | gap >= 10 and gap <= 37 | on 44: late 100-48 = 52; 16=16; 52=16+36; 36>=10; 36<=37: SAT. 10, 37 SAT; 9, 38 UNSAT |

### Carrier-day claims (sections 11 to 13)

Conditions: cancelled, diverted = 0 or 1 and present. Late: C=0, D=0, arr_delay present and >= 15, ArrDel15 = 1.
Complete: five causes present and each >= 0. Five zeros: five causes present and each = 0. Number of records not
stated. Filter-only blanks leave the record out.

Rows (r = flight row): r1 late, five zeros, landings 9, 20 unattributed; r2 late, complete, conserving; r3 late, one
cause blank; r4 14 minutes, landings 9; r5 cancelled; r6 diverted; r7 Cancelled blank, Diverted 1; r8 late, one cause
-1; r9 ArrDel15 blank; r10 Cancelled 2; r11 late, complete, 8 unattributed; r12 both 1.

| claim | rule in words | hand work |
| --- | --- | --- |
| day-counts | rows = all records; ambiguous = ambiguous 1; cancelled = C1 D0; diverted = C0 D1 | 12; r7,r9,r10,r12 = 4; r5 = 1; r6 = 1 |
| day-late | late records; those with landings present and 9 | r1,r2,r3,r8,r11 = 5; r1 = 1 |
| day-late-causes | missing + (late with all five present) = late; conserving = late, complete, unattributed 0 | 1 (r3) + 4 (r1,r2,r8,r11) = 5; r2 only = 1 |
| day-zero | late five zeros; those with landings 9; minutes = unattributed summed over ALL records | r1 = 1; r1 = 1; 20+8 = 28 (study wording would give 20; that is a case, UNSAT against 28) |

`day_late_causes` "all five causes present" is read as present (non-blank), not "complete", so r8 is not "missing".

### Carrier-month claims (section 14)

Day figures are summed; number of days not stated. cm-late and cm-zero need exactly one dotrows row. A subset column
= day sum x (1 if that row is in the subset, else 0), written as the count of matching dotrows rows (0 or 1). Both
selectors are read for every unit, including "all months" and "every carrier" conditions that keep every listed code.

| claim | hand work (unit WN 2026-03) |
| --- | --- |
| cm-counts | days (50,1,2,0)+(50,0,1,1) = 100, 1, 3, 1: SAT |
| cm-late | days late (10,1)+(6,0) = 16, 1; causes (2,5)+(1,3) = 3, 8; wn_window 16x1 = 16; other 16x0; f9 3x0; oo 1x0: SAT |
| cm-zero | days (3,1,40)+(2,0,-5) = 5, 1, 35; wn_window 5; other 0; Sep/Oct 2025 0; wn_zero 5; oo 0: SAT |

Subsets: wn_window (WN, 2026-03 to 10); other_window (any other listed carrier, same months); f9_missing (F9, all
months, late missing); oo_code9 (OO, all, code 9); cm-zero likewise, plus sep_oct_2025 (every carrier, two months),
wn_zero (WN, all), oo_zero_code9 (OO, all). One case for each of the 36 months, carriers in turn, so all 15 codes and
36 months occur.

### Study and year claims (sections 21 to 23, 26)

| claim | rule in words | hand work |
| --- | --- | --- |
| study-counts | each figure = sum over 503 cms_counts rows | rows 3 + 502x2 = 1007; ambiguous 1: SAT |
| study-late | same over 503 cms_late rows | first (5,1,2,3), 502 x (1,0,0,1): 507, 1, 2, 505 |
| study-zero | same over 503 cms_zero rows | (4,1,-5.00) + (0,0,12.50): 4, 1, 7.50 |
| dot-study | rows = count of dotrows (not stated); four sums; sum scheduled = sum on+canc+div + late; cause_sum = sum of five; late = cause_sum + gap | one row 13/7/1/0, one all zero, 501 rows 10/7/1/0, causes 2 each: rows 503; scheduled 13+5010 = 5023; on 502x7 = 3514; canc 502; div 0; 3514+502+0+1007 = 5023; causes 502x2 = 1004; 1004+3 = 1007 |
| period | carrier_months = dotrows rows; sum scheduled = sum on+canc+div + dot_late; rows, late_arrivals = cms sums; each cms table holds carrier_months rows | 3; 100+50+10 = 160 = 127+4+2+27; 100+49+10 = 159; 15+9+2 = 26 |
| excluded-share | 503 dotrows, 503 study_implied; pct (2 decimals) x dotrows rows / 100 = excluded_rows; excluded_rows = rows with gap >= 10 plus rows with gap <= -10 | 25+25 = 50; 9.94x5.03 = 49.9982, range 49.97305 to 50.02335 holds 50. 9.95: from 50.02335, no; doubled from 49.9982, yes |
| southwest-gap-sum | 503 dotrows; over WN rows in the window, scheduled = on+canc+div+five counts+gap_sum | 8 rows of 13/7/1/0, causes 2: 104 = 56+8+0+16+24 |

southwest-gap-sum selectors, each worked on one row of the fitting case: WN 2026-03 with carrier blank or `ZZ`, or
month blank or `2026-11`: the other selector keeps the row, so UNKNOWN. WN 2024-07 with carrier blank or `ZZ`: the
month leaves it out, not read, SAT with the same sum. AA 2026-03 with month blank or `2026-11`: the carrier leaves it
out, SAT. AA 2024-07 with both blank: neither leaves it out, UNKNOWN. Blank in every row: UNKNOWN.
| subsets | each column = sum of that column over 503 cms_late or cms_zero | late: 7+502x1 = 509, 8, 9, 10; zero: 11+100 = 111, 12, 13, 14, 15 |

### Cross-source and single carrier-month claims (sections 15, 17, 18, 24, 25)

All exact unless stated. One unit each; only reported tables except dotrows-dot.

| claim | rule in words | hand work |
| --- | --- | --- |
| rows-match | cm_counts.rows = dot.scheduled | 100 = 100 |
| cancelled-match | cm_counts.cancelled = dot.cancelled | 3 = 3 |
| diverted-match | cm_counts.diverted = dot.diverted | 1 = 1 |
| table3 | case late, cause_sum, gap = implied; case zeros = cm_zero.late_five_zero; case gap = zeros + gap_less_z | 16=16; 15=15; 1=1; 1=1; 1=1+0 |
| case-yx | case.ambiguous = cm_counts.ambiguous_outcome | 7 = 7 |
| case-jetblue | four case fields = dot; scheduled = on+canc+div+case.late; case.late = cm_late.late_arrivals | 100,80,3,1 equal; 100 = 84+16; 16 = 16 |
| case-delta | case.scheduled = dot; dot identity with case.late; bts_rows = cm rows; bts_late = cm late; scheduled = bts_rows+rows_diff; late = bts_late+late_diff | 100=100; 100=84+16; 98=98; 15=15; 100=98+2; 16=15+1 |
| case-southwest | four fields = dot; identity with case.late; late_pct (6 decimals) x S/100 = late; pct_sum = five percentages; pct_upper = pct_sum+0.025; pct_centre = sum S x pct/100; late = S x pct_upper/100 + shortfall | S 300, late 50: 300=300; 240, 8, 2; 300=250+50; 16.666667x3 = 50.000001, range 49.9999995 to 50.0000025; 8+1+4+0+3.64 = 16.64; 16.665; 3x16.64 = 49.92; 3x16.665 = 49.995, +0.005 = 50. Near miss 16.666666 (49.999998). S 0, all zero, upper 0.025: every equation holds (0 = 0; 0.025 = 0 + 0.025), UNKNOWN; with shortfall 1, 0 = 0 + 1 fails, UNSAT. Dot figures at minimum, S 300: on, canc, div 0, late 300, 100.000000x3 = 300; percentages 0.00, sum 0, upper 0.025, centre 0; 3x0.025 = 0.075, +299.925 = 300: SAT |
| case-table4 | five counts and five percentages = dot; cause_sum, pct_sum = their sums | 6,1,5,0,4 twice equal; 16=16 twice |
| case-range | S = dot.scheduled: range_low + S x 0.005/100 = S x pct/100; range_high = S x pct/100 + S x 0.005/100; range_low >= carrier_delay + 1/2 | S 100, pct 6, count 5: 5.995+0.005 = 6; 6.005 = 6.005; 5.995 >= 5.5. Count 0: 5.995 >= 0.5, SAT. Pct 0.00: -0.005+0.005 = 0; 0.005; -0.005 >= 5.5 fails, UNSAT |
| case-substitute | scheduled = on+canc+div + weather+nas+security+late_aircraft + substitute + new_gap (no carrier delay) | 84+10+4+2 = 100 |
| dotrows-dot | exactly one dotrows row; each of the 14 dot figures = its sum over dotrows | 100,80,3,1,6,1,5,0,4 and five percentages equal |

## Objections

None open. Blank `dotrows.month` in cm-late and cm-zero: closed by section 27, Selectors, and owner decision a.
case-range with zero scheduled flights: closed by section 5 and owner decision h as rewritten (not covered, decided
by its equations, UNSAT), which is what `case-range-all-zero` already said.

## A point the manual answers but this example does not exercise

- southwest-gap-sum, a blank number in a row the selectors leave out, or blank in all eight selected rows only.
  Read from "the rows it reads" (section 27) as not read, and UNAVAILABLE, but no case: the cases blank a selected
  row (UNKNOWN) and every row (UNAVAILABLE), which hold under either reading.

## Judgements not raised as objections

- Blank key (`row`, `unit`) is UNKNOWN. The manual does not say; this rests on RULES.md (`missing_key`).
- -1 under `wide` is decided, following section 19. RULES.md and EXAMPLE.md word `min` as applying to "a number"; if the
  tool refuses `wide-minus-one-cut-at-zero`, that is a difference between tool and manual, not a manual ambiguity.
- Text that is not a number: section 19 leaves the refusal to the readers; no case.
- Owner decision e (report the tolerance width in flights) and f, g (labels, reporting) are not verdict rules and are
  not in `rule`.
- `documents.manual` `from` and `to` are null: the manual states no day of force or issue for edition 1.

## Format points the documents do not settle (choices made; check before recording)

1. Constant term: `{"constant": "x", "unit": "u"}`. Count term: `{"count": "table"}` with optional `where`.
2. `times`: a list of `{"field"}`, `{"constant","unit"}` or `{"count","where"}` objects.
3. Constant units built as `1/percentage points of scheduled flights`, `1/percentage points`, `1/carrier_months`.
4. `exact_because` placed inside the `uses` entry, beside `radius`.
5. `expect` is `{}` on claims with no record table. The operator said every case needs an `expect`; EXAMPLE.md and the
   sheet list no such case key, so it is on every claim of `rule` and on no case. If cases really need one, say which
   value.
6. `unknowns` is `{}` in readings (as in EXAMPLE.md) and omitted from equations and `rests_on`. No claim has unknowns:
   section 10 says the printed cause field also stands for the allocation.
7. `present` is used on number fields only (the flight conditions). southwest-gap-sum filters carrier and month by
   `keep` and `drop` alone.
8. `place` is spelled `section N` or `sections N and M`.

## Before recording

Replace the `PLACEHOLDER` author ids. `copies_confirmed`: `documents/manual.md` and `manual.txt` compared with `cmp`,
identical. Sizes: example.json 18 MB, case files 30 MB. Compared again on 1 January 2027 after the manual changed.
