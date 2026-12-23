# Airport definitions and operating carrier totals

After the [36-month audit](audit36.md), use a fresh private output path outside the repository and the sealed edition. Run from the repository root.

```sh
umask 077
.venv/bin/python -m scripts.audit_sensitivity /absolute/recovery /absolute/work/EDITION_DIGEST > /absolute/work/comparison-new.json
```

Check the exit status before using the output. The script replays the edition, checks the source inventory and compares carrier and overall flight populations. The JSON records the edition and script digests. It compares distinct origins and destinations with published airport counts. Agreement alone cannot establish the agency's method.

Table 6A scheduled counts have exact bounds. Cancellation counts range from known cancellations through known cancellations plus unclassified records. A non-singleton interval leaves computed null. A published count outside the interval is UNSAT, one inside is UNKNOWN unless the interval is exact, in which case it is SAT. Tables 1A and 6A percentage comparisons allow both rounding endpoints. Missing or ambiguous totals stay unavailable. These supplementary checks are empirical and private.
