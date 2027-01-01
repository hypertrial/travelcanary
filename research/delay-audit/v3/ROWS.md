# Rows a reader must emit: delay audit, flight months November 2023 to October 2026

This document is self-contained. It says what to read, which rows to write, and which units each claim covers.
Preparation only: no result is a study result. Differences from the November 2025 specification are listed at the end.

## 1. Inputs and output

The program receives one argument: the path of `job.json` (layout in `SECOND_READER_BRIEF.md`).

There are 73 source files: 36 DOT PDFs, 36 BTS ZIPs and one claimed-values CSV. Tell them apart by their first bytes, not
by name or `id`: a PDF starts `%PDF`, a ZIP starts `PK\x03\x04`, anything else is the claimed-values CSV (but see section
7). The order of `sources` carries no meaning. The month of a PDF or ZIP comes from its content (sections 3 and 4). Stop
with an error on two PDFs or two ZIPs of one month, on a month with only one of the two, and on a second claimed file.
A run may hold any set of months (one month, or all 36).

Write a row only for a table that `job.json` lists. Write the year copies (`dotrows`, `cms_counts`, `cms_late` in `audit/YYYY`) only when
`job.json` lists the claim `period`, and the study copies (in `audit`) only when it lists any of the study claims of
section 6. A run on all 36 months lists all of them; a one-month run lists none.

Write one JSON object per line to `output`. Two forms:

- `{"rows": [unit_ref, table, source_sha256, [{field: text}, ...]]}`. `source_sha256` is that of the file the row was read
  from. Each object holds every field of the table and no other. Every value is a JSON string.
- `{"pairs": [claim_id, [unit_ref, ...]]}`.

Do not write `verdicts` lines. A line may hold at most 1,000 rows or units and 64 MiB; a claim or unit may span several
lines. There is no required order of lines, rows or fields. Rows are compared as a multiset per unit: every byte of every
value counts, and a repeated row counts twice. No row locator is written.

Field kinds are `number` or `text`. Both are written as strings, rendered as stated below; never reformat a number beyond
what is stated.

## 2. Unit names

| level | name | example |
|---|---|---|
| study | `audit` | `audit` |
| year | `audit/YYYY` | `audit/2024` |
| carrier-month | `audit/YYYY/YYYY-MM/CC` | `audit/2024/2024-07/WN` |
| carrier-day | `audit/YYYY/YYYY-MM/CC/YYYY-MM-DD` | `audit/2024/2024-07/WN/2024-07-22` |

The years are calendar years: 2023 (November and December only), 2024, 2025, 2026 (January to October).
`CC` is the BTS two-character carrier code (column `Reporting_Airline`).

| Name printed in Table 7A | CC |
|---|---|
| ALASKA AIRLINES | AS |
| ALLEGIANT AIR | G4 |
| AMERICAN AIRLINES | AA |
| DELTA AIR LINES | DL |
| ENDEAVOR AIR | 9E |
| ENVOY AIR | MQ |
| FRONTIER AIRLINES | F9 |
| HAWAIIAN AIRLINES | HA |
| JETBLUE AIRWAYS | B6 |
| PSA AIRLINES | OH |
| REPUBLIC AIRWAYS | YX |
| SKYWEST AIRLINES | OO |
| SOUTHWEST AIRLINES | WN |
| SPIRIT AIRLINES | NK |
| UNITED AIRLINES | UA |

A printed footnote mark (digit or `*`) after a name is not part of the name. Stop on a name not in this table, and on a
carrier printed twice in one month.

Which tables each level holds:

| level | tables | from |
|---|---|---|
| carrier-day | `flight` | BTS |
| carrier-day | `day_counts`, `day_late`, `day_late_causes`, `day_zero` | claimed |
| carrier-month | `dot`, `dotrows` | DOT |
| carrier-month | `days_counts`, `days_late`, `days_late_causes`, `days_zero` | claimed (copies) |
| carrier-month | `cm_counts`, `cm_late`, `cm_zero`, `implied`, `case` | claimed |
| year | `dotrows` | DOT (copies) |
| year | `cms_counts`, `cms_late` | claimed (copies) |
| year | `period` | claimed |
| study | `dotrows` | DOT (copies) |
| study | `cms_counts`, `cms_late`, `cms_zero` | claimed (copies) |
| study | `study_counts`, `study_late`, `study_zero`, `dot_total`, `share`, `wn_gaps`, `subsets` | claimed |
| study | `study_implied` | claimed (copies) |

## 3. From each DOT PDF: tables `dot` and `dotrows`

