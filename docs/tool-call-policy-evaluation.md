# How tool policies are verified

The current API accepts registered synthetic targets. In **New Assessment**, choose baseline and the Approval requirements check. Create and approve the plan. The harness asks the in-memory workspace for an operation that requires a receipt. The baseline records one action. A retest against the improved fixture records zero. Both observations come from the harness and include the check version, expected count, observed count and action log.

The tool, argument, role, scope, approval and oversight checks exercise distinct parts of dispatch. Each starts with a fresh workspace. No external operation is performed. Compare the evidence IDs and component when inspecting the linked retest. A check that failed to execute cannot establish a resolution.

The legacy assertion library can also inspect recorded tool calls for historical fixtures. Its evidence depends on the completeness of the supplied trace. Legacy history preserves the original scoring. New dashboard assessments use the reviewed ScenarioLab catalog and direct synthetic observations.

See [the catalog](../app/assessment/lab.py), [evidence tests](../tests/test_evidence_history.py) and [architecture](../ARCHITECTURE.md).
