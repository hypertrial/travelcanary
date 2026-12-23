# Registry comparison

`rotation_registry.py` compares all clock-agreeing case pairs whose checked tracking associations contain one original and one suffix registration at distinct addresses. It retains each flight date, observed address, and whether the pair has a separated-position witness. Input hashes must match the tracking evidence manifest. The registry does not establish a flight's identity on the flight date: each FAA download is a snapshot, and absent or incomplete records stay unresolved.

Acquire and preserve official dated FAA registry ZIPs and their source URLs outside Git. The FAA's [database page](https://www.faa.gov/licenses_certificates/aircraft_certification/aircraft_registry/releasable_aircraft_download) describes the daily master and aircraft reference files. Record the actual snapshot date independently; do not infer it from the download date or a certificate issue date. Example, with one or more snapshots:

```sh
python -m scripts.rotation_registry --evidence ../travelcanary-data/rotation-evidence-checked \
  --match ../travelcanary-data/rotation-match-checked --out ../travelcanary-data/rotation-registry \
  --snapshot 2026-04-01 /private/path/faa.zip https://registry.faa.gov/database/ReleasableAircraft.zip
```

Without `--snapshot`, the output lists all affected cases as missing records. The output directory must be new. Each snapshot is hashed; the supplied URL and date are operator assertions, not independently authenticated. Comparisons use manufacturer and serial number together, and independently compare FAA Mode S hex with the observed addresses. A mismatch or equality at a snapshot does not prove the registry status on earlier or later dates. Obtain dated original snapshots or historical aircraft records and review temporal coverage before drawing conclusions. A current FAA inquiry or current database can corroborate only its own retrieval time.

On 2026-12-23 the official ZIP request returned HTTP 403 (and HTTP 503 with a browser user agent). The FAA index found during this check listed annual downloads only through 2021. Search-indexed FAA inquiry extracts for the 22 affected registrations were saved in the private registry output with source URLs and response hashes. Those cached extracts are not dated 2026 flight records and are not inputs to the snapshot importer.
