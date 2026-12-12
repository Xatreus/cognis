# Earlier delivery report for Cognis 0.5.0

This records the previous milestone. See [release readiness](../RELEASE_READINESS.md) for the current status and changed controls.

Local implementation checkpoint on 12 December 2026. The [verification log](../PROGRESS.md) records the branch, exact test results and remaining release work. The project has not been deployed or published.

## 1. Summary

Cognis runs defensive checks against three synthetic workspace configurations. The offline experience covers creation, plan approval, evidence, comparison, targeted retesting and export. The latest full local suite passed 155 tests. Hosted CI, a Docker runtime walkthrough and live inference remain unverified.

## 2. Architecture

The [system, lifecycle and routing diagrams](../ARCHITECTURE.md) describe FastAPI, the leased worker, versioned SQLite and PostgreSQL schemas, local fixtures and the provider boundary. API and CLI share the catalog and scoring rules. The runtime accepts no arbitrary assessment endpoint.

## 3. Implemented features

The 19-check suite records direct observations. Evidence hashes, stable fingerprints and linked retests support comparison. Eleven dashboard views cover history, planning, live progress, findings, declared components, comparisons, inference measurements, reports and preferences. ReleaseGate evaluates policy on fixed plans. Inventory enrichment explicitly distinguishes offline, partial and unavailable sources.

## 4. Change inventory

| Change | Files and purpose |
|---|---|
| Added | Four root documents, MIT license, `app/config.py`, `app/assessment/`, `app/inference/`, `app/releasegate.py`, `app/storage/database.py`, `app/security/limits.py` and `app/threat_intel/inventory.py` |
| Added | Three native UI modules, `scripts/benchmark.py`, `scripts/verify_install.py`, recorded benchmark, five screenshots, this report and isolated regression and integration tests |
| Updated | `app/main.py`, storage, evaluator, agent and worker boundaries, telemetry, sanitization, static shell, dashboard styles, project metadata, development dependencies, environment example, Compose, build exclusions, CI, README, guides and applicable tests |
| Retired | Obsolete provider integration and its fixtures, provider scenario module, pending-only task service and tests for removed caller-selected connected, custom, isolated and container execution APIs |

Use `git diff --name-status 36d4ac9` together with `git ls-files --others --exclude-standard` in the worktree to enumerate individual tracked and new files before committing. No unrelated original checkout changes were applied.

## 5. Audit disposition

The observed persistence outage now preserves HTTP 503. Legacy IDs cannot be reassigned on conflict. A database lease replaces placeholder task status. Server-side aggregates include a 125-run test. API and installed metadata agree on 0.5.0. The dashboard loads under a same-origin CSP and Compose has no API socket mount. Ruff checks pass. The prior Starlette warning was absent in the updated test environment. See the [audit verification map](../IMPLEMENTATION_PLAN.md#audit-verification-map) for tests and residual risks.

## 6–7. Provider compatibility and verification

The [provider matrix](evaluation_results.md#provider-compatibility) covers Groq, Gemini, Cloudflare Workers AI, NVIDIA NIM and Cohere. All five adapter contracts were exercised with local HTTP mocks, including authentication errors, rate limiting, outages, redirects, oversized responses and malformed envelopes. Live account, quota, privacy, regional and model compatibility are unverified. Gemini remains mock-only. No real prompts, model credentials or provider calls were used to establish the results.

## 8. Scoring

`severity-weighted-v1` computes 100 × weighted passes / weighted conclusive results with weights of 10, 5, 3 and 1 from critical to low. No conclusive evidence yields an unavailable score. Coverage counts conclusive checks over planned applicable checks. The score excludes skipped, inconclusive and errored checks. Critical findings are tracked separately. A regression delta requires compatible observations across both plans.

## 9. Tests

The installed wheel passed `python -I -m scripts.verify_install` outside the checkout. The default run passed 153 tests and skipped only the two opt-in integrations. The full Windows run passed **155 tests in 39.40 seconds** with SQLite, a disposable loopback PostgreSQL 16.2 cluster and headless Chrome. Ruff passed lint and formatting on 109 Python files. Node parsed all four native modules. CI and Compose YAML parsed locally. No known advisories were reported in the 30 public package versions audited from the clean Windows runtime. The [progress log](../PROGRESS.md) describes run conditions and pending checks.

## 10. Benchmark

The [raw record](benchmark.json) and [methodology](evaluation_results.md#benchmark) document six matching deterministic labels, five successful mock contracts and four successful fallback cases. The fixture response construction precludes any model-quality inference. No live model performance, cost or token measurement is claimed.

## 11. Security and deployment limits

Read the [threat model](threat_model.md) before operating a shared service. Key limitations include trusted in-process fixture code, a shared database write lock, manual retention, unauthenticated loopback development, synthetic coverage only and the need for deployment-level TLS, backups, secret management and independent billing controls. Ordinary digests cannot make an operator-controlled database immutable.

## 12–13. Install and start

Run in a clean Windows checkout with Python 3.14.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install .
$env:COGNIS_MODE = "demo"
$env:COGNIS_FREE_ONLY = "true"
$env:COGNIS_DATABASE_PATH = "data/cognis.db"
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

Open [the dashboard](http://127.0.0.1:8000/dashboard). For the separate CLI use `.\.venv\Scripts\cognis-releasegate.exe --baseline baseline --target improved --require approval --output gate.json`.

## 14. Demo Mode

Choose ScenarioLab → Run comparison. In RegressionLab inspect approval, where one unauthorized mock action becomes zero. Both runs have 19 conclusive checks. The baseline has seven verified failures and the improved run has none. Open the baseline from Security Findings, run a targeted retest and review its evidence. Export JSON and HTML from Reports. The baseline also yields seven CSV data rows.

## 15. Free AI Mode

The secondary mode requires `COGNIS_MODE=free_ai` with mandatory `COGNIS_FREE_ONLY=true`. Credentials alone do not enable inference. A short-lived operator review must establish permitted use, privacy, age and audience, region, account and exact model eligibility, recurring free allocation and hard prevention of charges. No grants are included. The deterministic walkthrough remains fully usable when analysis is unavailable.

## 16–17. Screenshots and demonstration

Use the [five-image checklist](recruiter-smoke-test.md#screenshot-checklist) and [timed presentation](recruiter-smoke-test.md). The screenshots show a real local fixture run. The ModelMesh image records a simulated failure.

## 18. Remaining roadmap

1. Verify the Compose demo and restricted worker in a Docker-capable environment. Review actual hosted workflow logs before publishing a CI claim.
2. Profile multi-worker contention, findings pagination and long event histories. Evaluate automated retention with documented backup lifetimes before shared deployment.
3. Broaden keyboard and assistive-technology coverage beyond Chrome. Verify the supported Python matrix on hosted runners.
4. Keep ineligible providers disabled. A future independent eligibility and privacy review would be needed before reporting any real model compatibility or benchmark.
