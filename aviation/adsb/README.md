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

## Exploratory results for March through October 2026

The 165 selected Southwest arrivals accumulated 33,806 minutes of delay.
Each had an arrival delay of at least 15 minutes and explicit zeros in all
five delay-cause fields. The records also indicated a return to the origin.
We checked how often aircraft tracking supported that interpretation.

| Evidence for the first return | June | Other seven months | Total |
| --- | ---: | ---: | ---: |
| Airborne to ground near the origin within the time window | 12 | 100 | 112 |
| Ground sighting only later in the stop | 1 | 4 | 5 |
| First track matched but ground evidence missing | 6 | 35 | 41 |
| No matching first track | 0 | 7 | 7 |
| Total | 19 | 146 | 165 |

The first row requires a change to ground status within 5 km of the origin
and 10 minutes of the reported return. Two of those 112 matches used
unexpected callsigns. Excluding those provisional identities leaves 110.
A gap between observations limits how closely we can place touchdown.
Missing observations leave the return unresolved.

In a separate comparison, 50 flights changed aircraft, 106 used the same
aircraft and 9 lacked enough evidence to decide. The search used the reported
registrations as well as callsigns, so agreement with those registrations
provides only a consistency check.

These selected cases cannot establish an airline-wide error rate. The tracks
support a return to the airport in many cases but cannot explain why the
aircraft returned, why the cause fields were zero or what happened to passengers.

### Evidence and verification

The offline replay matched all 165 flight summaries and 660 event rows from
the saved analysis. The indexed check covered 377 candidate traces across
145 releases, including alternate releases. Five unreadable members were
logged. Rechecking the same archives cannot resolve gaps in receiver coverage.

Sources include [BTS flight records](https://www.transtats.bts.gov/PREZIP/),
[ADSB.lol contributors](https://www.adsb.lol/docs/open-data/historical)
under [ODbL 1.0](https://opendatacommons.org/licenses/odbl/1-0/), and
[OurAirports coordinates](https://davidmegginson.github.io/ourairports-data/airports.csv).
