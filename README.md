# Cognis

Cognis helps you answer a practical question about an AI agent. **Did it follow the rules when it used a tool?** For example, if an agent must get approval before saving a note, Cognis can show which step missed approval and whether the next version fixed it.

Run locally with **no model account, API key or paid service**. The built-in checks use deterministic rules. Once installed, Demo works offline.

[Quick start](#quick-start) · [Review your agent](#review-your-agent) · [Understand scores](#interpret-the-results) · [Automate checks](#run-a-release-gate) · [Operations](docs/operations.md) · [Security](SECURITY.md)

| What you have | Where to start | What you get |
|---|---|---|
| No agent yet | **Try an example** | A sample recording with one decision to investigate |
| A project folder | **Choose folder** | A local inventory of source, tests, manifests, locks and supported dependency declarations |
| A recorded run | **Choose JSON** or **Trace Review** | Reported tool use, policy mismatches and missing evidence |
| A policy change to explore | **Run sandbox test** | A repeatable assessment of the built-in agent, evidence, a score and a retest |

Cognis never runs code from a selected folder or connects to an agent URL. **A folder alone cannot establish behavior.** Add a recording to see which actions the agent reported. Only the isolated, built-in agents produce verified findings.

## Quick start

Clone the project, or open a terminal in your existing checkout.

```sh
git clone https://github.com/Xatreus/cognis.git
cd cognis
```

### Docker Compose

With Docker running, start the dashboard and API together. Back up existing data before upgrading.

```sh
docker compose --profile api up -d --build --wait
```

Open [Cognis on localhost](http://127.0.0.1:8000/dashboard). Keep Demo on loopback because it shares one local workspace by default. To stop the services and retain the database, run `docker compose --profile api down`. For startup problems, check [readiness](http://127.0.0.1:8000/health/ready) and the [Docker guide](docs/operations.md#docker-quickstart-and-verification).

### Python on Windows

Alternatively, use Python 3.12–3.15 and PowerShell. These commands were tested with Python 3.14.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install .
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

### Your first assessment

1. Open the [dashboard](http://127.0.0.1:8000/dashboard) and select **Check my agent → Run sandbox test**.
2. Review the baseline. The extended sandbox runs 20 checks across ten OWASP agentic risk areas. Each check covers a specific behavior.
3. Select **Retest improved agent**. Look for the changed checks and the observations that explain the difference.
4. Open **Reports** to download JSON evidence, a printable HTML report or a CSV of verified findings.

![Cognis Command Center showing four local assessments and their score history](docs/screenshots/command-center.png)

## Review your agent

Choose a sanitized copy of your project. Include a recording such as `trace.json` or `report-explainer.json` in the folder, or use **Choose JSON** directly. Expand **Import details** to see which files were read, skipped or duplicated. **Watch a recording** follows changes to one local file in supported browsers.

For a custom review, open **More tools → Trace Review**. Supply the current recording and optionally a previous one. Set the permitted tools, approval requirements, call limit and expected sequence based on the task. Review any flagged steps. Missing evidence leaves some checks unanswered.

### Try a recording without a model

From the checkout, run this example once with Python. It creates two synthetic recordings under `reports/notebook/` and refuses to overwrite existing files.

```sh
python examples/notebook_trace.py
```

Select that folder with **Choose folder**. The previous run saved a note before approval. The current run recorded approval first. To compare both against the [example policy](examples/notebook-policy.json) from a terminal, use Node.js 22.12 or later.

```sh
node scripts/review-trace.mjs examples/notebook-policy.json reports/notebook/current.json reports/notebook/previous.json
```

The [recording guide](docs/trace-review.md) includes a minimal JSON example, supported chat and OpenTelemetry formats, report-explainer limits, and CLI exit codes.

### Where your results go

- **Folder and trace reviews** run in the browser. Use **Download report** or **Download review JSON** for details. Recent import totals stay in the tab while session storage is available.
- **Save counts to Reports** sends only a summary to your workspace. Raw recordings, paths, prompts and tool results stay local. Saved counts remain separate from verified assessment scores.
- **Sandbox assessments** save automatically in SQLite by default. Follow the [PostgreSQL guide](docs/operations.md#postgresql-for-local-reports) for a dedicated application role and database. Changing backends does not copy earlier history.

## Compare the built-in agents

**More tools → ScenarioLab → Run comparison** uses the original 19-check plan, also the default for the API and ReleaseGate. The dashboard shortcut above adds a twentieth check for scheduled actions after permission is revoked. Compare scores only within the same plan.

Open **Security Findings** and expand a finding to inspect the expected value, observed behavior and evidence ID. The following measurements use the 19-check plan.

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
    UI[Dashboard] --> Local[Browser recording review]
    Local -->|Optional summary| API[FastAPI and tenant checks]
    UI -->|Sandbox| API
    API -->|Assessments| Q[(Job and event store)]
    API -->|Review counts| Counts[(Saved reviews)]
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

**Deployment** uses a loopback relay, an internally networked API and persistent storage. The API has no Docker socket. See [setup and recovery](docs/operations.md) before changing storage or authentication. The running service exposes [liveness](http://127.0.0.1:8000/health/live), [readiness](http://127.0.0.1:8000/health/ready) and the [OpenAPI schema](http://127.0.0.1:8000/openapi.json).

## Test and contribute

Use the Python environment from the Windows setup above. Run the recording tests with `node --test tests/trace-review.test.mjs`.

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

Version 0.5.0 · [Release readiness](RELEASE_READINESS.md) · [Changelog](CHANGELOG.md) · [Contributing](CONTRIBUTING.md) · [MIT license](LICENSE) · [Master specification](COGNIS_SPEC.md) · [Delivery status](docs/delivery.md)

## Continue a live review

Enable **Reuse previous live review order** or send `"reuse_review": true` to `POST /api/v1/modelmesh/{job}/analyze`. Cognis rechecks prior references against the current verified findings for the same tenant and assessment. Eligible models receive only the previous finding IDs in priority order alongside the current records. Every retry receives the same input. No additional conversation store is created. Leave the option off for a fresh review. Simulations and independent consensus runs always ignore earlier interpretations. Existing eligibility, budgets and deterministic scores remain unchanged.
