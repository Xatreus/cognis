# Changelog

## Unreleased · v1.0 preparation

The current package and API report **0.5.0**. No v1.0 tag or publication has occurred.

- Validate the environment, explicit production storage and HTTPS origins. Reject ambiguous bearer configuration. Add process-local HTTP admission limits and configurable worker counts, deadlines and retention.
- Record request IDs, durations, job states and routing outcomes. Check worker responsiveness during readiness. Keep optional provider status separate.
- Require operator and tenant opt-in for inference. Keep Gemini mock-only. Flag unknown quota and live status.
- Reject unverifiable evidence during execution and withhold scores for missing observations. Preserve completed results on export failure and show retry guidance.
- Pin the container runtime package set. Drop Linux capabilities, use a read-only root and isolate Compose traffic. Container execution remains pending.
- Extend synthetic browser and service tests, refresh five screenshots and record small local timing samples.

## Earlier worktree milestone · 0.5.0

Introduced isolated assessments, durable jobs, evidence-backed scoring, linked retests, eleven dashboard views, mock provider contracts, ReleaseGate and three export formats. Removed generic caller-selected execution APIs. Legacy history remains separately readable. See the [earlier delivery report](docs/delivery.md) and [current release assessment](RELEASE_READINESS.md).
