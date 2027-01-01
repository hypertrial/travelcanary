# Delay audit v3, 36-month retrospective proposal on Bettong 4.2.1

The edition remains v3. Its proposed investigation is `delay-audit-36m-retrospective`, contract version 1.
The question covers the entire November 2023 through October 2026 panel. It asks whether annual and
study totals, the excluded share and the cumulative Southwest gap reconcile across the months.
The day and carrier-month checks support that question. A single November trial cannot establish those totals.

## Prior evidence

The November 2025 pilot reached local trial promotion under `delay-audit` version 3. A later 36-month
attempt reused that identity and stopped after preparation, before registration. Both histories stay
intact. The contract lists their frozen content digests. The proposal preserves all 38 rules and both
examples from the retired attempt. Its ledger would carry only its own evidence.

The published audit and earlier exploratory analyses, including the full panel, were already known.
All 24 pilot claims recur here. The pilot required late flights to equal the cause sum plus the gap.
The proposed gap-zero reading requires late flights to equal the cause sum. Both separately require
a zero gap. The reading bases differ and the earlier proofs cannot be reused. Some historical
exploratory contract references remain unresolved. This proposal makes no claim of unseen results,
a complete history of individual exposure or a correction of the pilot.

## Synthetic preparation only

Use a fresh private export and the locked environment. Keep real inputs unavailable during these checks.
Never start the exploratory runner for this investigation. Only after independent review, approval,
a new example event by the dedicated author and a matching freeze may an operator prepare real inputs
in the authorized record export. Use one ledger and one data root for this investigation across versions.

## Inputs after freeze

None of these are in Git. Set:

- `TRAVELCANARY_DATA`: a data directory whose `private/originals/` holds the 72 source files of the table at the
  end, each saved under its SHA-256 with no extension. Download each URL, then check it with `shasum -a 256`. A
  publisher may have revised a file since; only the listed digest reproduces the study. On the study machine the
  files sit in an `originals/` folder without `private/`, so link that folder as `private/originals`.
- `DELAY_AUDIT_EVIDENCE`: the private first-edition evidence folder `TravelCanary-v1` (`recount.py`, `extractor/`).
- `DELAY_AUDIT_PUBLISHED`: the published rows, `claimed-values.csv` as written by `build.py` of the private study
  workspace from that evidence and the article's figures. SHA-256 `7dc2d1aa3a88907e0eec0c87888a1a56c7a0e729c591939117b60d9b7473e447`.

## Private files

Use a clean private export. From this folder, after `uv sync --locked`, regenerate only synthetic files before freeze. The two real CSVs require the record procedure after freeze.

| File | Regenerate with | SHA-256 |
|---|---|---|
| `independent/generated/example.json` and its synthetic CSVs | `.venv/bin/python -IB check_examples.py --build` | `5c8e05b6b2744728118479238e40fb0de49ecf3f2e815f7ff8a44289e47e1387` |
| `independent/generated/previous.json` | same build | `9e5969f23789ac079c31ffc3ec603f61873f42d230fce7ac6d9b40761692092f` |
| `independent/generated/data-sources.json` | same build | `9dc75792b445db1087f526508af04c034ca8b1f3b98fd2b7adc7f78cb75d6348` |
| `cases/golden.csv` (synthetic; pinned by `contract.json`) | `python3 -I cases/build.py` | `a8e5b75f1b7af60826dbae7c82a7b825baa7341e34c97af415e511ec7e1685e9` |
| `claimed-values.csv` | post-freeze record preparation | `616e86b997a07e8caa760b925fbf330b76785db7ffec9371446623dd0c4dd2d3` |
| `percentages-tolerance.csv` | post-freeze record preparation | `130e60dfc413bcf22cafe3f0987286ba9cdcaa4d76e43cc8a5ad254e10dc5955` |

The contract pins the golden CSV, method document and second reader. The private operator also checks
the claimed-value and tolerance digests. Only the claimed-value file enters the run.

## Synthetic checks

    uv sync --locked --project research/delay-audit/v3
    cd research/delay-audit/v3
    .venv/bin/python -IB cases/build.py
    .venv/bin/python -IB check_examples.py --build

