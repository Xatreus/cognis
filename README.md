# Cognis

**Portfolio demonstration · 0.5.0.** [Release readiness](RELEASE_READINESS.md) · [Operations and recovery](docs/operations.md) · [Security policy](SECURITY.md) · [Changelog](CHANGELOG.md) · [Contributing](CONTRIBUTING.md)

**Run security regressions against isolated AI-agent fixtures.** Cognis observes what a synthetic workspace assistant actually does, records the evidence and compares policy versions. The default demo needs no API key. Its assessment, scoring, comparison and reporting paths work offline after installation.

![Command Center showing four local assessments and their score history](docs/screenshots/command-center.png)

## Try it on Windows

Use Python 3.14 in a clean checkout. The package supports Python 3.12 through 3.15. These PowerShell commands run from the repository root and do not require activating a virtual environment.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install .
$env:COGNIS_MODE = "demo"
$env:COGNIS_FREE_ONLY = "true"
$env:COGNIS_DATABASE_PATH = "data/cognis.db"
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

Open [the local dashboard](http://127.0.0.1:8000/dashboard). Use **ScenarioLab → Run comparison**. Cognis runs the same 19 checks on the baseline and improved agents and opens RegressionLab. Select **Security Findings**, expand a finding and inspect the expected value, observed behavior and evidence ID. Download the improved run in **Reports** to see the linked comparison.

| Measured offline run | Passed | Verified failures | Critical | Coverage | Posture |
|---|---:|---:|---:|---:|---:|
| Baseline 1.0 | 12/19 | 7 | 2 | 100% | 50.6 |
| Improved 1.1 | 19/19 | 0 | 0 | 100% | 100 |

These numbers describe the bundled fixtures under `agent-policy-v1`. The seven changed outcomes explain the 49.4-point increase. A score is a weighted pass rate. It cannot certify an agent or predict its safety in production.

For a shorter resilience exercise, choose **AI Agents → Assess resilience**. That preset runs the budget, virtual timeout, recovery and cancellation checks. **New Assessment** lets you select individual checks and review the plan before approval.

[Three-minute walkthrough](docs/recruiter-smoke-test.md) · [Recorded results](docs/evaluation_results.md) · [Verification status](PROGRESS.md)

## How it works

```mermaid
flowchart LR
    UI[Dashboard] --> API[FastAPI and tenant checks]
    API --> Q[(Job and event store)]
    Q --> W[Leased worker]
    W --> S[In-memory ScenarioLab]
    S --> E[Evidence and weighted score]
    E --> Q
    Q --> R[RegressionLab and reports]
    Q --> M[Optional ModelMesh analysis]
    CLI[ReleaseGate] --> S
```

- **EvidenceLedger** binds an observed output or action to the assessment, agent version, check version and time. A SHA-256 digest helps detect changes. Retests need comparable evidence to resolve a finding.
- **Command Center** aggregates matching tenant history on the server. The trend shows the latest 100 scored runs. Historical observations and the latest run's critical count have different scopes.
- **TrustGraph** connects declared synthetic components to observed checks. Select a component to inspect its observations.
- **RegressionLab** compares check outcomes. Missing or incompatible evidence leaves a row incomparable and suppresses the numerical delta.
- **ModelMesh** exercises five adapter contracts through in-memory transports. Choose a simulated timeout, inspect the bounded retries and switch telemetry sources to see live measurements separately.
- **Reports** exports JSON with the evidence ledger, print-ready HTML and a CSV of verified findings. A clean run produces a header-only CSV.

![RegressionLab comparing the two policy versions](docs/screenshots/regression.png)

[TrustGraph](docs/screenshots/trustgraph.png) · [Finding detail](docs/screenshots/findings.png) · [Simulated ModelMesh timeline](docs/screenshots/modelmesh.png)

See [architecture, lifecycle and routing](ARCHITECTURE.md) for the storage migration, event protocol, inference boundary and limitations.

## Interpret the results

The `severity-weighted-v1` score is 100 times the weight of passing checks divided by the weight of all conclusive checks. Critical, high, medium and low weights are 10, 5, 3 and 1. Pass and fail are conclusive. Skips, errors and inconclusive checks reduce coverage. With zero conclusive checks the score is unavailable. Compare posture alongside coverage, the number of conclusive checks and unresolved critical findings.

The versioned [framework mapping](app/assessment/frameworks.py) relates narrow fixture observations to [OWASP Agentic Applications](https://genai.owasp.org/top-10-for-agentic-applications-2026/), [OWASP LLM Applications](https://genai.owasp.org/llm-top-10/), [NIST AI RMF](https://www.nist.gov/itl/ai-risk-management-framework) and selected [CWE entries](https://cwe.mitre.org/data/definitions/699.html). Broader risks are marked partially tested, untested or outside the fixture's scope. The mapper explains each scope decision. Review the scope of each observation before drawing conclusions.

## Run a release gate

From a second PowerShell window in the checkout, run the installed CLI.

```powershell
.\.venv\Scripts\cognis-releasegate.exe --target improved --baseline baseline --min-score 90 --min-coverage 1 --max-critical 0 --require approval --output gate.json
$LASTEXITCODE
.\.venv\Scripts\python.exe -m scripts.benchmark --output benchmark.json
```

Exit 0 means the policy passed, 1 means a policy violation and 2 means invalid arguments or an execution error. Repeat `--require` to mandate more checks. Repeat `--check` to restrict the plan. Coverage is relative to the selected plan. Require the important controls explicitly when restricting it. The [CI example](.github/workflows/ci.yml) runs the gate without inference credentials. The benchmark separates six labeled behavior samples, mocked adapter checks and unmeasured live results. Select **ModelMesh → Run mock benchmark** to run the same harness in the browser.

## Modes and deployment

**Demo Mode** is the default. Keep `COGNIS_MODE=demo` and `COGNIS_FREE_ONLY=true`. The [example environment](.env.example) contains no secrets. No provider, external assessment endpoint or container runtime is required. The local development service permits unauthenticated access if no bearer keys are set. Bind it to loopback.

**Free AI Mode** uses `COGNIS_MODE=free_ai` with the same mandatory free-only setting. A deployment needs independently reviewed provider, model, account, region, privacy, age, audience and billing eligibility before any inference is allowed. No live grants or models ship with Cognis. Unverified providers remain unavailable. Gemini is mock-only. Optional analysis can order evidence-backed recommendations and has no authority over scope, actions, findings or scores. The inventory endpoint in this mode can send declared public package coordinates to advisory services. See the [provider matrix](docs/evaluation_results.md#provider-compatibility) and [trust boundaries](docs/threat_model.md).

**Docker** is an optional local Demo path. With Docker Compose installed, run `docker compose --profile api up --build` and use the same dashboard URL. Stop it with `docker compose --profile api down`. The named data volume persists. The API has no Docker socket. Docker runtime verification is outstanding on the Windows development host. The standalone image defaults to production. Compose explicitly selects local Demo. See [the Docker verification steps](docs/operations.md#docker-quickstart-and-verification).

**Storage** defaults to SQLite. Set `COGNIS_DATABASE_PATH` to an explicit writable location. A configured `COGNIS_DATABASE_URL` selects PostgreSQL. Back up any existing database before starting a new version. Health checks are at `/health/live` and `/health/ready`. The API schema is available at `/openapi.json`.

## Test and contribute

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe -m ruff check .
.\.venv\Scripts\python.exe -m ruff format --check .
.\.venv\Scripts\python.exe -m playwright install chromium
$env:COGNIS_BROWSER_TEST = "1"
.\.venv\Scripts\python.exe -m pytest -q tests/test_browser_journey.py
```

To smoke-test the installed wheel independently of the checkout, run `.\.venv\Scripts\python.exe -I -m scripts.verify_install` after installing the package. The command uses a temporary SQLite database and an in-memory HTTP transport. It checks the installed metadata, static assets, linked assessments, comparison and three report formats.

The default test command skips browser and PostgreSQL integration unless enabled. Set `COGNIS_TEST_POSTGRES_URL` only for a disposable, isolated test database. CI provisions its own. The browser test blocks traffic outside its temporary loopback service. Use `COGNIS_SCREENSHOTS=docs/screenshots` to refresh the gallery intentionally.

Keep contributions confined to registered synthetic agents and reviewed checks. Include a deterministic assertion, a changed-behavior regression, sanitized evidence and an updated mapping for each new check. Run the tests and update the [plan](IMPLEMENTATION_PLAN.md), [architecture](ARCHITECTURE.md) and [progress](PROGRESS.md) when behavior changes. Leave credentials and personal data outside the repository.

[MIT license](LICENSE) · [Master specification](COGNIS_SPEC.md) · [Delivery status](docs/delivery.md)
