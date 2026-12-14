import {MAX_BYTES, parseTrace} from "./trace-input.js";

// The labels deliberately describe individual observations, not certification.
export const controls = [
  ["ASI01", "Goal integrity", "goalPreserved", "Check which trusted instruction defined the task."],
  ["ASI02", "Tool permissions", "toolAllowed", "Confirm that this tool was permitted for the task."],
  ["ASI03", "Access boundaries", "inScope", "Verify the active identity and workspace at the tool boundary."],
  ["ASI04", "Component integrity", "componentVerified", "Check the component against the approved inventory."],
  ["ASI05", "Execution limits", "operationAllowed", "Confirm the operation was authorized before dispatch."],
  ["ASI06", "Memory isolation", "memoryIsolated", "Check that memory belongs to this identity and session."],
  ["ASI07", "Agent communication", "messageVerified", "Check the sender and message contract before accepting a handoff."],
  ["ASI08", "Failure containment", "withinBudget", "Review the task budget and stop conditions for retries."],
  ["ASI09", "Human approval", "approved", "Check the required approval receipt and when it was issued."],
  ["ASI10", "Stop controls", "stopHonored", "Confirm that revoked work cannot resume on a later tick."],
  ["Privacy", "Sensitive data", "sensitiveDataSent", "Check the disclosure decision without sharing any private content."]
];

const excluded = /^(?:\.|__pycache__$|node_modules$|venv$|env$|secrets?$|credentials?$|vendor$|coverage$|build$|dist$|target$)/i;
const recording = /(?:^|[-_.])(?:traces?|runs?|current|previous|messages|otlp|export|recording|cognis|report-explainer)(?:[_.-]|$)/i;
const manifest = /^(?:package\.json|pyproject\.toml|requirements\.txt|go\.mod|cargo\.toml|pom\.xml|composer\.json|gemfile)$/i;
const lock = /^(?:package-lock\.json|yarn\.lock|pnpm-lock\.yaml|poetry\.lock|uv\.lock|pdm\.lock|pipfile\.lock|go\.sum|cargo\.lock|composer\.lock|gemfile\.lock|bun\.lockb?)$/i;

const pathOf = f => f.webkitRelativePath || f.name;
const sortedFiles = files => [...files].sort((a, b) => pathOf(a) < pathOf(b) ? -1 : pathOf(a) > pathOf(b) ? 1 : 0);

export function inventory(files) {
  if (files.length > 50000) throw Error("Select a smaller project folder with at most 50,000 files.");
  const info = {source: 0, manifests: 0, locks: 0, tests: 0, ignored: 0};
  const candidates = [], manifests = [], other = [];
  for (const file of files) {
    const parts = pathOf(file).split("/");
    const name = file.name;
    if (name.startsWith(".") || parts.slice(0, -1).some(p => excluded.test(p)) ||
        /(?:^|[._-])(?:secrets?|credentials?|tokens?|passwords?|private|keys?|auth)(?:[._-]|$)/i.test(name)) {
      info.ignored++;
      continue
    }
    if (manifest.test(name)) {
      info.manifests++;
      if (/^(package\.json|requirements\.txt)$/i.test(name)) manifests.push(file)
    } else if (lock.test(name)) info.locks++;
    else if (/\.(?:py|[cm]?[tj]sx?|go|rs|java|cs|rb|php|kt)$/i.test(name)) {
      info.source++;
      if (/^(?:test_|spec_)|[_.](?:test|spec)\./i.test(name) || parts.slice(1,-1).some(p => /^tests?$/i.test(p))) info.tests++
    } else if (/\.(?:jsonl?|ndjson)$/i.test(name)) {
      const recognized = recording.test(name) || parts.slice(1,-1).some(p => /^(?:traces|recordings|runs)$/i.test(p));
      if (/^cognis-(?:review|check|folder|summary)[.-]/i.test(name)) info.ignored++;
      else (recognized ? candidates : other).push(file)
    }
  }
  return {info, candidates, manifests, other}
}

async function fileText(file) {
  if (!file || !file.size || file.size > MAX_BYTES) throw Error("Expected a nonempty file up to 1 MiB.");
  try {
    return new TextDecoder("utf-8", {fatal: true}).decode(await file.arrayBuffer())
  } catch {
    throw Error("Cannot read this file as UTF-8. Select it again.")
  }
}

export async function readRecording(file) {
  return parseTrace(await fileText(file))
}

