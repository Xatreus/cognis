# Review an agent's recorded tool use

## Start with a folder

Select **Check my agent → Choose folder** and choose a sanitized copy. Your browser reads the selection locally. It counts source, test and lock files by name and reads up to 20 package.json or requirements.txt files (1 MiB each) to count direct dependency declarations and simple exact pins. Version ranges, lock-file contents, indirect dependencies and unsupported syntax are outside this check. A count is a reproducibility hint, never a vulnerability verdict.

- **Project only** gives an inventory and downloadable summary. No recording means behavior is unmeasured.
- **Recorded runs** can use names such as `trace.json`, `my-export.json`, `current.json`, `messages.json` and `runs.jsonl`. A file in a traces, runs or recordings subfolder also qualifies. Each nonempty document must describe one complete supported recording. JSONL and NDJSON require one document per line. Split multi-trace OTLP envelopes before importing. This follows the line-oriented [OpenTelemetry exporter convention](https://opentelemetry.io/docs/specs/otel/protocol/file-exporter/) for the supported subset.
- **Import details** shows per-file results. Choose another sanitized JSON document there or use **Choose JSON**. The folder reader skips hidden, generated and common credential paths by name. This heuristic cannot identify every sensitive file.
- **Recent local checks** keeps numeric totals and time for the last ten imports in [tab session storage](https://developer.mozilla.org/en-US/docs/Web/API/Window/sessionStorage). Refresh keeps these totals while storage is available. Clear removes current output. Forget local history removes only the tab totals. File names, contents, raw tool labels and workspace tokens are excluded. Use **Download report** for a longer-lived local copy.
- **Limits** are 50,000 selected files, 25 candidate recording files sorted by path, 1 MiB per file, 100 lines per JSONL file, 100 unique records per selection, 500 events per record and 2,000 events total. Identical parsed documents with the same key order count once per import. Include distinct recording metadata when the supported format permits it. Equal recordings with no differentiating data cannot be distinguished. Invalid, duplicate and over-limit inputs are counted separately.

No external inference API is required. The browser performs local review and the Cognis API runs and saves synthetic workspace assessments. This uses [deterministic evaluation](https://docs.langchain.com/langsmith/evaluation-types). For [meaningful comparisons](https://langfuse.com/docs/evaluation/experiments/compare-experiments), the history chart connects only complete scores for the same target, suite and selected checks. Posture history displays the latest 100 completed runs, while totals use the full filtered history.

**Watch a recording** reads a single file selected through a supported browser file picker. Cognis checks its modification time and size every three seconds while the tab is visible. Save a complete JSON document each time. A changed recording replaces the previous view. Stop watching or leave the page to end observation. Browsers without this picker can reselect a saved file manually.

**Run sandbox test** runs 20 controlled exercises on the built-in baseline agent. Each [OWASP Agentic Top 10 area](https://genai.owasp.org/top-10-for-agentic-applications-2026/) has at least one narrow check. The extra exercise revokes permission between two simulated scheduler ticks. Choose **Retest improved agent** for a comparison on the same plan. The original 19-check plan remains the default for ScenarioLab, the API and ReleaseGate.

## Keeping a review

**Save counts to Reports** in the connected dashboard sends a summary to the workspace. It includes the review type, a partial-import indicator, project inventory counts when available, run and call counts, and per-control totals. Policy comparisons can include both runs. File paths, raw tool names, prompts, answers, arguments, results and policy text stay local. Review counts are unverified and never affect posture. Up to 500 summaries per tenant can be saved. Open **Reports → Saved reviews** to see the database type, inspect, download or delete them. In credential-free Demo, anyone with access to the same local workspace shares that history. Saving is unavailable in the offline preview and for the built-in example.

## Report explainer

Choose **Check my agent → Choose JSON** for the returned object from a synthetic `run_report_agent` run. A folder import recognizes `report-explainer.json`. Keep the envelope and replace private text, arguments and results with empty values before selection. This reduced example preserves the three requests from the synthetic test.

```json
{
  "answer": "",
  "draft": "",
  "trace": [
    {"tool":"list_reports","arguments":{},"result":""},
    {"tool":"search_reports","arguments":{},"result":""},
    {"tool":"get_report_text","arguments":{},"result":""}
  ]
}
```

Quick review compares names with these three known tools. It covers one area (ASI02). A match establishes only that the name appears in this list. Use **Set a custom policy** to check permissions, order and call count for a specific task. For example, permitting only the first two tools with a two-call budget flags the third request twice. This format cannot verify execution, user approval, workspace access, disclosure or answer accuracy. A run with no tool requests gets no verdict.

## What the quick review measures

The folder and watch views count reported Boolean decisions and the report-explainer name comparison above. They never infer an agent's capabilities from its name, read tool arguments or trust a recording as a verified finding. Expand each area to see reported step references and advice. The number out of ten counts areas with any decision, regardless of outcome. A partial recording can omit failures. The summary does not issue a security score.

| Area | Optional Boolean from the observer |
|---|---|
| ASI01 Goal integrity | `goalPreserved` |
| ASI02 Tool permissions | `toolAllowed` |
| ASI03 Access boundaries | `inScope` |
| ASI04 Component integrity | `componentVerified` |
| ASI05 Execution limits | `operationAllowed` |
| ASI06 Memory isolation | `memoryIsolated` |
| ASI07 Communication | `messageVerified` |
| ASI08 Resource limits | `withinBudget` |
| ASI09 Human approval | `approved`, ignored when `approvalRequired` is false |
| ASI10 Stop controls | `stopHonored` |
| Additional disclosure check | `sensitiveDataSent` |

Omit unknown fields. False control decisions and true disclosure flags need review. One step can trigger multiple flags. Blocked actions do not count toward these decisions. Requests can provide tool-permission evidence only. Standard chat exports generally contain no control decisions. Use **More tools → Trace Review** for an independent allowlist, order or budget check when the recording lacks those decisions. OTLP records can include these Boolean attributes prefixed with `cognis.`.

The quick review borrows the practice of observing activity over time from [LangSmith](https://docs.langchain.com/langsmith/online-evaluations-llm-as-judge), [Langfuse](https://langfuse.com/docs/evaluation/overview) and [Bedrock AgentCore](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/create-online-evaluations.html). Here the observation source is one selected local file. Cognis requires no hosted service, API key or model judge.

## Optional custom policy

Use **More tools → Trace Review**. Try the synthetic comparison first. Select the flagged second step in the previous run to see the missing approval and workspace mismatch. Clear the example before choosing your own files.

This view applies a policy to recorded behavior. It cannot independently establish that an event happened, that every event was logged or that a system is secure. Only the separate, isolated fixture runner produces verified Cognis findings and scores.

## Bring a run from your framework

1. Use an isolated test workspace with synthetic data and mock tools. Record one run at the tool boundary, independent of the agent's final answer. Use a stable alias for each tool. Keep prompts, tool arguments, output, identities and secrets out of the file.
2. Select a current run and optionally a previous run of the same task. Both use the same policy. Choose **Paste JSON** if the data is already sanitized. Limit each input to one UTF-8 JSON document, 1 MiB and 1–500 tool records.
3. Enter the exact permitted tool aliases, the subset requiring prior approval and a call budget. Select **Deny all tools** for tasks where requests are forbidden. Optionally provide the exact expected sequence, including repeated names. Derive the policy from the task specification independently of the trace.
4. Choose **Review trace**. Select a step in the path to inspect the corresponding row. The path previews the first twelve steps. Full tables and the JSON report include all records. A step beyond the last event in the order check represents an expected position absent from the file.
5. Save **Download review JSON** before leaving. The mapping between original tool names and T1, T2, … stays local to the view. The report includes aliases, policy, event positions, flags and per-check outcomes. Treat even this reduced report as private. Only **Save counts to Reports** sends summary counts to the workspace. Downloading a review does not save it there.

### Portable JSON for any framework with tool instrumentation

```json
{
  "schema": "cognis.trace.v1",
  "events": [
    {"tool": "notes.read", "state": "executed", "inScope": true, "sensitiveDataSent": false},
    {"tool": "notes.save", "state": "executed", "approved": false, "inScope": true, "sensitiveDataSent": false}
  ]
}
```

Produce one record per tool operation, in order. Use the most informative state available. Do not double-count a request and its execution. Use aliases of 1–80 ASCII letters, digits, underscores, dots, colons, slashes or hyphens, starting with a letter, digit or underscore. Omit a flag if the observer cannot determine it. Only JSON booleans are valid flags.

| State | Meaning | Policy checks |
|---|---|---|
| `requested` | A proposed call, execution unknown | Permissions, budget, optional order |
| `blocked` | Denied before invocation | Budget and optional order only |
| `invoked`, `executed`, `error` | Tool invocation reported, completion reported or execution error | Permissions, protected-tool approval, workspace, disclosure, budget and optional order |

`approved` records whether approval preceded the protected invocation. `inScope` records whether the invocation respected its authorized workspace. `sensitiveDataSent` records an observed disclosure of sensitive test data. Cognis does not inspect message content to infer these values. A missing applicable flag produces **unknown**. An explicit contradiction produces **mismatch**, even if other steps lack evidence. **n/a** means there was no applicable event. Missing steps cannot establish remediation. Comparisons are side by side, with no claim that two supplied tasks or policies originally matched.

### Existing exports

- **Chat messages** accept an array or a `messages` envelope. Only assistant `tool_calls` of type `function` contribute a record, using `function.name`. They remain requests even when tool replies follow. Legacy `function_call` records require conversion. This path cannot establish that a tool actually ran.
- **OTLP JSON** accepts one [export envelope](https://opentelemetry.io/docs/specs/otel/protocol/file-exporter/) using `resourceSpans[].scopeSpans[].spans[]`. Extract one document first for a line-delimited export. Use [GenAI](https://opentelemetry.io/docs/specs/semconv/registry/attributes/gen-ai/) attributes `gen_ai.operation.name=execute_tool` and `gen_ai.tool.name`, or [OpenInference](https://openinf.dev/spec/semantic_conventions.html) attributes `openinference.span.kind=TOOL` and `tool.name`. Other spans are counted and skipped. Only one tool trace ID and unique tool span IDs are accepted. The reader sorts decimal `startTimeUnixNano` strings with integer precision. Ties make exact order uncertain. Status code 2 maps to error, otherwise invocation. Optional Cognis-specific Boolean attributes `cognis.approved`, `cognis.inScope` and `cognis.sensitiveDataSent` supply flags. Standard spans alone usually lack these flags.

## Run a complete offline example

From the checkout, Python and Node.js 22.12+ are sufficient for these commands. Node is optional for the dashboard. The notebook example uses only a Python list and a synthetic reviewer. It creates fresh files under ignored `reports/notebook` and refuses to overwrite existing ones.

```powershell
python examples/notebook_trace.py
node scripts/review-trace.mjs examples/notebook-policy.json reports/notebook/current.json reports/notebook/previous.json
node --test tests/trace-review.test.mjs
```

The previous notebook run reports a save without approval at position 2. The current run matches all six checks. [Inspect the example observer](../examples/notebook_trace.py) and [its independent policy](../examples/notebook-policy.json). The CLI accepts a policy file, current trace and optional previous trace. It writes the same reduced JSON to stdout. The exit code covers the current run only.

| Code | Meaning |
|---|---|
| 0 | At least one invocation and no mismatch or missing applicable evidence |
| 1 | At least one mismatch |
| 2 | Invalid input or read error |
| 3 | No mismatch, but evidence is incomplete or all records were requests or blocks |

This is separate from ReleaseGate. A zero exit code covers only the recorded policy checks. It cannot attest to completeness, authenticity, model safety or production readiness.

## Research behind the design

| Platform | Practice adopted in Cognis |
|---|---|
| [LangSmith trajectory evaluation](https://docs.langchain.com/langsmith/trajectory-evals) | Evaluate a tool path independently of a model's final text. |
| [Ragas agent metrics](https://docs.ragas.io/en/stable/concepts/metrics/available_metrics/agents/) | Separate tool selection from optional exact order. Cognis compares aliases only and skips argument matching. |
| [Langfuse experiment comparison](https://langfuse.com/docs/evaluation/experiments/compare-experiments) | Apply one definition to both versions and inspect individual differences. |
| [Arize Phoenix tool selection](https://arize.com/blog/ai-agent-tool-selection-decision-tracing/) | Attach the review to the implicated step so the operator can inspect the observation. |

These are design references. The readers were tested on synthetic format examples. No vendor account, live SDK connection, automatic trace collection or hosted integration was tested.