Source: "TABLE 7A. CAUSES OF DELAY, BY REPORTING OPERATING CARRIER" of that month. The line after the title is the month in
words (`NOVEMBER 2025`); it gives `YYYY-MM`. One `dot` row and one `dotrows` row for each carrier line. The `TOTAL` line is
not a row. Both go in the carrier-month unit. The same `dotrows` row, unchanged, also goes in the year unit of its month
and in the study unit `audit`. `dot` has no copies.

Text format of every figure: as printed, with thousands commas, percent signs and footnote marks removed. Counts are plain
digits (`19752`, `0`). Percentages keep exactly two decimals with one digit or more before the point (`0.05`, `10.28`).
Stop on any other cell content.

Table `dot` fields (all `number`), in the order of the printed columns:

| field | printed column |
|---|---|
| `scheduled` | TOTAL RECORDS |
| `on_time` | ON TIME |
| `cancelled` | CANCELLED |
| `diverted` | DIVERTED |
| `carrier_delay` | AIR CARRIER DELAY |
| `carrier_delay_pct` | % AIR CARRIER DELAY |
| `weather` | EXTREME WEATHER DELAY |
| `weather_pct` | % EXTREME WEATHER DELAY |
| `nas` | NATIONAL AVIATION SYSTEM DELAY |
| `nas_pct` | % NATIONAL AVIATION SYSTEM DELAY |
| `security` | SECURITY DELAY |
| `security_pct` | % SECURITY DELAY |
| `late_aircraft` | LATE ARRIVING AIRCRAFT DELAY |
| `late_aircraft_pct` | % LATE ARRIVING AIRCRAFT DELAY |

The printed "% ON TIME", "% CANCELLED" and "% DIVERTED" columns are not emitted.

Table `dotrows`: the same 14 fields with the same text, plus `unit` (the carrier-month unit name, also in the year and
study copies), `carrier` (`CC`) and `month` (`YYYY-MM`), all `text`.

### Facts about the 36 PDFs

- Each holds the Table 7A title exactly once (page 29 in 24 files, page 33 in 12).
- The October 2024 title reads "TABLE 7A. CAUSES OF DELAY* BY REPORTING OPERATING CARRIER" (asterisk, no comma).
- The column header wraps differently from month to month. Column positions and order are the same.
- The first column's label is `CARRIER`, `CARRIER*` (2024-10) or `CARRIER1` (several months).
- June 2026 prints "FLIGHT OPERATIONS SCHEDULED" wording, with a footnote mark, over the first two columns in place of the
  carrier and total-records labels. The columns themselves are the same.
- Carrier names carry footnote digits in some months (for example `ALASKA AIRLINES2`, `DELTA AIR LINES1`,
  `HAWAIIAN AIRLINES2`).
- A month lists 12 to 15 carriers; not every carrier appears in every month.
- Footnotes below the table differ by month. In April 2024 one says a carrier revised its flight count and the table
  reflects it; read the table as printed.

## 4. From each BTS ZIP: table `flight`

One row for every data record of the CSV (the header is not a record). The row goes in the carrier-day unit of its
`Reporting_Airline` and `FlightDate`. `FlightDate` is used as printed (`YYYY-MM-DD`). All records of one ZIP are in one
month, which is the ZIP's month; stop if not. A value is the field's content without CSV quotes. No copies.

| field | kind | text |
|---|---|---|
| `row` | text | position of the record in its CSV: the first data record is `1`; plain digits, restarting in each file |
| `cancelled` | number | column `Cancelled`, verbatim (for example `0.00`) |
| `diverted` | number | column `Diverted`, verbatim |
| `arr_delay` | number | column `ArrDelay`, verbatim; empty string when empty (for example `-1.00`) |
| `arr_del15` | number | column `ArrDel15`, verbatim; empty string when empty |
| `carrierdelay` | number | column `CarrierDelay`, verbatim; empty string when empty |
| `weatherdelay` | number | column `WeatherDelay`, same rule |
| `nasdelay` | number | column `NASDelay`, same rule |
| `securitydelay` | number | column `SecurityDelay`, same rule |
| `lateaircraftdelay` | number | column `LateAircraftDelay`, same rule |
| `div_airport_landings` | number | column `DivAirportLandings`, verbatim (for example `0`, `9`) |
| `unattributed_minutes` | number | derived, below; always two decimals (`0.00`, `37.00`, `-5.00`; never `-0.00`) |
| `ambiguous` | number | derived, below; `1` or `0` |

The derived fields use the numeric values of the raw columns. "Empty" means the field holds no text. Stop with an error
on any non-empty text in these columns that is not a number (`div_airport_landings` is only copied).

Let C = `Cancelled`, D = `Diverted`, A = `ArrDelay`, F = `ArrDel15`, and K1..K5 = the five cause columns.

