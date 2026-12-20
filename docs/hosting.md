# Local reader and static publication

Run the dashboard on loopback with `bin/travelcanary serve`. The reader uses a local edition. Leave `TRAVELCANARY_BLOB_ORIGIN` unset. The read-only historical adapter exists to inspect old editions. No hosted worker, Vercel project or storage credential is needed for local research. The manual container workflow produces an optional self-hosting image and never deploys the reader.

The independent private `travelcanary-vercel` repository owns the public static website. It records an explicit public research commit in `publication/research-commit.txt` and keeps the reviewed manifest and figure in its own `publication/` directory. There is no Git submodule between the repositories. Its release build checks the commit's public ancestry or release tag, compares the manifest and figure with that commit, and verifies the linked evidence and file digests. Only the generated article, chart, styles, fonts and mark reach visitors.

Publish the reviewed research revision first. In the website repository, run `scripts/promote <40-character-research-commit>`, review the imported publication files, and run `scripts/verify`. The [publication instructions](publication.md) and [release checks](release-gate.md) describe research review. The website repository's deployment guide covers preview, deployment and rollback.

The single Vercel project is `travelcanary-vercel`. Branch pushes create protected previews. A successful deployment from the website repository's `main` branch can update https://travelcanary.org/ automatically, so review the preview and obtain production approval before merging. The site requires no runtime database, Blob store, hosted worker or scheduled scientific processing.

The former hosted reader and worker procedures remain in revision `06e5c4c131b15178cc66753afc9d33afc4761b8a` for historical reference. Preserve verified offline research backups and citations. Never reconnect the hazards service.
