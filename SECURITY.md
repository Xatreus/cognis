# Security policy

Cognis is currently a local demonstration for trusted synthetic fixtures. Keep the listener on loopback. No public deployment, enterprise assurance claim or supported production release is established.

## Reporting a concern

Use the repository's private security advisory channel if enabled, or contact its maintainer privately. No monitored security mailbox or response deadline has been established. Include the version, expected and observed behavior, a synthetic reproduction and sanitized request IDs. Remove credentials, personal data, customer records and full database exports. Avoid posting sensitive details in public issues.

## Deployment boundary

- Use reviewed checks on registered synthetic configurations only. In-process workers cannot sandbox arbitrary code.
- Treat the server-side tenant map, credentials, eligibility policy, database, backups and local exports as sensitive. Revoke exposed credentials at their source and restart the service after replacing configuration.
- Demo has no inference dependency. Keep external analysis disabled unless independently authorized and eligible. Free AI mode also permits public package advisory lookups. Never submit confidential inventory.
- The browser uses an in-memory bearer token and no ambient authentication cookie. Exact browser origins limit cross-origin writes. CORS is a browser control. The unauthenticated development service still requires loopback isolation.
- Request counters and HTTP concurrency apply to one process. A shared deployment requires independent edge controls, TLS, trusted network configuration, verified backup recovery and a retention decision.

See the [threat model](docs/threat_model.md), [operations guide](docs/operations.md) and [release blockers](RELEASE_READINESS.md).
