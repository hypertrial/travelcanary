# Local reader and static publication

Run the dashboard on loopback with `bin/travelcanary serve`. The reader uses a local edition. Leave TRAVELCANARY_BLOB_ORIGIN unset. The read-only historical adapter exists to inspect old editions. No hosted worker, Vercel project or storage credential is needed. The manual container workflow produces an optional self-hosting image and never deploys the reader.

The private travelcanary-vercel project builds static HTML from an exact research gitlink. Only the sanitized article, chart, styles, fonts and mark reach visitors. Read the [publication instructions](publication.md) and [release checks](release-gate.md). The website repository owns routing, preview protection, deployment and rollback.

The former hosted reader and worker procedures remain in revision 06e5c4c131b15178cc66753afc9d33afc4761b8a for recovery. Keep existing storage and citations intact until a verified archive and owner-approved migration exist. Never reconnect the hazards service.
