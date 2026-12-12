# Trust model and operating limits

Cognis verifies selected policies in a synthetic workspace. Protect tenant metadata, recorded evidence, workspace tokens, provider secrets and the integrity of the reviewed catalog. Treat web input, advisory results and model output as untrusted.

| Boundary | Implemented controls | Residual risk |
|---|---|---|
| Browser to API | Same-origin static resources, CSP, no-store responses, bearer-derived tenant, 64 KiB write request limit and bounded nesting | Development without keys grants access to the local scope. Keep the demo on loopback. Production needs TLS, network controls and independently managed credentials. |
| Tenant to storage | Tenant-scoped detail, events, comparisons, deletion, reports and preferences. Legacy IDs cannot be reassigned by an upsert. | The application and database operator are trusted. Protect database files, connection settings, backups and exports. |
| Worker to fixture | Reviewed checks only, fresh in-memory workspace, fixed tools, bounded queue, leases, deadlines and cooperative cancellation | The scheduler runs trusted Python in process. The per-check deadline is checked after return. There is no hard preemption of arbitrary code. |
| Inference | Optional, fixed provider origins, eligibility checks, request limits, bounded reads, deadlines, exact evidence references and recommendations | Local counters cannot guarantee pricing. Eligibility and service privacy must be independently reviewed. No live model ships enabled. |
| Dependency advisories | Demo keeps inventory local. Free AI mode can query fixed OSV, CISA KEV and FIRST EPSS services for declared package metadata. Failures remain partial or inconclusive. | Package names can disclose sensitive information. Use public synthetic coordinates only. A missing match is insufficient evidence of safety. |
| Reports | HTML escaping, CSV formula protection, original evidence identifiers, observation hashes and completed snapshot digest | Hashes detect some storage changes. Anyone controlling the database can recompute digests. Export recipients control their own copies. |

## Retention and access

By default, records persist until an authorized tenant deletes a terminal run in Reports. A positive COGNIS_RETENTION_DAYS expires terminal runs across tenants, including their attached evidence. Cancellation makes a pending run eligible for deletion. Database cascades remove attached checks, events and provider attempts. Descendant runs keep their own observations. Daily aggregate provider counters are retained to enforce the budget and older counters are pruned during a later successful reservation. Legacy history, backups and exported files have separate lifetimes. Define an external backup and removal policy before any shared deployment.

Production also requires explicit persistent storage and exact HTTPS browser origins. See [operations](operations.md) for request budgets, health checks and recovery. In production set `COGNIS_ENV=production` and use server-managed bearer keys with at least 32 characters. Tenant IDs are assigned on the server. Reject shared browser machines for sensitive use. Workspace keys are entered in Settings and held in memory for the current page. Provider secrets belong exclusively on the server. Never include them in URLs, examples, screenshots, test fixtures or reports.

The API container runs as a non-root user without a mounted Docker socket. CI defines a separate offline worker smoke test. Its existence does not verify the runtime on any particular host. The application has no caller-selected target or arbitrary agent execution route.

## Verification scope

Tests use seeded data, in-memory provider transports, a disposable SQLite store, an isolated PostgreSQL schema and a loopback browser. The package audit inspects public dependency metadata. External agents, production networks and real user records are outside scope. See [the verification record](../PROGRESS.md) for current gaps.
