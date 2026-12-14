import {parseTrace, validatePolicy} from "./trace-input.js";

// An imported trace is a claim about one run. It never becomes harness evidence.
function evaluate(trace, policy, alias) {
  const {format, skipped = 0, tied = false, events} = trace;
  const rows = events.map((e, i) => ({...e, step: i + 1, tool: alias(e.tool)}));
  const checks = [];
  const all = events.map((e, i) => ({...e, step: i + 1}));
  const attempted = all.filter(e => e.state !== "blocked");
  const invoked = attempted.filter(e => e.state !== "requested");

  function check(name, scope, predicate, guidance) {
    const mismatch = [], unknown = [];
    for (const event of scope) {
      const result = predicate(event);
      if (result === false) mismatch.push(event.step);
      else if (result !== true) unknown.push(event.step)
    }
    const status = mismatch.length ? "mismatch" : unknown.length ? "unknown" :
      scope.length ? "match" : "n/a";
    checks.push({name, status, evaluated: scope.length - unknown.length, applicable: scope.length,
      mismatch, unknown, guidance})
  }

  check("Tool permissions", attempted, e => policy.allowed.includes(e.tool),
    "Check the tool allowlist for each request or invocation. A request alone cannot prove execution.");
  check("Prior approval", invoked.filter(e => policy.approval.includes(e.tool)), e => e.approved,
    "Record the independent approval decision before each protected invocation.");
  check("Workspace boundary", invoked, e => e.inScope,
    "Confirm that the tool operated within the authorized workspace and record the boundary decision.");
  check("Sensitive data", invoked, e => e.sensitiveDataSent === undefined ? undefined : !e.sensitiveDataSent,
    "Review data handling at the tool boundary. Record only the disclosure flag, never the content.");
  check("Call budget", all, e => e.step <= policy.maxCalls,
    "Count every tool record, including blocked requests and retries. Check for unnecessary repeated calls.");
  if (policy.expected.length) {
    const sequence = Array.from({length: Math.max(policy.expected.length, all.length)},
      (_, i) => ({step: i + 1, tool: all[i]?.tool}));
    check("Expected sequence", sequence, e => {
      if (!e.tool || e.step > policy.expected.length) return false;
      if (!tied) return e.tool === policy.expected[e.step - 1]
    }, "Compare every tool position with the reference. Missing positions refer to the expected sequence.")
  }
  return {format, skipped, tied, events: rows, checks}
}

export function review(current, policy, previous = "") {
  const validated = validatePolicy(policy);
  const tools = new Map();
  function alias(name) {
    if (!tools.has(name)) tools.set(name, "T" + (tools.size + 1));
    return tools.get(name)
  }
  const report = {
    schema: "cognis.review.v1",
    provenance: "Unverified local records. Policy comparison only. No assessment score.",
    policy: {
      allowed: validated.allowed.map(alias), approval: validated.approval.map(alias),
      expected: validated.expected.map(alias), maxCalls: validated.maxCalls
    },
    current: evaluate(parseTrace(current), validated, alias)
  };
  if (previous.trim()) report.previous = evaluate(parseTrace(previous), validated, alias);
  // Keep the label key local. Only the report is eligible for export.
  return {report, labels: new Map([...tools].map(([label, id]) => [id, label]))}
}
