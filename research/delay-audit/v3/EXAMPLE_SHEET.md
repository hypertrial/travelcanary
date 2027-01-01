# Worked example: what to write

You are the worked-example author. Work only from this sheet, `documents/manual.md` (text copy `documents/manual.txt`), and
Bettong's `docs/EXAMPLE.md` and `docs/RULES.md` (in `/Volumes/Mac SSD/hypertrial/bettong-proto/`).
Do not open any contract, program, reader, other example or golden file, run output or note, and do not run
`bettong example --print` or `--frame`, which show more than this sheet. Where the manual does not settle something, say so
in `objections` or report it; do not guess.

## The file

`example.json`, format `bettong.example/1` (or the compact form of `docs/EXAMPLE.md`). Keys, all required except the last:

| key | content |
|---|---|
| `schema` | `bettong.example/1` |
| `author` | `{agent_id, session_id}` |
| `documents` | `{"manual": {"from": day or null, "to": day or null}}` |
| `copies_confirmed` | `["manual"]` after comparing the text copy with the original |
| `rule` | `{tables: [...], claims: [...]}`, your statement of the rule, in the format of `docs/RULES.md` |
| `rests_on` | per claim id and reading id: `reading`, `equations` (one list per equation, in your order), `unknowns`; each a list of `{document, place}` or `"not_found"` |
| `objections` | `[{document, place, text}]`, else `[]` |
| `cases` | each `{id, claim, unit_ref, files, rows, readings, verdict}` |
| `no_near_miss` | optional, `{claim: {reading: why}}` |

A case's `files` entry is `{name, sha256, origin}`, `origin` being `invented` or `cut from a source`. Each file is a CSV beside
`example.json` with the header `unit_ref,table,row,field,value`: one line per field of a row; `row` only groups the lines of one
row (the table field also called `row` is an ordinary `field`). It holds the rows of the cases that name it and no other unit.
Unit names: sections 9 and 20 of the manual. `docs/EXAMPLE.md` says how to work a case and which cases are required.

## Tables

All field ids, kinds and unit spellings. Which you need, and how, you state from the manual. Role, key, row unit,
missing codes, limits, whole numbers and any link between tables are yours to state.

