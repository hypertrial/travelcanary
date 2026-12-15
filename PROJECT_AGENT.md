# TravelCanary project notes

This private application now follows PRODUCT_SPEC.md for local aviation v1. It explicitly supersedes legacy hazard catalog, wire, provider and hosting requirements. The previous release is preserved by legacy-hazards-v1. Do not change the wrapper, publish remotely, schedule background jobs, deploy, push or change visibility. Work on the local aviation branch.

Separate the manual writer from the read-only viewer. Never commit upstream captures, databases, generated publications, private state, credentials or build artifacts. Use bounded official sources and reviewed attribution. Persist only synthetic fixtures in Git. Use scripts/verify-fast for development and scripts/verify for clean-commit acceptance. Require independent review and verification. Keep model assumptions and data provenance visible.
