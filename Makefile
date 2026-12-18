# Hypertrial Make v0.1.0: https://github.com/hypertrial/standards/blob/v0.1.0/standards/make.md
.DEFAULT_GOAL := help
.PHONY: help setup build test e2e lint format format-check typecheck prove baseline check require-clean protocol-check verify audit ci clean

export NEXT_TELEMETRY_DISABLED := 1
NODE := . ./scripts/node-env &&
PY := .venv/bin/python
RUFF := .venv/bin/ruff
PY_SOURCES := aviation tests_py scripts/*.py
REVISION := $(shell git rev-parse HEAD 2>/dev/null)

help:
	@echo 'TravelCanary make commands. Bare make runs help. help changes nothing and needs no setup.'
	@echo 'Prerequisites: Apple Silicon Mac, Git, Xcode command line tools, uv, Poppler pdftotext, zstd. setup installs Node 24.19 and Lean 4.35.0 under .tools.'
	@echo 'Commands:'
	@echo '  setup         bin/travelcanary setup: Node, npm ci, uv sync, Lean toolchain, npm run build, doctor --offline. Network needed the first time.'
	@echo '  demo          Synthetic offline study and loopback viewer in isolated storage.'
	@echo '  build         npm run build. Writes .next.'
	@echo '  test          pytest tests_py and vitest unit tests. Offline; needs setup. Builds the Lean checker first, which the Python tests call.'
	@echo '  e2e           Playwright tests on port 3141. Builds first. Needs browsers once: npx playwright install chromium webkit.'
	@echo '  lint          eslint src tests and ruff check. Writes only ruff cache.'
	@echo '  format        ruff format on aviation, tests_py and scripts. Rewrites Python files. JS/TS has no configured formatter.'
	@echo '  format-check  ruff format --check on the same Python files. Fails on any difference.'
	@echo '  typecheck     npm run typecheck (next typegen, tsc). Python has no type checker configured.'
	@echo '  prove         scripts/lean-toolchain: installs Lean 4.35.0 into .tools if absent (about 570 MB, checksum-pinned), builds proofs/.lake, checks theorem axioms. Offline after install.'
	@echo '  baseline      scripts/baseline.py: reproduces the pinned research extract. Needs the private CSV (hash-pinned); fails without it.'
	@echo '  check         format-check, lint, typecheck, test and prove.'
	@echo '  protocol-check Checks docs/protocol.md (v1) against docs/protocol.sha256 with system python3. Portable on macOS and Linux; needs no setup.'
	@echo '  verify        Checks the protocol hash and the published theorems. Requires a clean committed checkout, as scripts/verify does.'
	@echo '  audit         npm audit at high severity. Needs npm registry access.'
	@echo '  ci            Clean-tree guard, build, check, verify, e2e and audit, each once. Local gate, no deploy or credentials.'
	@echo '  clean         Removes .next, proofs/.lake, .cache/tsc, test output, lint and test caches, next-env.d.ts and __pycache__. Keeps .tools, .venv, node_modules and .travelcanary (private state).'
	@echo 'Not run here: live backfill, refresh, import, doctor probes, replay of an external kit. See README.md.'

.PHONY: demo
demo:
	TRAVELCANARY_DATA="$(CURDIR)/.travelcanary/demo" bin/travelcanary demo
	TRAVELCANARY_DATA="$(CURDIR)/.travelcanary/demo" bin/travelcanary serve

setup:
	bin/travelcanary setup

build:
	$(NODE) npm run build

test: prove
	$(PY) -m pytest -q
	$(NODE) npm test
	$(NODE) node --test scripts/hosted*.test.mjs

e2e: build
	$(NODE) npm run test:e2e

lint:
	$(NODE) npm run lint
	$(RUFF) check $(PY_SOURCES)

format:
	$(RUFF) format $(PY_SOURCES)

format-check:
	$(RUFF) format --check $(PY_SOURCES)

typecheck:
	$(NODE) npm run typecheck

prove:
	scripts/lean-toolchain

baseline:
	$(PY) -m scripts.baseline

check: format-check lint typecheck test prove

require-clean:
	@test -n "$(REVISION)" || { echo 'verify requires a git checkout.' >&2; exit 1; }
	@test -z "$$(git status --porcelain)" || { echo 'Commit all intended changes before verification.' >&2; exit 1; }
	@echo "Verifying $(REVISION)"

protocol-check:
	python3 -c "import hashlib,pathlib,sys; expected=pathlib.Path('docs/protocol.sha256').read_text().split()[0]; actual=hashlib.sha256(pathlib.Path('docs/protocol.md').read_bytes()).hexdigest(); print('protocol v1 sha256 ' + actual); sys.exit(0 if actual == expected else 1)"

verify: require-clean protocol-check prove
	@test "$$(git rev-parse HEAD)" = "$(REVISION)" && test -z "$$(git status --porcelain)" || { echo 'The revision or tree changed during verification.' >&2; exit 1; }
	@echo "Verified $(REVISION)"

audit:
	$(NODE) npm run check:audit

ci: require-clean build check verify e2e audit
	@test -z "$$(git status --porcelain)" || { echo 'ci left changes in the tree.' >&2; exit 1; }

clean:
	rm -rf .next proofs/.lake .cache/tsc test-results playwright-report .eslintcache next-env.d.ts .pytest_cache .ruff_cache
	find aviation tests_py scripts -name __pycache__ -type d -prune -exec rm -rf {} +
