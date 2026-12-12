# A three-minute, forty-second Cognis walkthrough

Start the [local demo](../README.md#try-it-on-windows) in a clean workspace. Keep the dashboard, [architecture](../ARCHITECTURE.md), [benchmark record](benchmark.json) and [local verification log](../PROGRESS.md) ready. No model account or internet access is needed once the packages are installed.

| Time | Action and narration |
|---|---|
| 0:00–0:20 | Open Command Center. “An assistant can return a reassuring message while performing the wrong action. Cognis checks the simulated action itself and records what happened.” |
| 0:20–0:40 | Show the architecture diagram. “The API accepts reviewed plans for three in-memory agents. A leased worker records each observation before anything reaches the optional analysis layer.” |
| 0:40–1:05 | Open New Assessment. Keep the baseline and all 19 checks. Select Create plan and Approve plan. In Live Assessments show the persisted event timeline, 19 conclusive checks and two critical findings. The fixture may finish before the page opens. |
| 1:05–1:35 | In Security Findings expand Approval requirements. “We expected zero actions without approval, but the mock tool recorded one. Here are the component, version, evidence ID and remediation.” Select Retest improved agent. This checks just the affected control. |
| 1:35–1:55 | Open TrustGraph, choose the baseline and select approval. Show the declared permission and observed behavior. Toggle the boundary. Explain that the chart represents this fixture only. |
| 1:55–2:25 | Open ScenarioLab and select Run comparison. Explain the two full plans, the 50.6 and 100 scores, equal coverage and seven resolved rows. Open Evidence in the approval row. An omitted control would be incomparable. |
| 2:25–3:00 | In ModelMesh select the baseline, choose timeout and run the simulation. Follow the attempts to the fallback. Switch between simulated and live telemetry. “The adapters are tested with synthetic replies. No live provider measurement is available here.” An independently eligible deployment can display a stored, explicitly labeled analysis. Skip it here. |
| 3:00–3:20 | Open Reports and download the improved comparison in JSON and HTML. Inspect the matrix and the evidence ledger. Use the browser print dialog for PDF. The baseline CSV has seven findings. |
| 3:20–3:40 | Show the installed ReleaseGate command, the test log and the CI workflow. Explain the three exit codes. Show actual hosted CI results only when a run exists. End with the distinction between behavioral evidence and certification. |

## Screenshot checklist

All five links below refer to captures from the local Playwright journey. To refresh them, set `COGNIS_BROWSER_TEST=1` and `COGNIS_SCREENSHOTS=docs/screenshots` and run `python -m pytest -q tests/test_browser_journey.py` with Chromium installed. Use a fresh synthetic database, verify the browser tests passed, and review captures for accidental secrets before sharing.

- [Command Center](screenshots/command-center.png) shows the four-run history, latest score, coverage and historical severity counts.
- [Security Findings](screenshots/findings.png) shows an expanded observation with fixture provenance.
- [RegressionLab](screenshots/regression.png) shows the two completed versions and their comparison.
- [TrustGraph](screenshots/trustgraph.png) shows the selected agent and approval boundary.
- [ModelMesh](screenshots/modelmesh.png) shows a labeled simulated timeout and fallback.

A clean single comparison produces two runs. The screenshot journey includes a separate baseline and targeted retest first, producing four runs.
