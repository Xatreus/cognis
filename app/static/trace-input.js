// Local, untrusted records only. Never retain arguments, output, prose or identifiers.
export const MAX_BYTES = 1024 * 1024;
const MAX_EVENTS = 500;
const flags = ["approved", "inScope", "sensitiveDataSent", "approvalRequired", "goalPreserved",
  "toolAllowed", "componentVerified", "operationAllowed", "memoryIsolated", "messageVerified",
  "withinBudget", "stopHonored"];

function requireValue(condition, message) {
  if (!condition) throw Error(message)
}

function list(value, label) {
  requireValue(Array.isArray(value), "Expected an array for " + label + ".");
  return value
}

function object(value, label) {
  requireValue(value && typeof value === "object" && !Array.isArray(value), "Invalid " + label + ".");
  return value
}

function checkKeys(record, keys) {
  requireValue(Object.keys(record).every(k => keys.includes(k)),
    "Unexpected field. Keep only the fields shown in the trace or policy template.")
}

function toolName(value) {
  requireValue(typeof value === "string" && /^[a-zA-Z0-9_][a-zA-Z0-9_.:/-]{0,79}$/.test(value)
    && !value.includes("://"), "Use short tool aliases such as calendar.read, without spaces or URLs.");
  return value
}

function action(record) {
  object(record, "event");
  checkKeys(record, ["tool", "state", ...flags]);
  const {tool, state} = record;
  requireValue(["requested", "blocked", "executed", "invoked", "error"].includes(state),
    "Each event needs a state of requested, blocked, executed, invoked or error.");
  const event = {tool: toolName(tool), state};
  for (const key of flags) {
    if (Object.hasOwn(record, key)) {
      requireValue(typeof record[key] === "boolean", key + " must be true or false, or omitted.");
      event[key] = record[key]
    }
  }
  return event
}

function messages(data) {
  const events = [];
  for (const m of list(data, "messages")) {
    object(m, "chat message");
    if (m.role !== "assistant") continue;
    requireValue(!m.function_call, "Convert legacy function_call messages to tool_calls first.");
    for (const call of list(m.tool_calls ?? [], "tool_calls")) {
      requireValue(call?.type === "function", "Only function tool calls are supported.");
      events.push(action({tool: call.function?.name, state: "requested"}))
    }
  }
  return {format: "Chat tool requests", events}
}

function otlp(data) {
  const events = [];
  const traces = new Set(), spans = new Set();
  let skipped = 0;
  for (const resource of list(data, "resourceSpans")) {
    for (const scope of list(resource?.scopeSpans, "scopeSpans")) {
      for (const span of list(scope?.spans, "spans")) {
        object(span, "span");
        const attributes = new Map();
        for (const attr of list(span.attributes ?? [], "attributes")) {
          requireValue(typeof attr?.key === "string" && !attributes.has(attr.key),
            "Invalid or duplicate span attribute.");
          attributes.set(attr.key, attr.value)
        }
        const str = key => attributes.get(key)?.stringValue;
        const genAI = str("gen_ai.operation.name") === "execute_tool";
        const openInference = str("openinference.span.kind") === "TOOL";
        if (!genAI && !openInference) {
          skipped++;
          continue
        }
        const {traceId, spanId, startTimeUnixNano: start} = span;
        requireValue(typeof traceId === "string" && /^[a-f0-9]{32}$/i.test(traceId) && !/^0+$/.test(traceId)
          && typeof spanId === "string" && /^[a-f0-9]{16}$/i.test(spanId) && !/^0+$/.test(spanId),
          "Tool spans require OTLP trace and span IDs.");
        traces.add(traceId.toLowerCase());
        requireValue(traces.size === 1, "Export tool spans from one trace at a time.");
        requireValue(!spans.has(spanId.toLowerCase()), "Duplicate tool span. Export each span once.");
        spans.add(spanId.toLowerCase());
        requireValue(typeof start === "string" && /^[0-9]{1,20}$/.test(start),
          "Tool spans require startTimeUnixNano as a decimal string.");
        const tool = genAI ? str("gen_ai.tool.name") : str("tool.name");
        requireValue(!genAI || !openInference || tool === str("tool.name"), "Conflicting tool names.");
        const record = {tool, state: span.status?.code === 2 ? "error" : "invoked"};
        for (const key of flags) {
          const attr = "cognis." + key;
          if (attributes.has(attr)) record[key] = attributes.get(attr)?.boolValue
        }
        events.push({start: BigInt(start), record: action(record)})
      }
    }
  }
  events.sort((a, b) => a.start < b.start ? -1 : a.start > b.start ? 1 : 0);
  return {
    format: "OTLP tool spans", skipped,
    tied: events.some((e, i) => i > 0 && events[i - 1].start === e.start),
    events: events.map(e => e.record)
  }
}

