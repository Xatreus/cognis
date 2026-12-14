# Cognis architecture

The service runs deterministic assessments of three registered, in-memory agent configurations. A browser and a standalone release gate share the same check catalog, evidence shape and score function. The CLI runs in process and writes its own report. Web assessments persist between sessions.

## Quick check and sandbox

The default view reads bounded dependency declarations and recordings locally. It stores the last ten imports as anonymous numeric totals and timestamps in tab session storage when available. Raw traces, paths and project names are excluded. The review UI loads independently of the assessment API. A permission-scoped file handle supports polling one recording while visible. Reported decisions have no authority over execution or scoring. The separate sandbox action uses the existing tenant-scoped plan and approval API. The extended catalog includes a revocable in-memory schedule. Existing plans and default jobs keep their 19-check selection. See [the review guide](docs/trace-review.md).

## Local review of recorded behavior

The [recorded-run workflow](docs/trace-review.md) reads sanitized files locally. A shared JavaScript module handles type and size checks, keeps only tool metadata and evaluates an independently supplied policy in the browser or offline Node CLI. Two recordings can be reviewed against the same definition. Reports replace names with aliases. No provider or target is called. The browser can explicitly save bounded counts and fixed labels via tenant-authorized `POST /api/v1/reviews`. The API rejects unsupported fields and inconsistent totals. Saved reviews have server-generated IDs and timestamps. `GET /api/v1/reviews` paginates this separate history and `DELETE /api/v1/reviews/{key}` removes one summary. Full recordings and policies stay local. Inputs are untrusted claims and cannot affect harness scores, findings or ReleaseGate.

## Components and trust boundaries

```mermaid
flowchart TB
  Browser[Local browser] -->|Same origin and bearer if configured| API[FastAPI]
  API --> Auth[Tenant lookup and request limits]
  Auth --> Jobs[Plan and job service]
  Auth --> Queries[Metrics, findings, reports]
  Auth --> Intelligence[Declared package inventory]
  Jobs <--> DB[(SQLite or PostgreSQL)]
  Queries --> DB
  DB <--> Worker[Leased worker thread]
  subgraph Isolated synthetic workspace
    Worker --> Harness[Reviewed catalog]
    Harness --> Agent[Fresh synthetic assistant]
    Agent --> Tools[Mock records, tools and memory]
    Tools --> Observer[Observation and assertion]
  end
  Observer --> DB
  Auth --> Mesh[ModelMesh]
  Mesh --> DB
  Mesh -. eligible analysis only .-> Provider[Restricted inference endpoints]
  Intelligence -. Free AI only .-> Advisory[Fixed public advisory services]
```

The API accepts catalog identifiers and a list of checks. It accepts no user-defined code, endpoints or tool implementations. Each check constructs a new workspace. Tools affect only in-memory synthetic state. The worker thread is a scheduler for trusted bundled code. It cannot safely execute third-party agents. The separate legacy worker image exercises a registered protocol under a restricted runtime. No socket or privileged worker control is mounted in the API.

TrustGraph draws the dashboard, API, worker and optional inference services outside the fixture boundary. The tenant-scoped routing history distinguishes recent mock attempts from live records. Provider connections stay classified as declared unless live activity was recorded.

The dashboard uses FastAPI static delivery and native modules. `dashboard.js` owns navigation, `ui.js` owns shared DOM and HTTP helpers, `assessments.js` owns creation, progress and findings, and `explore.js` owns graph, comparison, inference, settings and exports. Data is rendered through text nodes. The browser stores theme preference locally and holds the workspace token in memory.

## Assessment lifecycle

```mermaid
stateDiagram-v2
    [*] --> created
    created --> validating
    validating --> planning
    planning --> awaiting_approval
    awaiting_approval --> queued: approve
    queued --> running: acquire lease
    running --> running: check or recover expired lease
    running --> analyzing: checks exhausted
    analyzing --> generating_report: compute summary
    generating_report --> completed: all conclusive
    generating_report --> completed_with_limitations: other outcomes
    awaiting_approval --> cancelled
    queued --> cancelled
    running --> cancelled
    analyzing --> cancelled
    generating_report --> cancelled
    running --> failed: deadline or missing fixture
```

Creation records validation, planning and approval events in one transaction. The one-click actions create and approve a plan for a fixed selection. A linked retest waits for its parent to reach a terminal state. Retest checks must come from the parent plan. Approval and cancellation are tenant-scoped. Each active step rechecks the lease, version and deadline. A worker may reclaim a 15-second expired lease, skip committed checks and continue within the original configured deadline (60 seconds by default). An assessment may finish successfully while containing verified policy failures.

