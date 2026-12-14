import {add, btn, cards, details, el, field, grid, intro, metric, notice, panel, pill, pre, row, saveSummary, table} from "./ui.js";
import {MAX_BYTES} from "./trace-input.js";
import {review} from "./trace-review.js";

const read = {tool: "notes.read", state: "executed", inScope: true, sensitiveDataSent: false};
const save = {...read, tool: "notes.save", approved: true};
const sample = events => ({schema: "cognis.trace.v1", events});
const currentExample = sample([read, save]);
const previousExample = sample([read, {...save, approved: false, inScope: false}]);

function download(name, data) {
  const url = URL.createObjectURL(new Blob([JSON.stringify(data, null, 2)], {type: "application/json"}));
  const a = el("a");
  a.href = url;
  a.download = "cognis-" + name + ".json";
  a.click();
  setTimeout(() => URL.revokeObjectURL(url), 1000)
}

function source(title, invalidate) {
  const input = el("input");
  input.type = "file";
  input.accept = ".json,application/json";
  const paste = el("textarea");
  paste.spellcheck = false;
  paste.autocomplete = "off";
  paste.maxLength = MAX_BYTES + 1;
  paste.rows = 4;
  paste.placeholder = "Paste a sanitized JSON document";
  const editor = details("Paste JSON", field(title + " JSON", paste));
  input.onchange = () => {
    paste.value = "";
    editor.open = false;
    invalidate()
  };
  paste.oninput = () => {
    input.value = "";
    invalidate()
  };
  return {
    view: add(el("div", null, "trace-source"), field(title, input), editor),
    populated: () => input.files.length > 0 || !!paste.value,
    set(data) {
      input.value = "";
      paste.value = data ? JSON.stringify(data, null, 2) : "";
      editor.open = !!data
    },
    async text() {
      const file = input.files[0];
      if (!file) {
        if (paste.value.length > MAX_BYTES) throw Error("Each input must be at most 1 MiB.");
        return paste.value
      }
      if (file.size > MAX_BYTES) throw Error("Each file must be at most 1 MiB.");
      try {
        const text = new TextDecoder("utf-8", {fatal: true}).decode(await file.arrayBuffer());
        if (text.trim()) return text
      } catch {
        throw Error("Could not read the file as UTF-8 JSON.")
      }
      throw Error("The selected file is empty.")
    }
  }
}

function verdict(check) {
  const colors = {match: "pass", mismatch: "fail", unknown: "high", "n/a": "muted"};
  return pill(check.status, colors[check.status])
}

function observations(check) {
  const refs = list => list.slice(0, 12).map(i => "#" + i).join(", ") +
    (list.length > 12 ? " +" + (list.length - 12) + " more" : "");
  return add(el("div", null, "trace-verdict"), verdict(check),
    check.mismatch.length ? el("p", refs(check.mismatch), "fail") : null,
    check.unknown.length ? el("p", "Unknown " + refs(check.unknown), "high") : null,
    check.applicable ? el("small", check.evaluated + " of " + check.applicable + " evaluated") : null)
}

function timeline(title, run, labels) {
  const rows = run.events.map(e => {
    const notes = [];
    for (const check of run.checks) {
      if (check.mismatch.includes(e.step)) notes.push(el("div", check.name, "fail"));
      if (check.unknown.includes(e.step)) notes.push(el("div", check.name + " unknown", "high"))
    }
    const flag = value => value == null ? "—" : value ? "Yes" : "No";
    return [e.step, e.tool + " · " + labels.get(e.tool), e.state, flag(e.approved), flag(e.inScope),
      flag(e.sensitiveDataSent), notes.length ? add(el("div"), ...notes) : "—"]
  });
  return panel(title + " · " + run.format,
    el("p", "A dash means no value was supplied or no issue was flagged. " +
      (run.skipped ? run.skipped + " unrecognized or non-tool spans excluded. " : "") +
      (run.tied ? "Equal start times make exact order uncertain." : ""), "muted"),
    table(["#", "Tool", "Reported state", "Approved", "In scope", "Sensitive data sent", "Review"], rows))
}