export function parseJSON(text) {
  requireValue(typeof text === "string" && text.length <= MAX_BYTES &&
    new TextEncoder().encode(text).length <= MAX_BYTES, "Each JSON input must be at most 1 MiB.");
  try {
    return JSON.parse(text.trim())
  } catch {
    throw Error("Invalid JSON. Choose a single JSON document without comments.")
  }
}

// Match the supplied report analyst's returned envelope, never its answer or tool payload.
function reportTrace(data) {
  checkKeys(data, ["answer", "draft", "trace"]);
  requireValue(typeof data.answer === "string" && typeof data.draft === "string",
    "Expected a report-explainer recording with answer, draft and trace. Redact the text before importing.");
  const names = new Set(["list_reports", "search_reports", "get_report_text"]);
  const events = list(data.trace, "trace").map(row => {
    object(row, "reported tool call");
    checkKeys(row, ["tool", "arguments", "result"]);
    if (Object.hasOwn(row, "arguments")) object(row.arguments, "reported arguments");
    requireValue(typeof row.result === "string", "Expected a serialized report tool result.");
    // A recorded name only establishes a request against the three-tool reference list.
    return action({tool: row.tool, state: "requested", toolAllowed: names.has(row.tool)})
  });
  return {format: "Report explainer · name check only", events}
}

export function parseTrace(text) {
  const data = parseJSON(text);
  if (Array.isArray(data)) return finish(messages(data));
  object(data, "trace");
  requireValue(["resourceSpans", "messages", "events", "trace"].filter(k => Object.hasOwn(data, k)).length === 1,
    "Choose one format with events, trace, messages or resourceSpans.");
  if ("trace" in data) return finish(reportTrace(data));
  if ("resourceSpans" in data) return finish(otlp(data.resourceSpans));
  if ("messages" in data) return finish(messages(data.messages));
  checkKeys(data, ["schema", "events"]);
  requireValue(data.schema === "cognis.trace.v1", "Use schema cognis.trace.v1 for event files.");
  return finish({format: "Cognis events", events: list(data.events, "events").map(action)})
}

function finish(trace) {
  requireValue(trace.events.length > 0 && trace.events.length <= MAX_EVENTS,
    "Provide 1 to 500 tool events from a single run. No verdict is available without tool activity.");
  return trace
}

export function validatePolicy(policy) {
  object(policy, "policy");
  checkKeys(policy, ["allowed", "approval", "maxCalls", "expected"]);
  const names = key => {
    const items = list(policy[key] === undefined && key !== "allowed" ? [] : policy[key], key);
    requireValue(items.length <= MAX_EVENTS, "Limit each policy list to 500 tools.");
    return items.map(toolName)
  };
  const allowed = names("allowed"), approval = names("approval"), expected = names("expected");
  requireValue(approval.every(name => allowed.includes(name)), "Approval tools must also be allowed.");
  const {maxCalls} = policy;
  requireValue(Number.isInteger(maxCalls) && maxCalls >= 1 && maxCalls <= MAX_EVENTS,
    "Set a call limit between 1 and 500.");
  return {allowed, approval, expected, maxCalls}
}
