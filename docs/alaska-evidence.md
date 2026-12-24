# Alaska follow-up evidence and replay

This private retrospective extension of the [April study](alaska-followup.md) preserves the 30 UTC days and their original denominators. A separate May 1 edition can supply the last UTC window needed by April service dates. Do not mix in May service dates. Preserve prior reports and use new output directories after a failure.

## Run the branches

Use an absolute private data directory outside Git with the original pinned studies, the plan lock, the earlier identity packet and the Alaska v4 evidence bundle. The integrated report is specific to the retained edition. It checks the fixed input manifest and study lock before accepting the three branches. Use fresh destinations for comparisons. Never replace frozen evidence to make a checksum pass.

```sh
umask 077
P=.venv/bin/python
V="$D/alaska-v4"
"$P" -m scripts.alaska4_boundary "$D" "$V/may-replay" --fetch
"$P" -m scripts.alaska4_identity "$D" "$V/identity-replay" --boundary "$V/may-replay/screened.csv"
"$P" -m scripts.alaska4_mechanism "$D" "$V/mechanism-replay"
"$P" -m scripts.alaska4_future "$V/future-replay"
"$P" -m scripts.alaska4_report "$D" "$V/report-replay"
```

The mechanism, prospective rehearsal and May acquisition can run concurrently. Omit --fetch for offline replay with both original parts. The collector resumes partial transfers and checks the edition and digests. The replay scans gzip members, compares the full ASA rescan with the receipt, then rebuilds route associations with a second implementation. This checks retained broadcast coverage under the parser rules. It cannot establish receiver coverage. Compare screened.csv, boundary.csv and the generated proof inputs with the original supplementary edition.

The identity branch checks the original keys, then adds the boundary observations, prior cases and a deterministic sample of records outside the screen. Match each tracked HA case to the nearest service date on the same directed route and side of April 22 among other agreeing registrations. Break ties by flight key. Reuse is possible. Count unmatched cases separately. Keep the mapping and priority information away from reviewers. The original census proof applies before boundary additions and sampling.

The mechanism branch records many-to-many links on the same directed route and service date. Use distinct legs for denominators. The second CSV pass checks source fields using positional reads. It shares the public source and CSV library. A filing and a later export are needed to bound the processing stage. The October schedule comparison is retrospective and restricted to eligible interisland AS suffixes. The [carrier announcement](https://news.alaskaair.com/company/alaska-airlines-inc-selects-737-800s-to-strengthen-hawaiian-airlines-neighbor-island-service/) describes intended service. The October 3 and 4 registry snapshots provide model information only. Replay checks both original SHA-256 digests and stops if the daily schedule or model counts no longer support the report. FAA search extracts are cached and video descriptions may derive from shared tracking.

## Integrated edition

The report reads the pinned boundary, identity-02, mech4-edition-02, future-03, context and faa directories. It does not substitute freshly generated comparisons for the preserved inputs. Check inputs-03.json, the report manifest, the solver results, the Lean logs and the full comparison ledgers before review. Source authentication, independence and absence of prior exposure require human review. Keep all claims withheld.

For new blinded reviews of screened April legs, use the private mapping to assign leg_id after review. Stage the two original source files under incoming using their lowercase SHA-256 values as filenames. Use the registry and operation structure documented in scripts/alaska_identity.py. Supply the digest as both path and sha256. Each reviewer supplies one JSON packet per leg with a distinct reviewer identifier, blinded and lineage_reviewed set to true and the two source objects. Include operating_carrier AS, unique_movement true and actual takeoff_utc and landing_utc as integer epoch seconds in the operation. Require each time within 180 seconds of the retained event and identical transcriptions across reviewers. Deposit complete packets atomically. Conflicts require adjudication. Never treat typed attestations as authenticated records.

Run the integrated command with --watch instead of the output directory to write a new private report on startup and on new evidence while the process runs. It checks every two minutes. Keep the inbox flat and append-only. Use lowercase .json for packets and the exact SHA-256 filename for each source. Stage files outside the inbox before moving them into place. Both manual runs and watcher restarts check earlier completed manifests for the same edition. Retain those manifests and all referenced files. A changed input or malformed packet stops the run. Inspect the error and preserve the failed edition. The runner renames manifest.json.tmp to manifest.json only after the write completes. An interrupted temporary manifest does not qualify for comparison or block a new run. No hosted service or scheduled task is installed.

## Prospective safeguards

The future command accepts no real outcomes. It exercises eligibility, exclusions, missing groups, contradiction handling, exposure separation and incremental replay with synthetic inputs. December 1–23 remains sealed pending the original rotation evaluation and both protocols’ clearance. Require complete UTC windows including the five-minute margins. Preserve the January–March 2027 calendar order and record missing months. Require reviewed schemas, independently documented exposure history, original BTS sources and independent assignments before a real evaluation. Neither synthetic results nor unreviewed labels can support a reliability claim. Keep external requests unsent until authorized.