function pathRow(label, run, labels, timelineView) {
  const path = row(el("strong", label));
  path.classList.add("trace-path");
  const rows = timelineView.querySelectorAll("tbody tr");
  for (const e of run.events.slice(0, 12)) {
    const mismatches = run.checks.filter(c => c.mismatch.includes(e.step));
    const missing = run.checks.filter(c => c.unknown.includes(e.step));
    const hint = mismatches.length ? mismatches.length + " flagged" :
      missing.length ? "Missing evidence" : e.state;
    const control = btn("", () => {
      const target = rows[e.step - 1];
      target.tabIndex = -1;
      target.focus({preventScroll: true});
      target.scrollIntoView({block: "center", inline: "nearest"})
    });
    add(control, el("small", "#" + e.step + " · " + e.tool),
      el("strong", labels.get(e.tool)),
      el("span", hint, mismatches.length ? "fail" : missing.length ? "high" : "muted"));
    if (e.step > 1) path.append(el("span", "→", "muted"));
    path.append(control)
  }
  if (run.events.length > 12) path.append(el("small", "+" + (run.events.length - 12) + " more below"));
  return path
}

function results({report, labels}, example) {
  const {current, previous} = report;
  const same = previous && previous.format === current.format;
  const summary = el("h2", example ? "Synthetic example results" : "Local review results");
  summary.tabIndex = -1;
  const mismatches = current.checks.filter(c => c.status === "mismatch").length;
  const incomplete = current.checks.filter(c => c.unknown.length).length;
  const cols = ["Policy check", ...(previous ? ["Previous"] : []), "Current", "What to review"];
  const matrix = current.checks.map((c, i) => [
    c.name, ...(previous ? [observations(previous.checks[i])] : []), observations(c), c.guidance
  ]);
  const currentTimeline = timeline("Current run", current, labels);
  const previousTimeline = previous && timeline("Previous run", previous, labels);
  const output = add(el("div", null, "trace-results"), row(summary, pill("Unverified evidence", "high"),
    btn("Download review JSON", () => download("review", report)), example ? null : saveSummary(report)),
    cards(metric("Current tool records", current.events.length), metric("Checks with mismatches",
      mismatches, mismatches ? "fail" : ""),
    metric("Checks missing evidence", incomplete, incomplete ? "high" : ""),
    metric("Not applicable", current.checks.filter(c => c.status === "n/a").length)),
    panel("Recorded tool path", el("p", "Select a step to inspect its evidence.", "muted"),
      previous ? pathRow("Previous", previous, labels, previousTimeline) : null,
      pathRow("Current", current, labels, currentTimeline)),
    panel(previous ? "Same policy · two runs" : "Policy checks",
      el("p", "Numbers refer to event positions. A match covers only the supplied evidence. " +
        (previous ? "Compare equivalent tasks only. Missing events never prove a fix." : ""), "muted"),
      previous && !same ? el("p", "Different input formats may describe different stages of a call.", "high") : null,
      table(cols, matrix)), currentTimeline, previousTimeline);
  output.append(el("small", "The downloaded report uses tool aliases. The mapping stays in this view."));
  return {output, summary}
}

