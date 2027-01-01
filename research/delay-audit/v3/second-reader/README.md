# Independent second reader, 36-month delay audit

Specification: `../ROWS.md` (`../documents/manual.md` for meaning). Started from the one-month second reader. Written
without sight of the first reader; no output has been compared with another reader's.

## Run

    python3 second_reader.py <job.json>                        # what Bettong calls
    python3 -B build_job.py runs/2025-11 2025-11               # own job for some months; no month = all 36
    python3 -B second_reader.py runs/2025-11/job.json          # writes runs/2025-11/output.jsonl
    PYTHONDONTWRITEBYTECODE=1 python3 -m unittest

The program re-executes itself with `readers/bts-zip/.venv` and imports `bts.py` and `dot7a.py` unchanged (one extra
column, `DivAirportLandings`, is added to `bts.FIELDS` at run time). `build_job.py` takes table and field names from
`ROWS.md` and cuts `../claimed-values.csv` by the month in `unit_ref` (year and study lines are dropped unless all 36
months run). `full/runs/` was not opened. A cut file has its own SHA-256, which appears in every claimed row, so a
row comparison must give both readers the same claimed file.

## Readings of ambiguous points

1. "Skip every line whose table is empty" is the blank-table rule. Such lines also give no `gap-*` or `table3` unit.
2. A run without a claimed file stops (ROWS.md only says to stop on a second one).
3. A BTS carrier code outside the 15 stops the run (manual section 19).
4. In DOT figures, `*`, thousands commas and `%` are removed. A footnote digit glued to a figure cannot be told from
   the figure; it stops the run only where it breaks comma grouping or the two decimals. A dash stops the run.
   `dot7a.py` itself refuses a percentage printed without a leading digit.
5. "A number" is an optional `-`, digits and an optional decimal point: no spaces, exponent or `nan`.
6. A claimed line naming `unit`, or a field its table lacks, stops the run, only for tables the job lists.
7. `days_*`, `cms_*` and `study_implied` copies come from claimed `day_*`, `cm_*` and `implied` lines, so a job that lists a copy table without
   its source table gets no copies (ROWS.md: skip a line whose table the job lacks).
8. `gap-*` and `table3` units come from the claimed lines even if the job does not list the table.
9. Case files: lines for unlisted tables are skipped; pairs list every unit of the files; mixing with sources stops.
10. A ZIP with no records stops (it has no month). An unknown claim id stops.
11. `job.json` is read as `tables: [{id, fields: [{id}]}]`, `claims: [{id}]`.

## Measured (M4 Air, 2027-01-01)

| month | flight | dot, dotrows, cm_*, implied (each) | case | day_* and days_* (each) | seconds | peak bytes | output bytes |
|---|---|---|---|---|---|---|---|
| 2023-11 | 563,777 | 15 | 0 | 450 | 5.4 | 525,321,416 | 147,977,437 |
| 2025-11 | 570,550 | 14 | 2 | 420 | 5.6 | 510,444,720 | 150,378,289 |
| 2024-07 | 634,613 | 15 | 0 | 465 | 6.3 | 524,502,168 | 168,354,391 |

36-month estimate (not run): about 20.8 million flight rows (scaled by ZIP bytes), 5.1 GiB against the 8 GiB cap,
about 4 minutes and under 1 GB of memory. The claimed rows of all 36 months, run alone, are 22 MB (219 MB peak).

## Not tested on real data

- The full 36-month run; BTS files of the other 33 months (the DOT part of all 36 PDFs was read without error).
- `dotrows` year and study copies, `period` pairs, and the `case-yx`, `case-delta`, `case-southwest` and
  `tolerance-percentage` months end to end (covered by fabricated tests or the claimed-only run).
- Worked-example case files (fabricated tests only).
- The fabricated Table 7A page is a simplified layout.