- `dot`: `scheduled` (flights), `on_time` (flights), `cancelled` (flights), `diverted` (flights), `carrier_delay` (flights), `weather` (flights), `nas` (flights), `security` (flights), `late_aircraft` (flights), `carrier_delay_pct` (percentage points of scheduled flights), `weather_pct` (percentage points of scheduled flights), `nas_pct` (percentage points of scheduled flights), `security_pct` (percentage points of scheduled flights), `late_aircraft_pct` (percentage points of scheduled flights)
- `dotrows`: `unit` (text), `carrier` (text), `month` (text), `scheduled` (flights), `on_time` (flights), `cancelled` (flights), `diverted` (flights), `carrier_delay` (flights), `weather` (flights), `nas` (flights), `security` (flights), `late_aircraft` (flights), `carrier_delay_pct` (percentage points of scheduled flights), `weather_pct` (percentage points of scheduled flights), `nas_pct` (percentage points of scheduled flights), `security_pct` (percentage points of scheduled flights), `late_aircraft_pct` (percentage points of scheduled flights)
- `flight`: `row` (text), `cancelled` (indicator), `diverted` (indicator), `arr_delay` (minutes), `arr_del15` (indicator), `carrierdelay` (minutes), `weatherdelay` (minutes), `nasdelay` (minutes), `securitydelay` (minutes), `lateaircraftdelay` (minutes), `div_airport_landings` (landings), `unattributed_minutes` (minutes), `ambiguous` (indicator)
- `day_counts`: `unit` (text), `rows` (flights), `ambiguous_outcome` (flights), `cancelled` (flights), `diverted` (flights)
- `days_counts`: `unit` (text), `rows` (flights), `ambiguous_outcome` (flights), `cancelled` (flights), `diverted` (flights)
- `cm_counts`: `unit` (text), `rows` (flights), `ambiguous_outcome` (flights), `cancelled` (flights), `diverted` (flights)
- `cms_counts`: `unit` (text), `rows` (flights), `ambiguous_outcome` (flights), `cancelled` (flights), `diverted` (flights)
- `day_late`: `unit` (text), `late_arrivals` (flights), `late_code_9` (flights)
- `day_late_causes`: `unit` (text), `late_missing_any_cause` (flights), `late_cause_conserving` (flights)
- `days_late`: `unit` (text), `late_arrivals` (flights), `late_code_9` (flights)
- `days_late_causes`: `unit` (text), `late_missing_any_cause` (flights), `late_cause_conserving` (flights)
- `cm_late`: `unit` (text), `late_arrivals` (flights), `late_code_9` (flights), `late_missing_any_cause` (flights), `late_cause_conserving` (flights), `wn_window_late` (flights), `other_window_late` (flights), `f9_missing` (flights), `oo_code9` (flights)
- `cms_late`: `unit` (text), `late_arrivals` (flights), `late_code_9` (flights), `late_missing_any_cause` (flights), `late_cause_conserving` (flights), `wn_window_late` (flights), `other_window_late` (flights), `f9_missing` (flights), `oo_code9` (flights)
- `day_zero`: `unit` (text), `late_five_zero` (flights), `late_five_zero_code_9` (flights), `five_zero_arrival_delay_minutes` (minutes)
- `days_zero`: `unit` (text), `late_five_zero` (flights), `late_five_zero_code_9` (flights), `five_zero_arrival_delay_minutes` (minutes)
- `cm_zero`: `unit` (text), `late_five_zero` (flights), `late_five_zero_code_9` (flights), `five_zero_arrival_delay_minutes` (minutes), `wn_window_zero` (flights), `other_window_zero` (flights), `sep_oct_2025_zero` (flights), `wn_zero` (flights), `oo_zero_code9` (flights)
- `cms_zero`: `unit` (text), `late_five_zero` (flights), `late_five_zero_code_9` (flights), `five_zero_arrival_delay_minutes` (minutes), `wn_window_zero` (flights), `other_window_zero` (flights), `sep_oct_2025_zero` (flights), `wn_zero` (flights), `oo_zero_code9` (flights)
- `implied`: `late` (flights), `cause_sum` (flights), `gap` (flights)
- `study_counts`: `rows` (flights), `ambiguous_outcome` (flights)
- `study_late`: `late_arrivals` (flights), `late_code_9` (flights), `late_missing_any_cause` (flights), `late_cause_conserving` (flights)
- `study_zero`: `late_five_zero` (flights), `late_five_zero_code_9` (flights), `five_zero_arrival_delay_minutes` (minutes)
- `dot_total`: `rows` (carrier_months), `scheduled` (flights), `on_time` (flights), `cancelled` (flights), `diverted` (flights), `late` (flights), `cause_sum` (flights), `gap` (flights)
- `period`: `carrier_months` (carrier_months), `rows` (flights), `dot_late` (flights), `late_arrivals` (flights)
- `share`: `excluded_rows` (carrier_months), `excluded_pct` (percentage points)
- `wn_gaps`: `gap_sum` (flights)
- `subsets`: `wn_window_late` (flights), `other_window_late` (flights), `f9_missing` (flights), `oo_code9` (flights), `wn_window_zero` (flights), `other_window_zero` (flights), `sep_oct_2025_zero` (flights), `wn_zero` (flights), `oo_zero_code9` (flights)
- `case`: `late` (flights), `cause_sum` (flights), `gap` (flights), `zeros` (flights), `gap_less_z` (flights), `ambiguous` (flights), `scheduled` (flights), `on_time` (flights), `cancelled` (flights), `diverted` (flights), `bts_rows` (flights), `bts_late` (flights), `rows_diff` (flights), `late_diff` (flights), `late_pct` (percentage points of scheduled flights), `pct_sum` (percentage points of scheduled flights), `pct_upper` (percentage points of scheduled flights), `pct_centre` (flights), `shortfall` (flights), `carrier_delay` (flights), `weather` (flights), `nas` (flights), `security` (flights), `late_aircraft` (flights), `carrier_delay_pct` (percentage points of scheduled flights), `weather_pct` (percentage points of scheduled flights), `nas_pct` (percentage points of scheduled flights), `security_pct` (percentage points of scheduled flights), `late_aircraft_pct` (percentage points of scheduled flights), `range_low` (flights), `range_high` (flights), `substitute` (flights), `new_gap` (flights)
- `study_implied`: `unit` (text), `gap` (flights)