export function traceView(root, signal) {
  intro(root, "Trace Review", "Check an agent’s recorded tool use against your own policy. Only counts can be saved to Reports.",
    pill("Local only", "pass"));
  const out = el("div");
  const error = el("div", null, "high");
  error.setAttribute("role", "alert");
  function explain(fn) {
    return async () => {
      try {
        await fn()
      } catch (err) {
        error.textContent = err.message;
        error.scrollIntoView({block: "nearest"})
      }
    }
  }
  let generation = 0;
  function invalidate() {
    generation++;
    out.replaceChildren();
    error.textContent = "";
    notice()
  }
  const current = source("Current run", invalidate);
  const previous = source("Previous run (optional)", invalidate);
  const allowed = el("input"), approval = el("input"), expected = el("input"), limit = el("input");
  allowed.placeholder = "notes.read, notes.save";
  approval.placeholder = "notes.save";
  expected.placeholder = "Optional, in call order";
  limit.type = "number";
  limit.min = 1;
  limit.max = 500;
  limit.value = 10;
  for (const input of [allowed, approval, expected, limit]) {
    input.autocomplete = "off";
    input.spellcheck = false;
    input.maxLength = 40500;
    input.oninput = invalidate
  }
  const denyAll = el("input");
  denyAll.type = "checkbox";
  denyAll.onchange = () => {
    invalidate();
    allowed.disabled = approval.disabled = denyAll.checked
  };
  const split = input => input.value.trim() ? input.value.split(",").map(s => s.trim()) : [];
  function policy() {
    if (!denyAll.checked && !allowed.value.trim()) throw Error("Enter the permitted tools or select Deny all tools.");
    return {
      allowed: denyAll.checked ? [] : split(allowed),
      approval: denyAll.checked ? [] : split(approval),
      maxCalls: limit.valueAsNumber, expected: split(expected)
    }
  }
  async function run() {
    invalidate();
    const token = generation;
    const rules = policy();
    let texts;
    try {
      texts = await Promise.all([current.text(), previous.text()])
    } catch (err) {
      if (signal.aborted || generation !== token) return;
      throw err
    }
    if (signal.aborted || generation !== token) return;
    const [now, before] = texts;
    if (!now.trim()) throw Error("Choose or paste a current run first.");
    const data = review(now, rules, before);
    const example = now === JSON.stringify(currentExample, null, 2) &&
      before === JSON.stringify(previousExample, null, 2);
    if (example) data.report.provenance = "Synthetic example. " + data.report.provenance;
    const {output, summary} = results(data, example);
    out.append(output);
    summary.focus({preventScroll: true});
    output.scrollIntoView({block: "start"})
  }
  const reset = () => {
    invalidate();
    current.set(null);
    previous.set(null);
    allowed.value = approval.value = expected.value = "";
    denyAll.checked = allowed.disabled = approval.disabled = false;
    limit.value = 10;
    root.querySelector("input").focus()
  };
  const example = btn("Try synthetic comparison", explain(() => {
    if (current.populated() || previous.populated() ||
        allowed.value || approval.value || expected.value || denyAll.checked || limit.value !== "10") {
      throw Error("Select Clear first to replace your inputs with the example.")
    }
    current.set(currentExample);
    previous.set(previousExample);
    allowed.value = expected.value = "notes.read, notes.save";
    approval.value = "notes.save";
    limit.value = 2;
    return run()
  }));
  root.append(panel("1 · Choose recorded runs",
    el("p", "Use sanitized test data only. No agent code, endpoints or credentials. Up to 1 MiB and 500 tool records per run."),
    row(example, btn("Download event template", () => download("trace", currentExample), "link")),
    grid(current.view, previous.view),
    details("Supported formats and example",
      el("p", "Use Cognis events, a sanitized Report Explainer response, chat function calls or an OTLP JSON trace with GenAI or OpenInference tool spans."),
      el("p", "Chat records show requests only. Spans report invocations. Only the recorded flags describe approval, workspace scope and disclosure."),
      el("p", "Use one event per tool call. Omit unknown flags. States are requested, blocked, invoked, executed or error."),
      pre(currentExample))),
    panel("2 · Set the policy", el("p",
      "Enter exact tool aliases separated by commas. Approval applies to invocations. Blocked calls count toward the budget and sequence only.", "muted"),
      grid(field("Allowed tools", allowed), field("Require prior approval", approval)),
      grid(field("Maximum tool records", limit), field("Expected sequence", expected)),
      row(add(el("label", null, "trace-deny"), denyAll, "Deny all tools")),
      row(btn("Review trace", explain(run), "primary"), btn("Clear", reset)), error,
      el("small", "Download full results before leaving. Saved counts are separate from verified findings.")), out)
}
