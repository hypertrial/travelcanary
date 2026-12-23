# Restoring private ADS-B archives

The private storage directory contains the pinned bulk asset catalog, a copy of the exact release metadata, the extracted evidence inventory, and verification logs under `adsb-recovery`. Keep that directory with the extracted traces, original candidate indexes, controls, counterexamples and certificate inputs. Keep its catalog digest separately. A list of remote URLs cannot guarantee future availability. The source is [ADS-B.lol historical data](https://www.adsb.lol/docs/open-data/historical).

## Original inventory

Before any archive retirement, call `scripts.adsb_manifest.catalog(data)` on the complete private data root and serialize the returned rows once. Retain the SHA-256 of those exact catalog bytes. Each row pins a local path, release ID and tag, upstream name, zero-based multipart index, size, URL, SHA-256 and metadata hash. The two unsplit historical releases without published checksums use the retained original extraction receipts. Record an independent local digest for every file. `verify_local(data, rows)` checks the stored hashes against current bytes. Never regenerate the recovery catalog from a partially cleared directory.

Run `python -m scripts.adsb_evidence create --data "$D" --manifest "$R/evidence-full.json"` once with a fresh manifest path. Use `verify` in place of `create` to check the retained inventory. The inventory includes file and link identity, with scope documented in the manifest. Extra files can indicate a new edition. Investigate differences and preserve previous inventories.

## Restore a release on demand

Use absolute paths. D is the private data directory. PIN is the saved catalog digest. The destination can be a new private scratch directory or D itself. Each requested release restores all parts with the original local aliases. The command keeps verified existing files, rejects altered ones, and installs recovered files only after checking byte counts and SHA-256. A failure can leave completed parts, so retry the same command before reopening the day. Do not select a newer release based on size or a similar date.

```sh
set -eu
umask 077
R="$D/adsb-recovery"
P=.venv/bin/python
"$P" -m scripts.adsb_restore "$R/catalog.json" "$PIN" "$R/metadata" "$R/restoration-log" \
  --restore "$D" --release rotation-extra/2026-03-10/0422/release.json
```

The metadata key is the catalog's exact relative `metadata` field. Repeat `--release` for several releases. The source directory may be the original D while it retains the metadata. The CLI never silently downloads data during an analysis. Use a fresh ledger to require a new remote check. Without `--restore`, the command streams each requested file through SHA-256 and saves a receipt. Omitting both options checks the entire catalog, a large transfer. Range probes alone cannot satisfy that check.

## Recovery rehearsal

For a fresh scratch mirror S on separate storage, restore these keys using the command above with `--restore "$S"`. Use the corresponding release.json under each listed directory, except for the three historical JSON files.

- adsb/2026-03-10/{0401,alternate/0401,0421,0423}
- adsb/2026-06-pilot/02 and adsb/2026-06-expanded/03
- adsb/2026-12-21
- rotation-extra/2026-03-10/{0101,0422}
- rotation-history-extra/{2024.03.09,2024.03.10,2025.09.02}-prod.json

Run in a private parent separate from the data tree and scratch mirror. Preserve the resulting reports and logs with the private catalog.

```sh
"$P" -m scripts.adsb_rehearse "$D" "$S" "$OUTPUT/southwest"
"$P" -m scripts.adsb_case_recovery "$D" "$S" "$OUTPUT/cases"
```

The first command rescans selected days, compares the full candidate sets with saved indexes and regenerates the snapshot CSV. The second re-extracts selected traces, replays position evidence and checks the corresponding proof inputs. The rehearsal is representative. Whole-file verification covers other catalog assets without repeating every scientific analysis.

Before removing any bulk file, require all its release parts to match the pinned local and remote digests, independently inspect successful rehearsal results, verify the retained evidence inventory and confirm all archive jobs are idle. Recheck regular-file identities and digests before unlinking. Keep all failed, altered or unverifiable releases. Never delete enclosing directories, metadata, indexes, trace files or certificates. Verify the retained evidence again and record actual space recovered.