Each worker owns one assessment at a time. A database transaction limits outstanding work to 16 jobs per tenant, 256 globally and by default two active leases per tenant across workers. One to four scheduler threads run per API process. Health probes check database connectivity and worker heartbeats independently from optional provider telemetry. SQLite uses immediate writes and WAL. PostgreSQL uses a transaction-scoped advisory lock for orchestration writes. This favors consistency over high write throughput. Connections are short-lived. Scaling beyond a local workload needs load tests and careful lock and pool sizing.

`GET /api/v1/assessments/{id}/stream` uses per-job event sequences, the larger of `Last-Event-ID` and `after`, and heartbeat comments. The dashboard makes three bounded stream attempts with its current cursor before switching to polling. The JSON events route supports cursor polling in batches of 128. State and events are persisted before delivery. Progress counts completed observations. No provider output controls the state machine.

## Evidence and reporting

Each observation records the expected and actual values, component, action and audit lists, timestamp, agent and check versions, assessment ID and SHA-256 digest. A failed assertion creates a verified finding with a separate finding ID, evidence reference, remediation and stable fingerprint. The fingerprint covers the agent family, check, check version and component so it survives a target version change.

A completed snapshot hashes its ID, plan, ordered checks and score summary. Detail and export reads check that digest when present. Earlier records may lack it. Comparisons validate observation hashes, scope, versions and outcomes. Omitted or inconclusive checks cannot resolve a finding. Linked runs retain first observation time and can show persistent, resolved or reopened findings. Hashes are integrity checks within the storage trust boundary. A database administrator could rewrite data and hashes together.

The severity-weighted score uses only conclusive results. Coverage uses planned applicable checks. Critical failures remain independent of the score. The framework mapper describes a limited subset of each external risk. Findings CSV contains one row per failure. JSON and printable HTML also contain technical results and evidence. A deleted assessment loses its events, checks and inference attempts. Children retain their own observations and lose the link. Aggregate daily usage survives deletion to prevent budget resets.

## Model routing

```mermaid
flowchart LR
    Request[Explicit analysis request] --> Snapshot[Completed verified snapshot]
    Snapshot --> Sim[Simulation]
    Sim --> Mock[Seeded HTTP mock transport]
    Snapshot --> Eligible{Free AI and eligible binding?}
    Eligible -->|No| Unavailable[Analysis unavailable]
    Eligible -->|Yes| Rank[Strategy and tenant preferences]
    Rank --> Limit[Budget, circuit and deadline]
    Limit --> Adapter[Approved provider adapter]
    Adapter --> Validate[Schema and exact evidence references]
    Mock --> Validate
    Validate -->|Accepted| Interpretation[Separate interpretation event]
    Validate -->|Rejected or failed| Retry{Attempts remaining?}
    Retry -->|Yes| Limit
    Retry -->|No| Unavailable
```

Demo simulations use independent synthetic health profiles and failure sequences. Optional real analysis requires a reviewed, expiring local policy tied to a specific credential fingerprint, model and account where applicable. No live policy is bundled. A deployment must independently enforce a zero-cost hard stop. Routing checks tenant preferences and daily budgets, a shared provider cap, recent failures, deadlines and attempt limits. The shared HTTP client ignores proxy environment settings, disallows redirects and closes on application shutdown.

The analysis schema permits only known finding IDs with matching evidence IDs and catalog recommendations. Consensus compares the two accepted orderings when both exist. Failed analysis leaves the original observations intact. Live and simulated telemetry use distinct sources. Token counts are absent when the transport supplies no usage information.

## Migration and operating limits

| Version | Change |
|---|---|
| 1 | Preserve legacy evaluation payloads and existing tenant IDs. Assign pre-tenant rows to the reserved legacy scope. |
| 2 | Add assessment plans, states, leases, results and ordered events. |
| 3 | Add tenant inference preferences and request-attempt history. |
| 4 | Record target versions, report digests and queue and lineage indexes. |
| 5 | Backfill daily request counters independently of assessment retention. |
| 6 | Create the separate tenant-indexed saved_reviews table for opt-in counts. |

Startup applies pending versions transactionally and rejects unknown newer versions. The legacy fixture endpoint and tenant history remain available with original scoring. The current assessment metrics exclude those legacy records. Back up the database before upgrading. Rollback requires restoring the backup with its matching application version.

The implementation is designed for a small trusted deployment. Terminal assessments and saved reviews use manual deletion by default. The optional PostgreSQL Compose override initializes a dedicated login and schema on a new volume. The API checks the required tables during readiness probes. Positive COGNIS_RETENTION_DAYS enables bounded expiry batches. Backups and exports remain separate. Database queries aggregate counts and average durations across all matching jobs. The trend query returns up to 100 recent summaries and assessment pickers request 50 records at a time. The findings query verifies matching observations before paginating them, so large histories require additional profiling. See [the threat model](docs/threat_model.md) and [verification record](PROGRESS.md).
