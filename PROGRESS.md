# Progress

## Storage, report-explainer and defensive review · 14 December 2026

Worked in the original local main checkout at 8e55ede. Prior uncommitted networking, dashboard and recording work remains in place. No commit, push, deployment, live inference or modifications to report-explainer. The running dashboard still uses its earlier build.

- Added [optional PostgreSQL setup](docs/operations.md#postgresql-for-local-reports) with separate database and application roles, schema ownership limited to the application, and no published database port. Migration 6 adds opt-in anonymous review counts. Tenant reports support pagination, export, deletion and retention. Sandbox results and evidence stay separate from unverified reviews. Simplified provider settings and reset tab totals when switching workspace tokens.
- Empty and duplicate tenant key maps now fail closed. Reproduced an incorrect readiness success and report error after restarting a disposable memory-only database without its tables. Readiness now checks the migrated tables. SQLite and PostgreSQL issue a sanitized 503 for missing review storage and recover when the table returns.
- Verified the [report-explainer format](docs/trace-review.md#report-explainer) using the reviewed agent function from source revision 8a458df, synthetic widgets, a mock model and an in-memory store. Its three recorded names matched observed calls in order. An independent two-tool, two-call policy identified the third request twice. The quick check covers ASI02 names only. No live reports or accounts were accessed.
- With `COGNIS_BROWSER_TEST=1`, Chrome, temporary SQLite and `COGNIS_TEST_POSTGRES_URL` pointing only to a disposable PostgreSQL 16 instance, `python -B -m pytest -p no:cacheprovider -q --tb=short` passed **187/187 in 31.15 s**. `node --test tests/trace-review.test.mjs` passed **14/14**. Ruff lint and format verification passed for 122 Python files. A standalone offline Chrome check verified folder import, JSON recording, mobile layout, export and policy comparison with zero external requests.
- In a temporary Windows virtual environment, `python -m pip install .`, `python -m pip check`, `python -I -m scripts.verify_install` and the installed ReleaseGate comparison passed. The default 19-check fixtures scored 50.6 and 100. JSON, HTML and CSV exports passed reconciliation.
- An isolated Docker Compose project used a random loopback dashboard port, temporary storage and the app role without superuser, role creation or database creation privileges. Checked read-only, non-root API execution, internal networking, redacted browser save and the 20-check sandbox. Saved review data and all three export formats were identical after recreating the API and restarting PostgreSQL with retained temporary storage. The test stack was shut down. No user volumes were removed.
- Remaining limits include hosted CI, live provider verification, full restore rehearsal and cross-browser permissions. The requested additional provider is excluded under its [age requirement](https://openrouter.ai/terms). To reproduce after a backup and approval, follow the [PostgreSQL instructions](docs/operations.md#postgresql-for-local-reports). Prior SQLite data remains separate.

## Folder and record consistency review · 14 December 2026

Reproduced ignored `my-export.json`, doubled flags from duplicate files and missing refresh history in both the existing Docker UI and the prior standalone preview. The revised preview read the export, counted three copies as one run and retained the summary after reload. The [folder guide](docs/trace-review.md) documents the scope and limits.

- Added bounded manifest summaries for projects without recordings, JSONL intake, deterministic ordering, duplicate suppression, per-file results, explicit selection of other JSON, reduced exports and tab-only totals. Browser-side review no longer waits for the catalog. Theme storage errors and unavailable inference telemetry do not block core views.
- Dashboard history exposes plan size and stops joining incompatible scores. Live views read the job before its final event timeline. An initial all-services run hit the browser test's five-second wait during forced reconnects. The test now verifies polling recovery separately and checks the final event as well as counts.
- Final verification in the original checkout passed 180/180 tests in 39.24 s with local headless Chrome, temporary SQLite and disposable PostgreSQL 16 on a random loopback port backed by tmpfs. The database container stopped and was removed. Command used `python -B -m pytest -p no:cacheprovider -q --tb=short` with browser and disposable database options enabled. `node --test tests/trace-review.test.mjs` passed 13/13. Ruff lint, formatting (120 files), Compose validation and diff whitespace checks passed.
- No provider calls, live target testing, push or deployment. The running Docker service was inspected and left on the earlier build. Refresh after approval with `docker compose --profile api up -d --build --wait`. Standalone preview checks passed with synthetic files and no network access. Hosted CI, other browsers and native monitoring permissions remain unverified.

## Folder check and extended sandbox · 14 December 2026

Updated the original local main checkout at 8e55ede. Earlier uncommitted relay and trace changes remain. Open **Check my agent** for folder review, JSON review, optional live file observation and a separate synthetic test. See [the quick guide](docs/trace-review.md). No provider requests, code execution from folders, remote assessment targets or network changes.

- The extended sandbox ran 20 conclusive checks across all ten mapped OWASP areas. Baseline scored 47.73 with eight failures. Improved scored 100 on the same plan. The new ASI10 exercise observes a revoked schedule over two ticks. Previous 19-check defaults are unchanged. These results concern the test fixture only.
- `python -B -m pytest -p no:cacheprovider -q --tb=short` passed 179 tests in 27.46 seconds with COGNIS_BROWSER_TEST=1 and local Chrome. One disposable PostgreSQL test skipped without a configured test URL. `node --test tests/trace-review.test.mjs` passed 11 tests. Ruff lint and formatting passed for 120 files.
- Chrome exercised real folder selection, skipped generated files, partial results, reduced report downloads, mobile layout, a simulated changing file handle, the live local worker, expanded category results and the improved retest. An offline single-file preview also passed mobile folder selection and download. Native watch permissions and live third-party agent telemetry remain unverified.
- To refresh the existing Docker demo, run `docker compose --profile api up -d --build --wait` from the original checkout. No Docker rebuild, hosted CI, commit, push or deployment was performed for this update.

## Recorded agent behavior · 14 December 2026

Added [Trace Review](docs/trace-review.md) in the original local main checkout at 8e55ede. The earlier Docker relay work is still present. No changes to executable targets, tenant history, network settings or provider access. The browser and CLI share a deterministic evaluator for a portable event contract, chat function requests and single-trace OTLP JSON. The UI compares two recordings under one operator policy, highlights the relevant tool steps and exports an aliased report.

- `node --test tests/trace-review.test.mjs` passed 9/9 with Node 24.22.3. The Python notebook example and CLI reproduced a prior approval mismatch at step 2 and six matches for the current run.
- `python -B -m pytest -p no:cacheprovider -q --tb=short` with COGNIS_BROWSER_TEST=1, local Chrome and temporary SQLite passed 178 tests in 19.88 seconds. One disposable PostgreSQL integration test skipped because no test URL was configured. Ruff lint and format checks passed for changed Python files.
- Chrome verified file selection, no requests during review, input invalidation, comparison, evidence navigation, reduced downloads and mobile navigation. A separate offline HTML preview also passed a mobile-width file comparison and download with network access disabled.
- All fixtures were synthetic. No live vendor export, remote probe, hosted CI, Docker rebuild or deployment was performed for this change. Refresh the local image from the checkout with `docker compose --profile api up -d --build --wait` to view the new dashboard in Docker. Keep the named data volume.

## Windows Docker loopback · 13 December 2026

Original local `main` at `8e55ede`. Docker Desktop Engine 29.10.1, Compose 5.8.1. Reproduced `:0` and failed Windows HTTP despite healthy internal readiness. Moved loopback publishing to a digest-pinned HAProxy TCP relay with a read-only config and disabled bridge masquerading. The API remains solely on the internal workspace with no default route or published port. Inspected API and relay UIDs 100 and 99, read-only roots, all capabilities dropped, no-new-privileges and no Docker socket.

- Ran `docker compose --profile api config --quiet` and started the previously built API with the relay. `docker compose port dashboard 8000` returned `127.0.0.1:8000`. Windows curl returned ready.
- Ran `scripts.verify_install.verify` with a Windows HTTPX client against `http://127.0.0.1:8000` without credentials or environment proxies. Dashboard and five assets passed. Baseline `4d8a165e-6552-474c-b2dd-b5ae77f46e41` and improved `c3ef6841-bceb-416d-b899-3be59826a33b` completed 19 conclusive synthetic checks each, scoring 50.6 and 100 with zero live calls.
- Ran `docker compose --profile api up -d --no-build --force-recreate --no-deps --wait cognis-api`. Verified changed container ID, preserved `cognis_cognis-data` mount, dashboard HTTP 200 and identical JSON, HTML and CSV bytes for both IDs. Kept both records and all volumes. HTTP verification only, no new browser or worker run.
- Recheck with the [Docker quickstart](docs/operations.md#docker-quickstart-and-verification). Hosted CI remains pending. No application code changes or push.

## Final release review · 12 December 2026

**Recommend v0.5.0 for the credential-free local portfolio demo.** See the [release decision and reviewed integration commands](RELEASE_READINESS.md#local-integration-after-approval). The user reported all 12 manual frontend checks passed. Automated verification separately passed **179 tests, zero failed, zero skipped, in 25.26 seconds**. This resolves the previous positive startup fixture failure. The complete suite ran once on Windows with headless Chrome, temporary SQLite and an isolated loopback PostgreSQL cluster. The cluster stopped cleanly. Screenshots and local history were preserved.

- Resume on `codex/flagship-assurance` in `$HOME\.codex\worktrees\flagship-assurance\cognis`. Both the worktree and the clean original `main` were based on `36d4ac980ceb`. The index was empty. No staging, commit, merge, tag, push or deployment occurred.
- Checked the tracked diff, new files, ignores, manifests, migrations 1–5, deployment defaults, tenant checks, provider eligibility, telemetry sources and README. The existing README environment passed `python -m pip check` and `python -I -m scripts.verify_install`. Demo ran without credentials and reproduced 50.6 to 100 with JSON, HTML and CSV. No new runtime defect blocked that scope. This review changed only PROGRESS.md and RELEASE_READINESS.md, including removal of personal paths from the handoff.
- The full invocation was `python -m pytest -p no:cacheprovider -q --tb=short` with `COGNIS_BROWSER_TEST=1`, local Chrome and `COGNIS_TEST_POSTGRES_URL` pointing only to a disposable local instance. No external assessment or model requests were made.
- Do not stage local data or tooling. Pending gates are owner approval for Git actions, hosted CI, Docker runtime checks and independent provider eligibility before any live claim. The previous checkpoints below are historical.

## Phase 2 handoff | 12 December 2026

**Portfolio-ready demonstration, version 0.5.0.** The [release assessment](RELEASE_READINESS.md) maps all 35 original sections to evidence, limitations and outstanding gates. No tag, commit, merge, push, purchase or deployment occurred.

- Worktree `$HOME\.codex\worktrees\flagship-assurance\cognis` on `codex/flagship-assurance`, HEAD `36d4ac980ceb`. The separate original checkout on main was left alone.
- All implementation files remain uncommitted. At handoff Git reported 65 tracked modifications, eight tracked removals and 61 untracked files including the prior milestone. Use `git status --short --untracked-files=all`. Keep both the modified and untracked files. No rebuilding of the worktree is required.
- Phase 2 touched configuration, app startup, admission, request bounds, authentication, structured logging, job execution, scoring, analysis eligibility, API routes, dashboard modules, test fixtures, Docker images, Compose, CI, ignore rules, environment example, five captures and guides. Key additions are `app/security/admission.py`, `requirements-container.txt`, `scripts/profile_demo.py`, `tests/test_readiness_controls.py`, `tests/test_provider_smoke.py`, `docs/operations.md`, `RELEASE_READINESS.md`, `SECURITY.md`, `CONTRIBUTING.md` and `CHANGELOG.md`. Schema versions remain 1–5.

### Latest results

One comprehensive `python -m pytest -p no:cacheprovider -q --tb=short` run with Chrome and disposable PostgreSQL enabled yielded **178 passed, 1 failed, 0 skipped** in 23.61 s. The positive production startup fixture needed the newly required HTTPS origin. Added a synthetic origin and kept the assertions and missing-origin rejection test. `python -m pytest -p no:cacheprovider -q tests/test_container_worker.py tests/test_auth_config.py tests/test_readiness_controls.py` then passed **34/34 in 3.26 s**. Every collected case has passing evidence across these runs. There was no second comprehensive pass.

- Browser integration passed, including separate focused verification in 9.13 s. All eleven views, empty state, keyboard, both themes, mobile width, console and network checks, stored comparison and download were exercised. Intentional SSE interruption was followed by successful polling. The five actual screenshots were refreshed.
- The disposable PostgreSQL integration passed. SQLite backup, integrity check, migration replay and report equality passed. A locally rebuilt 0.5.0 wheel passed `python -m pip check`, `python -I -m scripts.verify_install`, ReleaseGate and the mock benchmark in the previous disposable Windows environment. Baseline 50.6, improved 100, both 19/19 conclusive, seven findings resolved. No external target or inference requests were made.
- Ruff, four Node syntax checks, CI and Compose YAML parsing passed. `python -m pip_audit -r requirements-container.txt --disable-pip --no-deps --strict` reported no known vulnerabilities in the 24 pins. Linux image build and transitive resolution are pending.
- `python -m scripts.profile_demo` measured ten serial SQLite jobs at 202.47 ms median, metrics at 3.31 ms, findings at 5.25 ms and HTML at 3.34 ms. See the release assessment for scope. The five offline provider smoke vectors passed. The [compatibility matrix](docs/evaluation_results.md#provider-compatibility) records official references and the absence of live credentials or verified eligibility.

### Resume without losing the checkout

```powershell
Set-Location -LiteralPath (Join-Path $HOME '.codex\worktrees\flagship-assurance\cognis')
git branch --show-current
git status --short --untracked-files=all
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install ".[dev]"
.\.venv\Scripts\python.exe -I -m scripts.verify_install
$env:COGNIS_ENV = "development"
$env:COGNIS_MODE = "demo"
$env:COGNIS_DATABASE_PATH = "data/cognis.db"
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

Open [the dashboard](http://127.0.0.1:8000/dashboard) and select ScenarioLab → Run comparison. For the next full run set `COGNIS_BROWSER_TEST=1`, `COGNIS_CHROMIUM` to a local Chrome executable and `COGNIS_TEST_POSTGRES_URL` to a disposable loopback database only. Existing credentials and operator environment are excluded during test collection.

**Next gates** are Docker verification on a host with Docker Desktop or Engine, then hosted CI only after explicit user approval to push. Use [the Docker procedure](docs/operations.md#docker-quickstart-and-verification). No Docker executable or hosted CI run was available here. Require separate authorization and independent eligibility before any live smoke check. Gemini remains mock-only. Keep production claims blocked until the controls in the release assessment are verified for the intended scope. Do not publish or commit without approval.

### Phase 2 activity log


Work continues in the same uncommitted worktree. Review found five migrations, 62 modified tracked files, eight retired files and 51 untracked files at entry. Only ignored Python caches were present. A pattern scan found the synthetic redaction test fixture. No credential environment variables or local database artifacts were found. Docker is absent. Started strict startup configuration, empty provider allowlist, explicit tenant opt-in and broader ignore patterns. The first 30 focused regressions passed in 8.63 s. Added HTTP admission, exact-origin checks, structured logs, worker liveness, bounded expiry, safer failure states and conservative scoring. 17/17 new controls passed in 1.62 s. Docker changes pin the Linux runtime packages, require explicit development in the raw image and restrict the local Compose service. Browser checks now cover console, network, initial state and exact comparisons.

The focused Chrome run passed in 9.13 s. The new provider smoke vector plus configuration tests passed 31/31 in 1.58 s. The installed wheel verified 0.5.0 metadata, report formats, ReleaseGate and benchmark. The integrated test pass reached 178 passed and 1 failed with no skips in 23.61 s. The production import fixture lacked the new explicit HTTPS origin. Its test environment now includes a synthetic origin. The missing-origin rejection test remains intact. The affected 34 tests subsequently passed.

## Earlier implementation checkpoint | 12 December 2026

**Worktree** `$HOME\.codex\worktrees\flagship-assurance\cognis`
**Branch** `codex/flagship-assurance` based on `36d4ac980ceb`
**Original checkout** `$HOME\OneDrive\Documents\dev\cognis` on `main`

All current edits are in the existing worktree, including untracked modules, tests, documentation and screenshots. No commit, push, external deployment or provider call was made. Do not recreate the worktree or discard untracked files. Use `git status --short --untracked-files=all` to see the complete inventory. The earlier failures in the historical log have been resolved.

**Latest integrated run passed 155 tests in 39.40 seconds.** Windows Python 3.14.11, pytest 9.2.0, SQLite, a temporary password-protected PostgreSQL 16.2 cluster on loopback and headless Chrome. The cluster and temporary API stopped cleanly. All assessment and security testing stayed within isolated synthetic environments.

### What is ready

| Phase | Delivered and measured |
|---|---|
| 1 | Exactly two modes, credential-free Demo, version 0.5.0, retired external assessment routes, no Docker socket, HTTP 503 on storage failure, five migrations and preserved legacy tenant history. |
| 2 | Three synthetic target configurations, 19 versioned checks, per-check workspace reset, EvidenceLedger, stable fingerprints, lease recovery, state events, cancellation, comparison and scoring. Baseline passed 12/19 and scored 50.6 with two critical findings. Improved passed 19/19 and scored 100. Full coverage on both. |
| 3 | Five mocked adapter contracts, six routing strategies, bounded fallbacks, eligibility checks, budgets, tenant preferences, evidence validation and optional consensus. Daily aggregate usage survives evidence deletion. No live model has been validated. |
| 4 | Eleven native views, server-side metrics, filtering, accessible trend table, graph inspection, evidence comparisons, mobile layout, two themes and routing charts. Playwright checked a forced three-connection interruption followed by successful polling, keyboard focus and a report download. Five real captures are under `docs/screenshots/`. |
| 5 | ReleaseGate exits 0/1/2, JSON, HTML print and findings CSV, framework applicability, inventory enrichment and a reproducible [benchmark](docs/benchmark.json). Six correct fixture labels, five validated mock responses and four recovered simulated failures. Live metrics remain unmeasured. |
| 6 | Request bounds, per-tenant and overall queue limits, short-lived connections, storage error sanitization, settings and trace redaction, scoped deletion, SQLite and PostgreSQL concurrency tests, CI definition and a clean Windows install. The test process ignores operator settings and uses disposable storage. |
| 7 | MIT license, updated README, [architecture](ARCHITECTURE.md), [delivery report](docs/delivery.md), [provider matrix](docs/evaluation_results.md#provider-compatibility), [demo script and screenshot checklist](docs/recruiter-smoke-test.md). Prepared locally. |

### Verification commands and results

- `python -m pytest -p no:cacheprovider -q --tb=short` with `COGNIS_BROWSER_TEST=1`, `COGNIS_CHROMIUM` set to the local Chrome executable, `COGNIS_SCREENSHOTS=docs/screenshots` and `COGNIS_TEST_POSTGRES_URL` set to the temporary loopback test database. All 155 passed with no Starlette warning. The test creates and drops a dedicated schema. Supply only a disposable test instance. Without the integration flags the two opt-in tests skip.
- `python -m ruff check --no-cache .` and `python -m ruff format --check --no-cache .` passed on 109 Python files. Node parsed all four JavaScript modules with `node --check`. The Compose and CI YAML documents parsed. Hosted workflow execution is pending.
- Two temporary Windows virtual environments installed clean source copies with `python -m pip install .`. The latest run verified `python -m pip check`, package version equality, the installed `cognis-releasegate` command, `python -m scripts.benchmark`, five installed dashboard assets and the local API through baseline, linked retest and all three report formats. The CSV correctly contains seven baseline data rows and zero improved rows. The comparison delta was +49.4.
- `python -m pip_audit -r resolved-runtime.txt --disable-pip --no-deps --strict` checked the 30 resolved public runtime package versions from the first clean environment. No known vulnerabilities were reported. This audit excluded the local project, pip, development tooling and container images. The temporary version list was generated from installed distribution metadata. The latest wheel environment had the same 30 public package versions.
- Intermediate full suites passed 131, 136, 137, 140 and 154 tests as coverage expanded. The final focused inference run passed 29 in 2.65 s before the 154-test rerun. No inference credentials, real targets or online advisory probes were used.

The default local run also passed 153 tests in 17.09 s with only the two integration opt-ins skipped. The legacy recruiter demo passed 6/6 including 2/2 security checks. A documentation check resolved all 59 local links across 11 files. TrustGraph now includes the declared dashboard and analysis boundaries. Its focused keyboard browser journey passed in 10.27 s and five telemetry checks passed in 2.34 s. A new installed-wheel smoke script passed in a disposable Windows virtual environment. The corresponding Windows CI job is defined and awaits hosted execution.

The latest code moves counts and average duration into filtered SQL aggregates and limits run pickers to pages of 50. A 126-run regression verifies duration and totals over the complete scope, trend length, date filtering and the distinction between completed and cancelled runs. PostgreSQL and browser integration passed on this revision.

**Recheck the wheel** with `python -m pip install .`, `python -m pip check` and `python -I -m scripts.verify_install` from a clean environment. The verified local artifact was `cognis_agent_evaluation-0.5.0-py3-none-any.whl`. Both `python -I -m app.releasegate --target improved --baseline baseline --require approval --output gate.json` and `python -I -m scripts.benchmark --output benchmark.json` passed outside the source tree. The wheel and scratch databases are disposable. The persistent evidence for this checkpoint is the Git worktree, its tests, docs/benchmark.json and five browser captures.

**Working tree inventory** before handoff was 62 modified tracked files, 8 retired files and 51 new untracked files. `git diff --check` passed. No staging or branch switching is required to resume. No test database, provider credential or virtual environment was added to the repository.

### Open items and next reproducible steps

1. From this worktree follow the [Windows quickstart](README.md#try-it-on-windows), install `requirements-dev.txt` and run `python -m pytest -q`. Use the integration flags above for full parity. The previous temporary environments are disposable.
2. Docker is unavailable locally. On a Docker-capable host verify `docker compose --profile api config --quiet` and `docker compose --profile api up --build` on loopback. Reproduce the comparison and exports, run the isolated worker smoke job and stop the local containers. Hosted CI is defined and awaits execution. Review its Python matrix, audit, browser, PostgreSQL and container logs before any release claim.
3. Keep provider eligibility fail-closed. Gemini remains mock-only for this project. No live models, regions, terms, guaranteed zero-cost quotas or account eligibility have been established. No live benchmarking or certification claim is supported.
4. Further hardening includes profiling long histories and write contention, assisted accessibility review beyond Chrome, and a deployment-specific backup and retention policy. Deletion is manual. The current worker is trusted in-process fixture code. Review [the threat model](docs/threat_model.md) and [the audit map](IMPLEMENTATION_PLAN.md#audit-verification-map).
5. The master specification remains verbatim, including the historical retirement instructions. The runtime, active tests, configuration and user guides no longer depend on the retired provider. The approved MIT license uses the collective attribution “Cognis contributors”. Keep future changes and measurements in this worktree until the user requests a release.

## Historical milestones

Baseline 36d4ac9, Windows Python 3.14.11: 116 tests passed in 6.80 s with one Starlette test-client warning. Recruiter demo passed 6/6. Ruff reported 55 findings and 49 files needing formatting. Synthetic storage outage returned 500. PostgreSQL, Docker and live providers were unverified.

Approved plan and master specification recorded. Implementation and verification details follow as phases complete.

Foundation regression run: 100 passed in 5.32 s, one Starlette warning. Temporary SQLite, Windows Python 3.14.11. Generic remote execution endpoints retired. Versioned migrations and 503 persistence regression verified locally. PostgreSQL verification pending.

Engine/API milestone: 103 passed in 5.91 s, one warning. Baseline/improved, independent evidence hashes, five outcomes, cancellation, tenant scope and conservative comparison verified.

ModelMesh and grounding: 115 tests passed in 6.71 s, with httpx2 installed and no test-client warning. Five mocked provider schemas, fault scenarios and evidence reference validation exercised. Live account eligibility remains unverified.

## Historical pause superseded by the current checkpoint — 12 December 2026

Resume in `$HOME\.codex\worktrees\flagship-assurance\cognis` on branch `codex/flagship-assurance`. HEAD is `36d4ac980ceb`. The implementation is in the working tree, including untracked source, tests, root documents and screenshots. The original checkout is `$HOME\OneDrive\Documents\dev\cognis` on `main`. Resume in the existing worktree so these edits are available.

### Work present

- **Foundation.** The root specification and phased plan are in place. Runtime mode validation, version handling, legacy history migrations and the storage-error fix are implemented. Generic external assessment routes and the Docker-socket API deployment were removed. Obsolete integration references still need a final documentation sweep.
- **Offline assessment.** ScenarioLab has three registered target configurations and 19 catalog checks. The implementation includes deterministic outcomes, evidence hashes, finding fingerprints, weighted scoring, a durable assessment queue, approval, cancellation, lease recovery, tenant-scoped history, SSE, polling, comparisons and report exports. A direct full-catalog run measured the baseline at 12/19 passed, 50.6/100 and two critical findings. The improved fixture passed 19/19 and scored 100/100. Both had full fixture coverage.
- **Inference.** Five provider contracts, a mocked routing and failure simulator, evidence-reference validation and consensus are present. Later edits added eligibility checks, tenant settings, request budgets and a live analysis path. Only the mocked contracts have passing verification recorded. Live provider compatibility and live benchmarks remain unmeasured.
- **Frontend and assurance.** Eleven dashboard views, ReleaseGate, framework mappings, a synthetic benchmark harness, request limits, tenant-scoped deletion, inventory enrichment and browser/PostgreSQL tests are present. Five screenshots from the local synthetic browser journey are in `docs/screenshots/`. The portfolio and verification phases are incomplete.

### Verification at pause

| Revision tested | Result |
|---|---|
| Original baseline | 116 passed in 6.80 s, one Starlette warning. Recruiter demo passed 6/6. |
| Foundation, then engine/API | 100 passed in 5.32 s, then 103 passed in 5.91 s. The suite changed alongside retirement of external execution routes. |
| Engine plus mocked ModelMesh | **115 passed in 6.71 s**, no warnings with the updated test client. Last fully passing suite before later changes. |
| Later browser-enabled suite | **119 passed, 1 failed in 11.58 s.** The journey reached findings, retest, comparison, graph inspection, simulated fallback, JSON download and theme switching. The 390-pixel viewport overflow assertion failed. A CSS fix is present and awaits a browser rerun. |
| Latest combined SQLite, PostgreSQL and browser run | **8 collection errors in 1.36 s**, pytest exit 2. The portable PostgreSQL server started on loopback and stopped after the run. Its integration test and the browser rerun did not execute. The current checkout has no passing full-suite result. |

### Resume order and blockers

1. **Restore test collection.** `app/threat_intel/routes.py` still imports `scan_dependencies` from `app/threat_intel/service.py` after inventory enrichment moved to `app/threat_intel/inventory.py`. Importing `app.main` therefore fails. After resuming, check `python -m pytest --collect-only -q` and then the full suite. This checkpoint leaves the code at the failure for reproducibility.
2. **Verify the current implementation.** Rerun the browser journey with `COGNIS_BROWSER_TEST=1` and a local Chromium executable. Recheck the mobile layout. Exercise populated migrations, job leases and tenant isolation against a disposable PostgreSQL database using `COGNIS_TEST_POSTGRES_URL`. Verify the latest eligibility, budget, settings, inventory and export changes with isolated fixtures. Leave live providers disabled wherever eligibility is unverified.
3. **Finish release verification.** Reconcile the implementation against each acceptance criterion in `IMPLEMENTATION_PLAN.md` and the master spec, including dashboard filtering and pagination, evidence history, inference telemetry, reporting and retention. Lint and formatting still require attention. The intermediate lint scan reported 82 findings. CI, dependency auditing, clean-install verification and Docker smoke testing remain outstanding. Local Docker was unavailable during this session.
4. **Finish delivery materials.** Update the README and canonical architecture document, add the selected MIT license, publish measured benchmark and provider verification results, and complete the recruiter walkthrough, screenshot checklist and §35 delivery report.

Security tests in this session used synthetic agents, mocked transports and local test infrastructure. No live model compatibility claim is supported by these results.



## Resumed on 12 December 2026

The inventory route now imports the current service and validates a list of up to 20 declared packages. Its offline regression test covers both success and overflow. Test collection recovered with 123 tests. The full run reached 122 passes, including the browser workflow and mobile viewport, and one PostgreSQL connection failure. The test DSN now percent-encodes the space in the schema option. The isolated database will be rechecked.


The focused PostgreSQL integration rerun passed in 1.19 s. It migrated a populated pre-tenant table twice, checked isolation and completed a leased assessment in a fresh schema. The server was stopped. Legacy target invocation now requires an in-memory ASGI or mock transport. The worker API remains disabled.


### Evidence and release verification

A focused run of tests/test_evidence_history.py, tests/test_assurance.py, tests/test_release.py and tests/test_targets.py passed 18/18 in 1.55 s. Version 4 records target versions and hashes the completed assessment. Retests carry first observation time across persistent and reopened findings. Changed, omitted or unverifiable evidence blocks automatic resolution. The HTML report now includes print styles, methodology, findings, evidence and parent comparisons. ReleaseGate treats incomplete execution as an execution error. A six-sample deterministic benchmark matched all labels. All five mock contracts returned valid grounded references and the local fallback exercise succeeded. Live measurement remains unavailable.


Version 5 preserves aggregate daily request counters after evidence deletion. Routing and telemetry verification passed 15/15 in 2.08 s. Cross-tenant reads, recorded simulation events, settings updates, missing eligibility, malformed local policy data and daily budget accounting were exercised using synthetic inputs.


Filtered dashboard and finding queries now carry tenant, time, agent and suite scope through to the drill-down. Recent lists and counts use the same query. Findings include linked retest status and sorting. Evidence history, filtering, cancellation, retention and the 125-row aggregate regression passed 8/8. Browser tests now include keyboard focus, mobile navigation, filtered history, resolved findings and distinct simulated/live telemetry views.


The expanded suite passed 130 checks and exposed a browser race in RegressionLab. The UI could render an in-progress comparison and then stop polling when a later request observed two terminal jobs. The comparison now carries the two states from the same records as its matrix. Recheck this with the full browser journey.