Supply `DELAY_EXAMPLE_AGENT` and `DELAY_EXAMPLE_SESSION` from the independent author’s private
record to the build process. Supply `DELAY_PREVIOUS_AGENT`, `DELAY_PREVIOUS_SESSION` and
`DELAY_SOURCE_REVIEWER` from the retained records. Keep these out of shell history, logs and Git.
The tracked example manifest and source list are templates. The build reproduces both original
digests in a private folder and checks the 939 unchanged CSVs in place. Do not substitute identities.
The prior trial launcher is retained for provenance. It refuses to open this investigation.

## Readers after freeze

`readers/*/sources.csv` give each file's name in `private/originals/` as `path`, so run from that folder, with
`<v3>` the full path of this one: `python <v3>/readers/dot-pdf/dot7a.py <v3>/readers/dot-pdf/sources.csv out.csv`
(likewise `bts-zip/bts.py`). Write `out.csv` outside the data directory and Git.

## Limits

- `second-reader/second_reader.py` is pinned by digest in the contract and unchanged: it imports `bts.py` and
  `dot7a.py` from a fixed workspace folder with its own Python 3.13 environments, so it runs only on the study
  machine. The programs it imports are byte-identical to the copies here, and a run for the record must use these
  bytes (the contract does not pin them, so check the imported files before the run):
  `readers/dot-pdf/dot7a.py` `a7e02e4284da19a190bc83cd9d259f1fff6d0a56f240e5588b2226273cba409f`,
  `readers/bts-zip/bts.py` `efd760a2e2519c1b56b58906caa24383944099c16bdb177955a2cc6c0695e8f0`.
  Its unit test stays private (it holds a real row).
- `contract.json` names the Lean checker by the study machine's path. Verify the executable before use.
- The builder of `contract.json` and its working inputs are not here; the tracked file is the contract.

## Folders

`documents/` method document, `ROWS.md` reader specification, `cases/` synthetic controls, golden and join cases
with their generator (which reads `EXAMPLE_SHEET.md`), `example/` original 939-case regression and
`independent/` new worked-example generator and 46 independently authored controls. The generated examples
contain invented rows. Keep generated files in the private export.

## Before freezing

The operator runs `.venv/bin/python -IB check_examples.py --build` once in a fresh export.
Omit `--build` to recheck the same bytes. The two sets have independent cases and identifiers.
Check both against the same contract. The 939-case regression keeps its original digest
`9e5969f23789ac079c31ffc3ec603f61873f42d230fce7ac6d9b40761692092f`.
The fresh set has 744 cases. Both sets must pass the file, rule, coverage, arithmetic and verdict checks.
The 46 controls are additional to the 1,456 existing controls. They include the three missing-value
boundaries in section 27 and decision i. Reader agreement and record qualification are separate checks.

The contract names `independent/generated/example.json` and its digest. Its author records that file
(`record_example`) from a session
that does nothing else in the investigation; the operator, falsifier and verifier each need a session id of their
own. The file stays `exploratory` until `freeze_contract` seals it.
`policy.publish: true` permits promotion on the study machine only; delivery off it needs the owner's separate approval.

## Source files

URLs and digests as recorded by the first edition.