A table has no date field. Units of constants you may need are built as `docs/EXAMPLE.md` says.

## Claims

All are `linear`. Sections 19 and 27 (verdicts, missing, extra and blank rows) apply to all, and sections 1, 2, 8, 9 and 10
to the tables and numbers. Sections 20 and 26 govern the year and study tables.

| claim id | reading ids | tables you may cite | manual section |
|---|---|---|---|
| `counts` | `allocation` | `dot` | 2, 3 |
| `wide` | `allocation` | `dot` | 2, 4 |
| `percentages` | `allocation` | `dot` | 2, 5 |
| `gap-zero` | `as-claimed` | `dot`, `implied` | 16 |
| `gap-1` | `plus`, `minus` | `dot`, `implied` | 16 |
| `gap-2` | `plus`, `minus` | `dot`, `implied` | 16 |
| `gap-10-37` | `as-claimed` | `dot`, `implied` | 16 |
| `day-counts` | `as-claimed` | `day_counts`, `flight` | 11, 12, 13 |
| `cm-counts` | `as-claimed` | `cm_counts`, `days_counts` | 14 |
| `day-late` | `as-claimed` | `day_late`, `flight` | 11, 12, 13 |
| `day-late-causes` | `as-claimed` | `day_late_causes`, `flight` | 11, 12, 13 |
| `cm-late` | `as-claimed` | `cm_late`, `days_late`, `days_late_causes`, `dotrows` | 14 |
| `day-zero` | `as-claimed` | `day_zero`, `flight` | 11, 12, 13 |
| `cm-zero` | `as-claimed` | `cm_zero`, `days_zero`, `dotrows` | 14 |
| `study-counts` | `as-claimed` | `cms_counts`, `study_counts` | 22 |
| `study-late` | `as-claimed` | `cms_late`, `study_late` | 22 |
| `study-zero` | `as-claimed` | `cms_zero`, `study_zero` | 22 |
| `dot-study` | `as-claimed` | `dot_total`, `dotrows` | 22 |
| `period` | `as-claimed` | `cms_counts`, `cms_late`, `dotrows`, `period` | 21 |
| `excluded-share` | `as-claimed` | `dotrows`, `share`, `study_implied` | 23, 26 |
| `southwest-gap-sum` | `as-claimed` | `dotrows`, `wn_gaps` | 23 |
| `subsets` | `as-claimed` | `cms_late`, `cms_zero`, `subsets` | 23 |
| `rows-match` | `as-claimed` | `cm_counts`, `dot` | 15 |
| `cancelled-match` | `as-claimed` | `cm_counts`, `dot` | 15 |
| `diverted-match` | `as-claimed` | `cm_counts`, `dot` | 15 |
| `counts-net-zeros` | `as-claimed` | `cm_zero`, `dot` | 17 |
| `table3` | `as-claimed` | `case`, `cm_zero`, `implied` | 18 |
| `case-yx` | `as-claimed` | `case`, `cm_counts` | 24 |
| `case-jetblue` | `as-claimed` | `case`, `cm_late`, `dot` | 18 |
| `case-delta` | `as-claimed` | `case`, `cm_counts`, `cm_late`, `dot` | 24 |
| `case-southwest` | `as-claimed` | `case`, `dot` | 24 |
| `case-table4` | `as-claimed` | `case`, `dot` | 18 |
| `case-range` | `as-claimed` | `case`, `dot` | 18 |
| `case-substitute` | `as-claimed` | `case`, `dot` | 18 |
| `tolerance-percentage` | `as-claimed` | `dot` | 24 |
| `tolerance-two-flights` | `as-claimed` | `dot` | 18 |
| `boundary-two-flights` | `as-claimed` | `dot` | 18 |
| `dotrows-dot` | `as-claimed` | `dot`, `dotrows` | 25 |
