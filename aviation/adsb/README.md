# Replay the exploratory ADS-B analysis

Run from the TravelCanary checkout with Python 3.12. Set `TRAVELCANARY_DATA`
to the absolute path of the prepared private study directory on the mounted
external SSD. Check the mount first. The tool rejects paths inside the checkout
but cannot tell whether a disk is external. It makes no network requests.

```sh
.venv/bin/python -B -m aviation.adsb --data-root "${TRAVELCANARY_DATA:?}" --compare
```

This command targets the March through October 2026 edition. It requires the
existing archive indexes and receipts, even with `--full-scan`. Keep the entire
directory tree on the SSD.

- `frozen-20261220/YYYY-MM.zip` contains the eight original BTS monthly archives.
- `adsb/2026-03-10/` holds the non-June inventory, MMDD folders, alternate/MMDD
  folders and the prior summary and comparison tables used by `--compare`.
- `adsb/2026-06-expanded/` holds the airport reference and checksum, June DD
  folders and the 0701 UTC spillover. For June 1 and 2, the release metadata and
  split archives live in `adsb/2026-06-pilot/DD/`.
- Each release needs its release.json and split tar files. The corresponding
  index includes matches.csv, compressed candidate traces, count.txt, digest
  receipts and any unreadable-member log.

The default check verifies BTS hashes against the publication manifest, checks
release metadata and receipts, then reads each indexed byte range from the split
archives and checks the candidate copy, hash, identity and point count. It trusts
the indexes for coverage. Add `--full-scan` to rehash every archive part and
rebuild candidate sets, trace counts and unreadable-member lists for comparison.
This reads hundreds of gigabytes.

The replay selects delayed Southwest records with explicit zeros in all five
cause fields and checks the recorded return to origin. It converts local times
to UTC and looks for aircraft and callsign evidence for each attempt. A ground
transition near the airport, a later ground observation and a gap in coverage
carry different evidence. Missing or ambiguous tracks leave aircraft changes
unknown. Date-specific gate anchors, alternate callsigns and replacement traces
are explicit in the code. Tracking alone cannot establish the cause of a delay.

Each run writes private CSVs under a new `adsb/replay-*` directory for inventory,
candidates, tracks, events, flights, summary and event comparison. Use only
successful runs. With `--compare`, a difference in either saved table fails the
run. Agreement checks reproducibility of the exploratory analysis. It does not
change the frozen study or authorize publication.

Run the synthetic tests without the archive using
`.venv/bin/python -m pytest -q tests_py/test_adsb.py`.