| Month | BTS on-time ZIP | SHA-256 | DOT Air Travel Consumer Report (Table 7A) | SHA-256 |
|---|---|---|---|---|
| 2023-11 | https://www.transtats.bts.gov/PREZIP/On_Time_Reporting_Carrier_On_Time_Performance_1987_present_2023_11.zip | `9ad54595568704a1cb7d821908611c220cf36da4d9a5ccea03b4deb9053b5025` | https://www.transportation.gov/sites/dot.gov/files/2024-02/January%202024%20ATCR.pdf | `f14d9260fade6cfab33471b25223fba7796e17e0e757a4ce9ae2a640fa01ad6a` |
| 2023-12 | https://www.transtats.bts.gov/PREZIP/On_Time_Reporting_Carrier_On_Time_Performance_1987_present_2023_12.zip | `c8391a3f06749b6ee4dec493fb7974f398b9d066a4e731c4cbb8932eddb774ce` | https://www.transportation.gov/sites/dot.gov/files/2025-03/February%202024%20ATCR%20revised%203-06-2025.pdf | `725924a494fc47491651b7625c32ec5e20b26a7ff96455a65b81954ad60b5043` |
| 2024-01 | https://www.transtats.bts.gov/PREZIP/On_Time_Reporting_Carrier_On_Time_Performance_1987_present_2024_1.zip | `fe089b45523f9d4ac0ccd0e176a543d274e914ee5ae5bd384dbaafc7dc06ebfd` | https://www.transportation.gov/sites/dot.gov/files/2024-04/March%202024%20ATCR_1.pdf | `12a8a93e6770212145195b577df5afb03e0c2070bcaf26d2922403ee78cac1a5` |
| 2024-02 | https://www.transtats.bts.gov/PREZIP/On_Time_Reporting_Carrier_On_Time_Performance_1987_present_2024_2.zip | `8463683d100504a97847497d2f2281008fd9add9639bf7436a9747032df15f9a` | https://www.transportation.gov/sites/dot.gov/files/2024-05/April%202024%20ATCR.pdf | `484fa461d16479eeabb26ed1af6a9b6383e2610476c0aa50306142fab24d7b3c` |
| 2024-03 | https://www.transtats.bts.gov/PREZIP/On_Time_Reporting_Carrier_On_Time_Performance_1987_present_2024_3.zip | `e2c5021406f480e813a52a2ed795c251eb1169613da6a416daf88236db8c9013` | https://www.transportation.gov/sites/dot.gov/files/2024-05/May%202024%20ATCR.pdf | `f62a5011978fa7dcb502c0c658e6b4aee85de2152e47455e4afc0154f93b4c35` |
| 2024-04 | https://www.transtats.bts.gov/PREZIP/On_Time_Reporting_Carrier_On_Time_Performance_1987_present_2024_4.zip | `d8b1e88626a7375d351962917fe5ec132660c1636dc8b91f778627c769e0e15a` | https://www.transportation.gov/sites/dot.gov/files/2024-07/June%202024%20ATCR%20Rev.pdf | `3c53c86b774b8fa76b7fbb72494ed25e6796526a1c508ff6d2390311022dd1a8` |
| 2024-05 | https://www.transtats.bts.gov/PREZIP/On_Time_Reporting_Carrier_On_Time_Performance_1987_present_2024_5.zip | `03e4ae26c2d1247de02d0b9a4d87160f8021718abf475a1421de9c45b7d68b04` | https://www.transportation.gov/sites/dot.gov/files/2024-08/July%202024%20ATCR.pdf | `d67e118846c7c9a8b4ed86f7680f8cb09f494abc857a55c33c33ffe59c769d41` |
| 2024-06 | https://www.transtats.bts.gov/PREZIP/On_Time_Reporting_Carrier_On_Time_Performance_1987_present_2024_6.zip | `4f329439fd6892aaf89b32908191b2a007e70f775e2551181a22e704ef28a0ab` | https://www.transportation.gov/sites/dot.gov/files/2025-02/August%202024%20ATCR%20revised%202-4-2025.pdf | `0bd8d35d7bbb2635d5eb250ce8147b70a4e447a7d8f8b21081740f1d4a72c737` |
| 2024-07 | https://www.transtats.bts.gov/PREZIP/On_Time_Reporting_Carrier_On_Time_Performance_1987_present_2024_7.zip | `4d992fee134137b3fa43094d7e8cf4a8e6feaa6a422cffb4063f1ed6c7f3f731` | https://www.transportation.gov/sites/dot.gov/files/2025-02/September%202024%20ATCR%20revised%202-4-2025.pdf | `17d5b3dd7b5e1e58f37415991c294a5fd18783d25d659cb66c030c42f20cb591` |
| 2024-08 | https://www.transtats.bts.gov/PREZIP/On_Time_Reporting_Carrier_On_Time_Performance_1987_present_2024_8.zip | `58d651379af90cc44635657e95fe098567ff954046aec21d6d2cd18424a317f9` | https://www.transportation.gov/sites/dot.gov/files/2024-10/October%202024%20ATCR.pdf | `8515fc4d919fe71c379f473a8be6b76e67586698b14107f02458b3390ee7ee7c` |
| 2024-09 | https://www.transtats.bts.gov/PREZIP/On_Time_Reporting_Carrier_On_Time_Performance_1987_present_2024_9.zip | `c0df7503b0050ca46099dab1edfffa33464a0a1031ad712c542af6a4ecece24c` | https://www.transportation.gov/sites/dot.gov/files/2024-12/November%202024%20ATCR.pdf | `b2859f8820b39bfb6cee70354ec457533c1cc2be79e76924772b36a36ec032dc` |
| 2024-10 | https://www.transtats.bts.gov/PREZIP/On_Time_Reporting_Carrier_On_Time_Performance_1987_present_2024_10.zip | `a417136d6c1663736437dfeeacefa5b93b82e9db322c863c2f57b19bdd3f04fb` | https://www.transportation.gov/sites/dot.gov/files/2025-01/December%202024%20ATCR.pdf | `ba39df842494fc4508b8ed36bf34e9ef3187b9c939c00e08b4bc1d6b759c2adf` |
| 2024-11 | https://www.transtats.bts.gov/PREZIP/On_Time_Reporting_Carrier_On_Time_Performance_1987_present_2024_11.zip | `26b6e89e7c1f66163a412380c743c648eb470a9017074de4efbd209f1e09860a` | https://www.transportation.gov/sites/dot.gov/files/2025-02/January%202025%20ATCR.pdf | `bf331613caa6582f3dae8729d9d6b91795052b3a79a92c39a4e1c1a1c0409f1d` |
| 2024-12 | https://www.transtats.bts.gov/PREZIP/On_Time_Reporting_Carrier_On_Time_Performance_1987_present_2024_12.zip | `a324577aa76d1f0aa36239f8010b6b5270fea0ff5ac846177753b76a42c5d01c` | https://www.transportation.gov/sites/dot.gov/files/2025-03/February%202025%20ATCR.pdf | `a735c8e2151dd7c49716d40d86510a53570fd76d88cc4c21a8640b2e6540a83b` |
| 2025-01 | https://www.transtats.bts.gov/PREZIP/On_Time_Reporting_Carrier_On_Time_Performance_1987_present_2025_1.zip | `868387dcedaef1b8d8392e608e642219fde50d594c3cf2094aec858167629ccf` | https://www.transportation.gov/sites/dot.gov/files/2025-05/March%202025%20ATCR%20January%20Data%20revised%205-9-2025.pdf | `0793171b0faf18b12ce44df56ca8efe9d7f4eb0d9b7f140edc1a8a3cc6679cc9` |
| 2025-02 | https://www.transtats.bts.gov/PREZIP/On_Time_Reporting_Carrier_On_Time_Performance_1987_present_2025_2.zip | `12dc8dbdb3c8b3c20d4c00a8b188196ae202f781a8760871ae502a9c733d0ecd` | https://www.transportation.gov/sites/dot.gov/files/2025-05/April%202025%20ATCR%20February%20data.pdf | `a10f7b8c6af77ed59bf76278ea3078f83b3b440a3fda16e5eb93d8a37c00e6a1` |
| 2025-03 | https://www.transtats.bts.gov/PREZIP/On_Time_Reporting_Carrier_On_Time_Performance_1987_present_2025_3.zip | `9c80fbc2112cdbf3f0613ec2001ba019b3ad75511cd69657080736e7eda9cef4` | https://www.transportation.gov/sites/dot.gov/files/2025-06/May%202025%20ATCR%20March%20Data_0.pdf | `57b4df99ee0c2604fea7a6928347ab0d4f52d030bc20645a15dcf5ca0368ea8d` |
| 2025-04 | https://www.transtats.bts.gov/PREZIP/On_Time_Reporting_Carrier_On_Time_Performance_1987_present_2025_4.zip | `f3718431e988e2afd53a1714dfca37f67355b6fc06b02eb506bffa39300d608c` | https://www.transportation.gov/sites/dot.gov/files/2025-07/June%202025%20ATCR%20-%20April%20Data.pdf | `00cda0717b6f728966dcdfd8609b3aa23ec18cad87d73d546821ce08f6f617ac` |
| 2025-05 | https://www.transtats.bts.gov/PREZIP/On_Time_Reporting_Carrier_On_Time_Performance_1987_present_2025_5.zip | `17c3419d7169b313b2bc8ddd3fd57e1e2d4d959c35f2da17f6a5610d4bac7d63` | https://www.transportation.gov/sites/dot.gov/files/2025-08/July%202025%20ATCR.pdf | `d2c7843959309013fe4ea4847e441d0cfab1765e4e0be10e770f4541ecd607b9` |
| 2025-06 | https://www.transtats.bts.gov/PREZIP/On_Time_Reporting_Carrier_On_Time_Performance_1987_present_2025_6.zip | `087b75e4e059516ca1181e58955d062f341933adb2706e5b2404ed10c9ecbdc6` | https://www.transportation.gov/sites/dot.gov/files/2025-09/August%202025%20ATCR%20-%20June%202025%20and%20Jan-Jun%20Data.pdf | `135c34af19db49123df5b4ae8a1b8376829eeae5447ad7506d180a65ec7a05bb` |
| 2025-07 | https://www.transtats.bts.gov/PREZIP/On_Time_Reporting_Carrier_On_Time_Performance_1987_present_2025_7.zip | `74309a3a734d5104b4c212390c06eb3acacff15124b9cea49ba7d69a609a0d19` | https://www.transportation.gov/sites/dot.gov/files/2025-10/September%202025%20ATCR.pdf | `01c5b0f15d83d9ec4580ec587b1c13dad3a62dc6521ac154c6de2cff091604ae` |
| 2025-08 | https://www.transtats.bts.gov/PREZIP/On_Time_Reporting_Carrier_On_Time_Performance_1987_present_2025_8.zip | `405668b8a807266236a635efbc1e9364abfb756db1a5c895e45abc9c7b7684f1` | https://www.transportation.gov/sites/dot.gov/files/2025-12/October%202025%20ATCR%20Revised%2012152025.pdf | `ca3be37cf762c4ffe26de905b3c4342959a4d969687cf857b872c6fbab0b70d7` |
| 2025-09 | https://www.transtats.bts.gov/PREZIP/On_Time_Reporting_Carrier_On_Time_Performance_1987_present_2025_9.zip | `adc722b1c14944451b20ddcdbeec69bbc092310ab8044f758b8f4b82fde8d017` | https://www.transportation.gov/sites/dot.gov/files/2025-12/November%202025%20ATCR.pdf | `b93e07ec22402d0127eaa0a928cc27d6a760f871c6b2cfe0d349cbbf50dcd8e8` |
| 2025-10 | https://www.transtats.bts.gov/PREZIP/On_Time_Reporting_Carrier_On_Time_Performance_1987_present_2025_10.zip | `05d14d3fd67fa3e04b97c4d6bc7386f4a6c1cda13d2506cf0e9f0a6c620ed111` | https://www.transportation.gov/sites/dot.gov/files/2026-01/December%202025%20ATCR.pdf | `47e984db8d474d58c723fe0583cc01bcd3fcc0be7c5d9305ec04cbe3195b954a` |
| 2025-11 | https://www.transtats.bts.gov/PREZIP/On_Time_Reporting_Carrier_On_Time_Performance_1987_present_2025_11.zip | `6d5b68eea3ebb25f3cb2843e701a6c809b5455301b3bbd7802a20d522ed770c8` | https://www.transportation.gov/sites/dot.gov/files/2026-02/January%202026%20ATCR%20revised.pdf | `2c8f54a739807456812ba924f82d8831764927372571e6fe0ae2c7cef23512f4` |
| 2025-12 | https://www.transtats.bts.gov/PREZIP/On_Time_Reporting_Carrier_On_Time_Performance_1987_present_2025_12.zip | `a2af96d186bc9997fef47382b8589198281c9a722286d88f30032af8ee7dcd0f` | https://www.transportation.gov/sites/dot.gov/files/2026-03/February%20%202026%20ATCR.pdf | `1c06fd71d49e8e4b7b879721f83b8795dff3eb23d327bb080553337d90a83d53` |
| 2026-01 | https://www.transtats.bts.gov/PREZIP/On_Time_Reporting_Carrier_On_Time_Performance_1987_present_2026_1.zip | `9ff58f560519dbc8fbd1b8b9fd2a172ca46d0a9e80f1df4fd48891efca41e89c` | https://www.transportation.gov/sites/dot.gov/files/2026-10/March%202026%20ATCR%20revised%2010-16-2026.pdf | `8dbcd64ce4cbbe60a5b598861342881a3d63d6a66b006780f2564ad22d6d696d` |
| 2026-02 | https://www.transtats.bts.gov/PREZIP/On_Time_Reporting_Carrier_On_Time_Performance_1987_present_2026_2.zip | `a18b6de822a63bb881b55983ef039bf02a7cac046e9624e5c1b19b470a5e05cb` | https://www.transportation.gov/sites/dot.gov/files/2026-06/April%202026%20ATCR%20revised%205-28-2026.pdf | `057970e42d9305cdcc24eaef91a44b58af6edc61f963a88d8b8ae527f3af88a1` |
| 2026-03 | https://www.transtats.bts.gov/PREZIP/On_Time_Reporting_Carrier_On_Time_Performance_1987_present_2026_3.zip | `c0864d5dabd522517976e29bb81f0c094d114e3e0e40cd51bc5a238ae4292b9d` | https://www.transportation.gov/sites/dot.gov/files/2026-05/May%202026%20ATCR.pdf | `ddce39d347173335e31657020b1f679cbcfa23944ac34b141f91f4a6987c2578` |
| 2026-04 | https://www.transtats.bts.gov/PREZIP/On_Time_Reporting_Carrier_On_Time_Performance_1987_present_2026_4.zip | `70e685ffa6042e6c851c4f1e821d774dfe7318d3eb212ac5bfc6a53ea23f3cfb` | https://www.transportation.gov/sites/dot.gov/files/2026-11/June%202026%20ATCR%20revised%2010-20-2026.pdf | `e0d4f898d08dfb0268d3117c8c2480efa9c8530c79c739a31d8e29ab05e432b7` |
| 2026-05 | https://www.transtats.bts.gov/PREZIP/On_Time_Reporting_Carrier_On_Time_Performance_1987_present_2026_5.zip | `4e7b96999440afec8c92dd23bfbc68a5852e14d9a56c3d0d366f884542ea80b3` | https://www.transportation.gov/sites/dot.gov/files/2026-07/July%202026%20ATCR%207-13-2026.pdf | `c75d9b3ae02f1ae175bd9293ec8264d20c9a6480ee0e91680c7c850f85873597` |
| 2026-06 | https://www.transtats.bts.gov/PREZIP/On_Time_Reporting_Carrier_On_Time_Performance_1987_present_2026_6.zip | `acd9d03e223e079e54b77065015f0ce9b6de92f1f46148048600cc9813a47a6e` | https://www.transportation.gov/sites/dot.gov/files/2026-10/August%202026%20ATCR.pdf | `e37e6db286a53158a0d2e69ef3c529f26110acb2907b76766c04c4cae9001b0f` |
| 2026-07 | https://www.transtats.bts.gov/PREZIP/On_Time_Reporting_Carrier_On_Time_Performance_1987_present_2026_7.zip | `61d657eb17f5b6f800ed2f05262a2223c5edf66fe7d9cfb3598c6664a34ed0b6` | https://www.transportation.gov/sites/dot.gov/files/2026-10/September%202026%20ATCR%20revised%2010-15-2026.pdf | `9852c9214fc2c77a7e48bc8f2a2190f8f8ef8559c7f26c9e242b2e6c2be370ce` |
| 2026-08 | https://www.transtats.bts.gov/PREZIP/On_Time_Reporting_Carrier_On_Time_Performance_1987_present_2026_8.zip | `203509350f574f81728ca51175a17360d0413aa990512f8e0c8f1342f5baf23a` | https://www.transportation.gov/sites/dot.gov/files/2026-10/October%202026%20ATCR%20revised%2010-22-2026.pdf | `6a1d1146ac543740d32e6bb82ce1441e863969e4a01102e9ef17d80d62d25583` |
| 2026-09 | https://www.transtats.bts.gov/PREZIP/On_Time_Reporting_Carrier_On_Time_Performance_1987_present_2026_9.zip | `df860a15cf6fa004db86f9449bd17650492b10f0e3854a55acfcb517186f87b0` | https://www.transportation.gov/sites/dot.gov/files/2026-11/November%202026%20ATCR%2011-19-2026.pdf | `7b76aee6b82eb507c0afb08dd00acc147de8b94188c9564d92c7d54ba729daab` |
| 2026-10 | https://www.transtats.bts.gov/PREZIP/On_Time_Reporting_Carrier_On_Time_Performance_1987_present_2026_10.zip | `7f876bd9087b402e9cb16cc9d91cca9a87f5b9f521ca60631512342e043b8b7a` | https://www.transportation.gov/sites/dot.gov/files/2026-12/December%202026%20ATCR%2012-8-2026.pdf | `84e49a98c33e7d993457321fd4af2c81c77316c505081d2c38ff71de30072c62` |