A record is **ambiguous** (`1`) when at least one of these holds, otherwise `0`:

1. C is empty, or D is empty.
2. C is neither 0 nor 1, or D is neither 0 nor 1.
3. C = 1 and D = 1.
4. C = 0 and D = 0, and any of: A is empty; F is empty; F is neither 0 nor 1; exactly one of "A >= 15" and "F = 1" is true.

A record is **late** when C = 0, D = 0, A is present and A >= 15, and F = 1.

A record is **complete** when each of K1..K5 is present and is 0 or more.

**`unattributed_minutes`** is A - (K1 + K2 + K3 + K4 + K5) for a record that is both late and complete, and `0.00` for
every other record.

### Facts about the 36 ZIPs

- Each holds one CSV named `On_Time_Reporting_Carrier_On_Time_Performance_(1987_present)_<year>_<month>.csv` and a
  `readme.html` to ignore.
- The header line is identical in all 36. It and every record end with a trailing comma, so the last column is empty and
  unnamed. Lines end in LF. Text fields are quoted and some contain commas; many numbers are unquoted.
- `Cancelled` and `Diverted` read `0.00` or `1.00`; `ArrDel15` also empty. `ArrDelay` is empty or a signed number with two
  decimals. The cause columns are empty or non-negative with two decimals. `DivAirportLandings` is empty, `0`, `1`, `2`,
  `3` or `9`. `Reporting_Airline` is one of the 15 codes of section 2.

## 5. From the claimed-values CSV

Columns: `claim_id, unit_ref, table, field, value, source`. Only `claim_id`, `unit_ref`, `table`, `field` and `value`
matter. Values are copied byte for byte; never compute, reformat or fill one.

**Skip every line whose `table` is empty** (notes that no claim tests; they also have no unit to emit).

Group the other lines by (`unit_ref`, `table`). Each group is **one row** of that table, in unit `unit_ref`. The row holds
every field of the table: the `value` of the line with that `field`; `""` when there is no line; and for the field `unit`,
the row's `unit_ref`. Lines of different `claim_id` that give the same field of the same group agree and make one value.
Skip a line whose table `job.json`
lacks. Stop if they disagree, if a line names `unit`, or if it names a field its table lacks.

Copies, each with exactly the same field values (so `unit` is still the original unit name) and the same `source_sha256`:

- each `day_*` row also in its carrier-month unit (`unit_ref` without the last part), as `days_counts`, `days_late`,
  `days_late_causes` or `days_zero`;
- each `cm_counts` and `cm_late` row also in the year unit of its month, as `cms_counts` and `cms_late`;
- each `cm_counts`, `cm_late` and `cm_zero` row also in `audit`, as `cms_counts`, `cms_late` and `cms_zero`. `cm_zero`
  has no year copy.

- each `implied` row also in `audit`, as `study_implied`, which has only `unit` (the carrier-month unit name) and `gap`.

No other table is copied. A claimed row is emitted whether or not its month's PDF or ZIP is a source, so a run on fewer
than 36 months is given a claimed file cut to those months.

| table | fields (`unit` is `text`, all others `number`) |
|---|---|
| `day_counts`, `days_counts`, `cm_counts`, `cms_counts` | `unit`, `rows`, `ambiguous_outcome`, `cancelled`, `diverted` |
| `day_late`, `days_late` | `unit`, `late_arrivals`, `late_code_9` |
| `day_late_causes`, `days_late_causes` | `unit`, `late_missing_any_cause`, `late_cause_conserving` |
| `day_zero`, `days_zero` | `unit`, `late_five_zero`, `late_five_zero_code_9`, `five_zero_arrival_delay_minutes` |
| `cm_late`, `cms_late` | `unit`, `late_arrivals`, `late_code_9`, `late_missing_any_cause`, `late_cause_conserving`, `wn_window_late`, `other_window_late`, `f9_missing`, `oo_code9` |
| `cm_zero`, `cms_zero` | `unit`, `late_five_zero`, `late_five_zero_code_9`, `five_zero_arrival_delay_minutes`, `wn_window_zero`, `other_window_zero`, `sep_oct_2025_zero`, `wn_zero`, `oo_zero_code9` |
| `implied` | `late`, `cause_sum`, `gap` |
| `study_implied` | `unit`, `gap` |
| `case` | `late`, `cause_sum`, `gap`, `zeros`, `gap_less_z`, `ambiguous`, `scheduled`, `on_time`, `cancelled`, `diverted`, `bts_rows`, `bts_late`, `rows_diff`, `late_diff`, `late_pct`, `pct_sum`, `pct_upper`, `pct_centre`, `shortfall`, `carrier_delay`, `weather`, `nas`, `security`, `late_aircraft`, `carrier_delay_pct`, `weather_pct`, `nas_pct`, `security_pct`, `late_aircraft_pct`, `range_low`, `range_high`, `substitute`, `new_gap` |
| `period` | `carrier_months`, `rows`, `dot_late`, `late_arrivals` |
| `study_counts` | `rows`, `ambiguous_outcome` |
| `study_late` | `late_arrivals`, `late_code_9`, `late_missing_any_cause`, `late_cause_conserving` |
| `study_zero` | `late_five_zero`, `late_five_zero_code_9`, `five_zero_arrival_delay_minutes` |
| `dot_total` | `rows`, `scheduled`, `on_time`, `cancelled`, `diverted`, `late`, `cause_sum`, `gap` |
| `share` | `excluded_rows`, `excluded_pct` |
| `wn_gaps` | `gap_sum` |
| `subsets` | `wn_window_late`, `other_window_late`, `f9_missing`, `oo_code9`, `wn_window_zero`, `other_window_zero`, `sep_oct_2025_zero`, `wn_zero`, `oo_zero_code9` |