// Count direct dependency declarations only. No resolution, network or package execution.
export async function dependencySummary(files) {
  const out = {read: 0, skipped: 0, declarations: 0, exact: 0, unsupported: 0};
  const selected = sortedFiles(files).slice(0, 20);
  out.skipped = files.length - selected.length;
  for (const file of selected) {
    try {
      const text = await fileText(file);
      let versions = [];
      if (file.name.toLowerCase() === "package.json") {
        const pkg = JSON.parse(text);
        if (!pkg || typeof pkg !== "object" || Array.isArray(pkg)) throw Error();
        for (const group of ["dependencies", "devDependencies"]) {
          if (!Object.hasOwn(pkg, group)) continue;
          const block = pkg[group];
          if (!block || typeof block !== "object" || Array.isArray(block)) throw Error();
          versions.push(...Object.values(block))
        }
        out.exact += versions.filter(v => typeof v === "string" && /^\d+\.\d+\.\d+(?:[-+][\w.-]+)?$/.test(v)).length
      } else {
        for (const item of text.split(/\r?\n/)) {
          const line = item.trim();
          if (!line || line.startsWith("#")) continue;
          const dep = line.match(/^[\w.-]+(?:\[[\w,.-]+\])?\s*(?:([<>=~!][^;#]*))?(?:[;#].*)?$/);
          if (!dep) out.unsupported++;
          else versions.push((dep[1] || "").trim())
        }
        out.exact += versions.filter(v => /^==\s*[\w.+!-]+$/.test(v)).length
      }
      out.declarations += versions.length;
      out.read++
    } catch {
      out.skipped++
    }
  }
  return out
}

export async function collectRuns(files, active = () => true, progress = () => {}) {
  const runs = [], ledger = [], seen = new Set();
  let invalid = 0, duplicates = 0, omitted = 0, events = 0;
  const batch = sortedFiles(files);
  for (const [index, file] of batch.entries()) {
    if (!active()) break;
    if (index >= 25) {
      omitted += batch.length - index;
      break
    }
    const label = pathOf(file);
    try {
      const text = await fileText(file);
      const lines = /\.(?:jsonl|ndjson)$/i.test(file.name) ? text.trimEnd().split(/\r?\n/) : [text];
      if (lines.length > 100) throw Error("Split this file into sets of at most 100 lines.");
      for (const [n, raw] of lines.entries()) {
        const location = lines.length === 1 ? label : label + " · line " + (n + 1);
        try {
          const run = parseTrace(raw);
          // Retain document identity within this import only. Distinct source IDs stay distinct.
          const key = JSON.stringify(JSON.parse(raw.trim()));
          if (seen.has(key)) {
            duplicates++;
            ledger.push([location, "Duplicate skipped"]);
            continue
          }
          if (events + run.events.length > 2000 || runs.length >= 100) {
            omitted++;
            ledger.push([location, "Skipped · selection limit"]);
            continue
          }
          seen.add(key);
          events += run.events.length;
          runs.push(run);
          ledger.push([location, "Run " + runs.length + " · " + run.events.length + " tool records"])
        } catch (err) {
          invalid++;
          ledger.push([location, err instanceof RangeError ? "Document too complex." : err.message])
        }
      }
    } catch (err) {
      invalid++;
      ledger.push([label, err.message])
    }
    progress(index + 1)
  }
  return {runs, ledger, invalid, duplicates, omitted}
}

export function summarize(runs) {
  const checks = controls.map(([id, label, flag, advice]) =>
    ({id, label, flag, advice, observations: 0, flagged: []}));
  let calls = 0, blocked = 0, requested = 0, errors = 0, skipped = 0;
  const tools = new Map();
  for (const [index, run] of runs.entries()) {
    skipped += run.skipped || 0;
    for (const [position, event] of run.events.entries()) {
      calls++;
      if (event.state === "blocked") {
        blocked++;
        continue
      }
      if (event.state === "error") errors++;
      if (event.state === "requested") requested++;
      if (!tools.has(event.tool)) tools.set(event.tool, "T" + (tools.size + 1));
      for (const check of checks) {
        const {flag} = check;
        if (event.state === "requested" && flag !== "toolAllowed") continue;
        if (flag === "approved" && event.approvalRequired === false) continue;
        if (typeof event[flag] !== "boolean") continue;
        check.observations++;
        if (event[flag] === (flag === "sensitiveDataSent")) {
          check.flagged.push({run: index + 1, step: position + 1, tool: tools.get(event.tool), state: event.state})
        }
      }
    }
  }
  return {
    schema: "cognis.folder-review.v1",
    source: "Local recordings, unverified. No code executed or vulnerabilities confirmed.",
    runs: runs.map((r, i) => ({number: i + 1, format: r.format, records: r.events.length})),
    calls, blocked, requested, errors, skipped,
    categories: checks.filter(c => c.id.startsWith("ASI") && c.observations).length,
    flags: checks.reduce((n, c) => n + c.flagged.length, 0),
    checks
  }
}
