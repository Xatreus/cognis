# Implementation plan

The full acceptance criteria and final reporting contract are in COGNIS_SPEC.md. Each phase depends on the earlier data contracts. Run focused tests and the full regression suite at each milestone. Record measurements, environment and outstanding gaps in PROGRESS.md.

| Phase | Specification sections | Deliverable and acceptance |
|---|---|---|
| Foundation | 1–4, 25–28, 33 | Two modes, credential-free startup, versioned SQLite/PostgreSQL history migrations, no external assessment targets, no privileged API. Verify old data, tenant scope, status propagation and network boundary. |
| Engine | 8–11, 14–15 | Reviewed versioned checks, three synthetic agents, durable approvals, cancellation, restart, provenance and evidence-based scoring. Verify baseline/improved differences and empty denominators. |
| Inference | 5–7, 12–13, 22, 25 | Five adapter contracts, eligibility registry, bounded routing, schema and reference validation, simulation and optional consensus. Test timeouts, deadlines, invalid references, cost eligibility and total failure. |
| Frontend | 16–22 | Eleven functional views backed by tenant data. Verify keyboard access, themes, history beyond 100 runs, graph provenance, reconnect and comparable retests. |
| Assurance | 10, 21, 23–24, 27, 29 | ReleaseGate, exports, versioned mappings, inventory enrichment and benchmark. Verify gate exit codes, omitted checks, partial intelligence and report parity. |
| Verification | 26, 28, 30, 34 | Resource limits, secret redaction, egress, migration and persistence failures, SQLite and PostgreSQL concurrency, browser, offline install, dependency audit and CI. |
| Release | 31–32, 34–35 | MIT license, actual screenshots, diagrams, recruiter walkthrough and itemized delivery report. Demonstrate from a clean install. |

Audit tracking: verify the API version against package metadata, force a storage failure, seed more than 100 runs for aggregation, test worker egress and deployment socket isolation, exercise bounded input and per-tenant concurrency, and inspect rendering with CSP enabled. Track connection cleanup and event-loop responsiveness under load. Resolve the Starlette test-client warning and establish lint and formatting checks.

## Folder regression checks

Verify renamed exports, duplicate records, unsupported files, manifest summaries, refresh, privacy, API independence and consistent score scope. Test interrupted streaming through the terminal event. Keep imported totals separate from tenant history.

## Simplified agent check · December 2026

Verify local folder discovery, read limits, missing evidence, changing recordings, keyboard and mobile access. Preserve the original plan and verify a separate extended sandbox exercise across all ten OWASP areas. Keep score provenance visible.

## Cross-framework trace review · December 2026

Extend the frontend and evidence boundary with portable, offline policy checks against recorded tool calls. Require separate user policies, explicit unknowns, no network transfer during review, a reduced report and reproducible comparisons. Verify with the notebook example, Node tests and the Chrome journey. Keep executable assessments isolated.

## Phase 2 release review

The seven-phase plan remains the engineering baseline. [Release readiness](RELEASE_READINESS.md) records the current assessment against all 35 sections, including the current test results, production configuration, remaining live-provider limitations and external verification gates. The local demo is the verified distribution scope. No v1.0 publication was authorized.

## Audit verification map

The repository had no separate audit document. This map covers the approved baseline and master-specification issues. The detailed [delivery report](docs/delivery.md) and [progress log](PROGRESS.md) track the local result and remaining work.

| Area | Implementation and verification | Status |
|---|---|---|
| Two modes, retired targets, version alignment | `app/config.py`, `tests/test_retired_routes.py`, `tests/test_targets.py`, `tests/test_mesh.py`, clean package metadata comparison | Verified locally |
| Recorded review storage | `tests/test_saved_reviews.py`, `tests/test_browser_journey.py`, `tests/test_postgres_integration.py`, `tests/trace-review.test.mjs` | Separate summaries, tenant isolation, deletion, retention, report-explainer policy differences and restart verified |
| Persistence status and migration | `tests/test_foundation.py`, `tests/test_postgres_integration.py`, `tests/test_tenant_isolation.py` | Repeated populated migrations and HTTP 503 passed |
| Durable execution, cancellation and leases | `tests/test_assurance.py` and `tests/test_job_reliability.py` | Concurrent claims, recovery, deadline and cancellation passed |
| Aggregate truncation and event delivery | 125-row count and 126-row duration and pagination regressions, SSE resume and tenant checks in `tests/test_job_reliability.py`, interrupted stream and fallback in `tests/test_browser_journey.py` | Verified locally |
| Evidence and score | `tests/test_evidence_history.py`, `tests/test_assurance.py`, `tests/test_release.py` | Comparison, integrity, report reconciliation and gate exits passed |
| Provider safety, deterministic fallback and advisory errors | `tests/test_mesh.py`, `tests/test_telemetry.py`, `tests/test_benchmark.py`, `tests/test_inventory.py` | Mocked only. Live compatibility unverified |
| Body and nesting bounds, credentials, API auth | `tests/test_job_reliability.py`, `tests/test_foundation.py`, `tests/test_trace_capture.py` and `tests/test_api_tenant_isolation.py` | Verified locally with synthetic data |
| Worker boundaries and cleanup | `tests/test_container_worker.py`, `tests/test_isolated_worker.py`, `tests/test_egress.py`, socket-free Compose, non-root image and offline CI smoke job | Local worker tests passed. Docker API, relay and PostgreSQL verified independently. Hosted worker CI pending |
| Browser and CSP | `tests/test_dashboard.py`, `tests/test_browser_journey.py` | Chrome passed with keyboard, light and dark themes, 390-pixel layout and download. Further assistive technology testing remains |
| Formatting, client compatibility and dependencies | Ruff, Node syntax checks, revised test client, pip check and resolved runtime audit | Local checks and installed-wheel smoke passed. Hosted CI pending |
| Storage cleanup, retention and performance | Dedicated connections, explicit deletion, surviving request counters, worker shutdown, bounded queue and tenant limits | SQLite and PostgreSQL exercised. Opt-in terminal expiry verified. No production load guarantee |
| Release materials | MIT license, README, canonical architecture, benchmark record, screenshot gallery and timed walkthrough | Prepared locally. No external publishing |