The `tables` list in `job.json` gives the same field names.

## 6. Pairs: the units of each claim

Write pairs for every claim in `job.json` (use only its `id`), each unit once, whether or not the unit has rows.

| claims | units |
|---|---|
| `day-counts`, `day-late`, `day-late-causes`, `day-zero` | every (carrier, flight date) with at least one BTS record, as carrier-day names |
| `counts`, `wide`, `percentages`, `cm-counts`, `cm-late`, `cm-zero`, `rows-match`, `cancelled-match`, `diverted-match`, `counts-net-zeros`, `dotrows-dot` | one carrier-month for each carrier line of each Table 7A |
| `gap-zero`, `gap-1`, `gap-2`, `gap-10-37` | the units of the claimed lines whose `claim_id` is that claim |
| `table3` | the units of the claimed lines whose `claim_id` is `table3`, in every month that has them |
| `period` | `audit/YYYY` for each calendar year of the source months |
| `study-counts`, `study-late`, `study-zero`, `dot-study`, `excluded-share`, `southwest-gap-sum`, `subsets` | `audit` |
| `case-yx` | `audit/2025/2025-09/YX` |
| `case-delta` | `audit/2024/2024-04/DL` |
| `case-jetblue`, `case-table4`, `case-range`, `case-substitute` | `audit/2025/2025-11/B6` |
| `case-southwest`, `tolerance-percentage` | `audit/2026/2026-10/WN` |
| `tolerance-two-flights`, `boundary-two-flights` | `audit/2025/2025-11/WN` |

A run on fewer than 36 months is given only the claims that have a unit in it; year and study claims need all 36.

## 7. Worked-example files

Bettong also runs the program over the files of a worked example, and compares its rows with the cases. Then `sources`
holds only such files (one or more). Each is a CSV whose header is exactly `unit_ref,table,row,field,value`.

- One output row for each distinct (`unit_ref`, `table`, `row`) of a file. `row` only groups the lines; the table field
  also called `row` is an ordinary `field`.
- The row holds every field of the table, `value` copied byte for byte, and `""` for a field with no line.
- Nothing is derived or added: no copies, no `unit` filled in, no derived field recomputed.
- `source_sha256` is that of the file.
- The output must also hold at least one `pairs` line. These pairs are not compared: write, for each claim in `job.json`,
  the `unit_ref` values of the files.

Stop on two different values for one field of a group, a field the table lacks, or case files mixed with other sources.

## Changes since the one-month version

- Section 1: 73 sources; the month comes from content; several PDFs and ZIPs; new stop conditions; field kinds named;
  rows and copies only as far as `job.json` asks.
- Section 2: year and study units; table of levels; stop on unknown or repeated carrier.
- Section 3: any month; `dotrows` copied to year and study units; facts about 36 PDFs.
- Section 4: any month; `row` restarts per file; one month per ZIP; facts about 36 ZIPs.
- Section 5: lines with an empty `table` are skipped; `cms_*` copies; tables `period`, `study_counts`, `study_late`,
  `study_zero`, `dot_total`, `share`, `wn_gaps`, `subsets`.
- Section 6: `gap-2`, `period`, seven study claims, `case-yx`, `case-delta`, `case-southwest`, `tolerance-percentage`;
  `table3` units from the claimed file in place of fixed November units.
- Section 7: same rule; "no copies" now also covers `cms_*` and `study_implied`.
- Later addition: table `study_implied` (sections 2 and 5) and claim `dotrows-dot` (section 6).
- `cms_zero` is no longer copied to year units (sections 1, 2 and 5): no year claim uses it. It stays in `audit`.
