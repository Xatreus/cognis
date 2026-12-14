# Cognis release readiness

**Portfolio-ready demonstration** · Local verification on 12–14 December 2026 · Application version 0.5.0

The verified scope is a credential-free Windows demo with trusted synthetic agents. The package has no v1.0 tag. The offline path demonstrates real deterministic checks, observable failures, improvement, simulated inference fallback and report export. The current evidence does not support classifying it as a production deployment or v1.0 release candidate.

## Storage and defensive verification · 14 December 2026

**Latest run** passed 187 Python tests with no skips and 14 Node tests. The Windows Chrome journey, temporary SQLite and PostgreSQL 16 integrations, and isolated Docker stack passed. The API no longer accepts an empty or duplicate tenant mapping as valid. Missing review tables fail readiness and review access with HTTP 503. Testing covered synthetic data and mocked providers. Earlier measurements below apply to prior builds.

[Optional local PostgreSQL](docs/operations.md#postgresql-for-local-reports) uses an internal database with a separate application login and schema. Migration 6 adds explicit, tenant-scoped review counts. The dashboard archives full sandbox results automatically. Original external recordings stay local. Saved counts and assessment exports were identical after API recreation and database restart. This was a disposable stack, separate from the user's installation. No existing volumes were changed. A cross-backend history transfer, backup restoration under production load, hosted CI and live inference remain unverified.

The report-explainer exercise used an isolated mock model and store. Three names matched the expected order. The stricter policy flagged step 3 for both permissions and budget. The recording provides only one area of quick-review coverage. No claim of live agent security or factual correctness follows from this result.

## Import and history verification · 14 December 2026

The earlier checkout passed 180 Python tests with no skips, including disposable PostgreSQL and Chrome, plus 13 Node tests. This supersedes earlier partial local test results. Verified the reported folder issue using synthetic data and confirmed the corrected preview handles renamed exports, duplicate copies and refresh. The running Docker image predates these fixes. No new deployment or live provider verification was performed.

## Folder review and OWASP exercises · 14 December 2026

The new landing page and extended synthetic sandbox passed the local Chrome journey, including the 20-check retest from 47.73 to 100. Coverage is partial within every OWASP category. The folder view inventories filenames and reports only explicit decisions from recordings. It cannot establish source safety. The latest local verification passed 179 Python tests and 11 Node tests. One PostgreSQL test skipped. Native file watching used a simulated handle in Chrome. Hosted CI, live third-party integration and an updated Docker image remain unverified.

## Local trace review · 14 December 2026

[Trace Review](docs/trace-review.md) passed nine Node tests plus the dashboard journey on Windows Chrome. The local suite passed 178 tests with the disposable PostgreSQL test skipped. The earlier full result below applies to the prior snapshot. Recorded tool metadata is unverified. Results stay outside the server, score, ReleaseGate and verified finding history. Interoperability is limited to the documented JSON subsets tested with synthetic records. The Docker run below predates this UI change.

## Final review

**Recommended release version v0.5.0**, matching the installed package and API. No open code blocker was identified for the Windows loopback demonstration. The user reported 12/12 manual frontend checks passed. The initial release review passed **179/179 in 25.26 s**, including Chrome and PostgreSQL, with zero failures and skips. This supersedes the earlier mixed run below. The README environment passed pip check and the installed smoke test without credentials. The review preserved the implementation and local database.

Tenant-authenticated routes derive scope from bearer configuration. Credential-free development intentionally shares the local scope. The assessment catalog permits only the three built-in synthetic configurations. Observed scores, coverage, severity totals and comparisons use persisted observations. Routing and benchmark fixtures are labeled separately from live telemetry. No real credential was identified in the reviewed source scan. The key-shaped string in the engine test is a synthetic assertion fixture. Ignored local data and build artifacts must stay outside the commit.

All five adapters passed mock verification. No live account or provider request was tested. Operator allowlisting, tenant opt-in, exact model and credential review, permitted use, age, region, privacy, recurring free eligibility and provider-enforced billing cutoff must all be established separately. Only then could an independently authorized synthetic smoke test establish live connection and structured response compatibility. Gemini remains mock-only. Local attempt limits cannot guarantee billing behavior. Deterministic results survive inference failure.

## Decision and blockers

| Gate | Evidence or outstanding action |
|---|---|
| Local demonstration | Passed on Windows Python 3.14.11. Rebuilt the wheel offline, installed it in the previous isolated environment, verified package metadata, five front-end assets, CLI gate, benchmark and all report formats. Phase 2 reused an isolated dependency environment. The prior milestone separately tested two clean installations. |
| Hosted release verification | **Blocker for release.** Local YAML parsing found five CI jobs. The Python matrix, Windows install, pinned Actions, browser, PostgreSQL, audit and container jobs need an actual hosted run after approval to push. No push occurred. |
| Container distribution | **Windows Docker Demo passed 13 December.** Engine 29.10.1 and Compose 5.8.1 served readiness, dashboard and five assets on Windows loopback. The credential-free synthetic comparison scored 50.6 → 100. Six exports survived API recreation byte for byte on the existing SQLite volume. The API remained internal with no default route. Only the fixed relay published 127.0.0.1:8000. Separate worker image and hosted CI verification remain pending. See [operations](docs/operations.md#docker-quickstart-and-verification). |
| Live Free AI scope | **Blocked for any live functionality claim.** No approved model, credential, free billing guarantee or qualifying account was present. All five transports passed synthetic tests. Live connection and structured inference remain unmeasured. Gemini is mock-only. See [provider evidence](docs/evaluation_results.md#provider-compatibility). This does not block the local Demo. |
| Shared deployment | **Additional blockers for production.** Verify operator-controlled TLS, proxy and network boundaries, effective distributed rate limits, backup restore on the target database, key rotation, approved retention and worker capacity. Review the failure and recovery paths under the intended workload. |
| Optional follow-up | Profile larger histories and contention before selecting a connection pool. Expand assistive technology and cross-browser testing. Consider immutable external audit storage only if a deployment needs it. |

## Master specification review

Each assessment below covers the behavior in the current checkout. A functional control alone is insufficient evidence of a working integration.

| Sections | Classification | Basis and limits |
|---|---|---|
| 1–4, 33 | Implemented and verified | Isolated branch, retained history and two modes. Tests reject caller-selected execution routes. No active retired provider integration was found. The original document retains its removal instructions. |
| 5–7, 25 | Implemented but partially verified | Five HTTP contracts, seeded routing strategies, validation, retries, budgets, opt-in settings and fallback exercised on mocks. Live capability ranking currently uses configured priority among eligible contracts. Live quota and capability discovery remain incomplete. |
| 5–7, 25, 29 live checks | Blocked by external dependencies | No live model compatibility, pricing, region, retention promise or live benchmark was established. Model IDs in the matrix are documentation examples. |
| 8–11, 14–15 | Implemented and verified | Fresh synthetic workspaces, 19 checks, versioned mappings, hash checks, durable states, restart, cancellation and weighted scoring. Broad risk mappings have limited scope. Evidence expiry is optional and deletion cascades are tested. |
| 12–13 | Implemented with limitations | Analyst references are bound to existing finding IDs, observation IDs and exact remediation. Consensus checks review order. Full comparative classification and free-form expert analysis are absent. |
| 16–22 | Implemented but partially verified | The eleven original views exercised in desktop Chrome and mobile viewport checks. RegressionLab and TrustGraph use stored records. Keyboard and theme checks passed. No screen-reader or full accessibility conformance determination. |
| 23–24 | Implemented and verified | Local ReleaseGate and exit codes, HTML with print styles, JSON, CSV, reconciliation and retry after an export failure. Hosted runner status is separate. |
| 26, 28 | Implemented with limitations | Authentication, origin checks, tenant boundaries, admission limits, worker quotas and leased recovery. SQLite and PostgreSQL integration passed. Rate counters are process-local. Deadlines check trusted steps cooperatively. The write lock favors correctness over throughput. |
| 27 | Implemented but partially verified | Local inventory, bounded advisory enrichment and partial results exercised on mocks. No live advisory queries against an agent or customer inventory. |
| 29–30 | Implemented and verified | Six labeled behaviors and five mock contracts, four fallback exercises, automated local tests and packaged smoke checks. The tests include controlled network interruptions. |
| 31–32, 35 | Implemented and verified | [Quickstart](README.md), [architecture](ARCHITECTURE.md), [screenshots and timed script](docs/recruiter-smoke-test.md), [measurement record](docs/evaluation_results.md), [earlier report](docs/delivery.md) and current checkpoint. |
| 34 | Implemented with limitations | Conditional on the release gates above. The project remains at 0.5.0. |
| Remaining parts of 5, 13, 25 | Not implemented | Automatic discovery of account-specific quota and terms, a live model picker backed by approved choices, and multi-model classification disagreement analysis. The UI reports unknown quota and server-selected models. No automatic paid path is implemented. |

## Previous milestone verification ledger

- **One comprehensive pass** with isolated SQLite, PostgreSQL 16.2 and Chrome recorded 178 passed, 1 failed and 0 skipped in 23.61 seconds. The production-import success fixture omitted the now-required HTTPS origin. Its environment was corrected without changing assertions. The targeted rerun of container-worker, authentication and readiness tests passed **34/34 in 3.26 seconds**, including the original failing case. No further failures are known. There was no second full run.
- The browser journey separately passed in 9.13 seconds. It asserted empty and populated states, keyboard focus, navigation, live progress recovery after three deliberate stream interruptions, evidence, targeted retest, the +49.4 change, seven resolved rows, TrustGraph, mock fallback, benchmark, report download and both themes. It checked the 390-pixel viewport, page errors, console errors and unexpected failed network requests. Deliberate stream interruptions and browser-cancelled requests are excluded from the failure check. Five actual screenshots were refreshed.
- The packaged check reproduced **50.6 → 100** on 19 conclusive checks per version. Baseline had two critical observations and seven failures. Passing checks use severity weights 10/5/3/1. Missing or corrupted conclusive evidence suppresses the score. Coverage and unresolved critical findings remain separate. A full score covers the selected synthetic plan only.
- The PostgreSQL test created and removed its own schema on a temporary, password-protected loopback server. The server stopped after testing. SQLite backup to a separate file passed integrity verification and preserved the full report after two migration passes. PostgreSQL backup restoration remains untested.
- Ruff lint and format checks passed. Node parsed four native JS modules. CI and Compose parsed as YAML. The Docker CLI and actionlint were absent during the 12 December review. A strict pip-audit check of 24 listed public container package pins reported no known vulnerabilities. It used no dependency resolution. Neither image packages nor the Linux dependency closure were verified. The base image tag can change.
- Repository review found only ignored bytecode caches. A pattern-based scan identified a synthetic key-like assertion fixture and no identified real secrets or local data in the change set. The check was limited to current source files. No Git history audit is claimed.

## Local performance sample

Run `python -m scripts.profile_demo` in the installed environment. Measurements used Windows, Python 3.14.11 and SQLite 3.50.4 with temporary storage. Ten sequential full 19-check plans alternated baseline and improved. Each job was created, approved and advanced synchronously without HTTP, queue wait or external inference. The remaining operations ran ten times on this ten-run history.

| Operation | Median wall time |
|---|---:|
| Execute and persist a complete job | 202.47 ms |
| Aggregate filtered dashboard data | 3.31 ms |
| Verify and return the first 15 findings | 5.25 ms |
| Read and render baseline HTML, 24,508 bytes | 3.34 ms |

This is a small local sample. The findings query verifies all matching observations before pagination. Event streaming polls the database and the browser can reread full details. Database connections are short-lived, and writes serialize across workers. The shared outbound client is closed during shutdown. These measurements establish no concurrent throughput or network latency objective.

## Resume

Use [PROGRESS.md](PROGRESS.md) for the exact branch, commands, open work and verification history. Follow [operations](docs/operations.md) for runtime configuration, backup, upgrades, Docker and troubleshooting. Review [SECURITY.md](SECURITY.md) before any shared deployment.

## Local integration after approval

The intended change set is **65 modified tracked files, 8 tracked removals and 61 additions**. The tracked changes include the engine, API, worker and provider boundaries, configuration, tests, dashboard, documentation and formatting. Retirements cover obsolete provider code, the pending task service and tests for removed APIs. The explicit additions below include the five synthetic screenshots and recorded benchmark. Keep the ignore rules, environment template and all four root project documents.

**Exclude** the local virtual environment, build and egg metadata, data directory, SQLite database and sidecars, caches, logs, reports, private grants, credentials, backups and local environment files. Never force-add ignored paths. Review the staged patch before committing. These commands are proposed only and have not been executed.

### Inspect and stage in PowerShell

```powershell
$ErrorActionPreference = 'Stop'
$work = Join-Path $HOME '.codex\worktrees\flagship-assurance\cognis'
$original = Join-Path $HOME 'OneDrive\Documents\dev\cognis'
Set-Location -LiteralPath $work
if ((git branch --show-current) -ne 'codex/flagship-assurance' -or (git rev-parse --short=12 HEAD) -ne '36d4ac980ceb') { throw 'Unexpected branch or base' }
git diff --cached --quiet
if ($LASTEXITCODE -ne 0) { throw 'Index is not clean' }
git status --short --untracked-files=all
$added = @'
ARCHITECTURE.md
CHANGELOG.md
COGNIS_SPEC.md
CONTRIBUTING.md
IMPLEMENTATION_PLAN.md
LICENSE
PROGRESS.md
RELEASE_READINESS.md
SECURITY.md
app/assessment/__init__.py
app/assessment/frameworks.py
app/assessment/jobs.py
app/assessment/lab.py
app/assessment/queries.py
app/assessment/reports.py
app/assessment/results.py
app/assessment/routes.py
app/config.py
app/inference/__init__.py
app/inference/benchmark.py
app/inference/eligibility.py
app/inference/live.py
app/inference/mesh.py
app/inference/providers.py
app/inference/routes.py
app/inference/telemetry.py
app/releasegate.py
app/security/admission.py
app/security/limits.py
app/static/assessments.js
app/static/explore.js
app/static/ui.js
app/storage/database.py
app/threat_intel/inventory.py
docs/benchmark.json
docs/delivery.md
docs/operations.md
docs/screenshots/command-center.png
docs/screenshots/findings.png
docs/screenshots/modelmesh.png
docs/screenshots/regression.png
docs/screenshots/trustgraph.png
requirements-container.txt
scripts/benchmark.py
scripts/profile_demo.py
scripts/verify_install.py
tests/conftest.py
tests/test_assurance.py
tests/test_benchmark.py
tests/test_browser_journey.py
tests/test_evidence_history.py
tests/test_foundation.py
tests/test_inventory.py
tests/test_job_reliability.py
tests/test_mesh.py
tests/test_postgres_integration.py
tests/test_provider_smoke.py
tests/test_readiness_controls.py
tests/test_release.py
tests/test_retired_routes.py
tests/test_telemetry.py
'@ -split '\r?\n'
if (Compare-Object $added @(git ls-files --others --exclude-standard)) { throw 'Review changed file list' }
if (@(git diff --name-only).Count -ne 73) { throw 'Review tracked changes' }
git add --update -- .
if ($LASTEXITCODE -ne 0) { throw 'Tracked staging failed' }
git add -- $added
if ($LASTEXITCODE -ne 0) { throw 'New file staging failed' }
git diff --cached --check
if ($LASTEXITCODE -ne 0) { throw 'Check the staged patch' }
git diff --cached --stat
git diff --cached
```

### Commit and fast-forward only after reviewing the patch

Run in the same PowerShell session. Stop on any unexpected difference or diverged history. No network operation is required.

```powershell
if ((git branch --show-current) -ne 'codex/flagship-assurance') { throw 'Wrong branch' }
if (@(git diff --cached --no-renames --name-only).Count -ne 134) { throw 'Unexpected staged set' }
git commit -m "feat: release Cognis 0.5.0 synthetic assessment demo"
if ($LASTEXITCODE -ne 0) { throw 'Commit failed' }
$release = git rev-parse HEAD
Set-Location -LiteralPath $original
if ((git branch --show-current) -ne 'main') { throw 'Expected main' }
if (git status --porcelain) { throw 'Original checkout has local changes' }
if ((git rev-parse HEAD) -ne (git rev-parse "$release^")) { throw 'Original main changed' }
git merge --ff-only $release
if ($LASTEXITCODE -ne 0 -or (git rev-parse HEAD) -ne $release) { throw 'Verify integration' }
git status --short --branch
```
