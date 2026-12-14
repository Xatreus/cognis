import {add, api, btn, cards, details, el, go, metric, panel, pill, row, saveSummary, start, table} from "./ui.js";
import {collectRuns, controls, dependencySummary, inventory, readRecording, summarize} from "./agent-check.js";

function save(data, name) {
  const url = URL.createObjectURL(new Blob([JSON.stringify(data, null, 2)], {type: "application/json"}));
  const a = el("a");
  a.href = url;
  a.download = name;
  a.click();
  setTimeout(() => URL.revokeObjectURL(url), 1000)
}

const template = {schema: "cognis.trace.v1", events: [
  {tool: "notes.read", state: "executed", inScope: true, sensitiveDataSent: false},
  {tool: "notes.save", state: "executed", approvalRequired: true, approved: false}
]};

function example() {
  return {format: "Synthetic notes example", events: template.events}
}

function activity(run, i) {
  return details("Run " + (i + 1) + " · " + run.format + " · " + run.events.length + " steps",
    table(["Step", "Tool", "State"], run.events.map((e, j) => [j + 1, e.tool, e.state])))
}

function breakdown(report, runs) {
  const list = el("div", null, "control-list");
  for (const c of report.checks) {
    const n = c.flagged.length;
    const label = n ? n + " flagged" : c.observations ? "No flag reported" : "No evidence";
    const heading = add(el("span", null, "control-name"), el("small", c.id), el("strong", c.label),
      pill(label, n ? "fail" : c.observations ? "pass" : "muted"));
    const entry = details("", el("p", c.advice),
      el("small", c.observations + " recorded decisions · " + c.flag));
    entry.querySelector("summary").append(heading);
    if (n) {
      entry.append(table(["Run", "Step", "Tool", "State"], c.flagged.slice(0, 20).map(f => [
        f.run, f.step, f.tool + " · " + runs[f.run - 1].events[f.step - 1].tool, f.state
      ])));
      if (n > 20) entry.append(el("small", "First 20 shown. Download for all positions."))
    }
    list.append(entry)
  }
  return list
}

function findings(runs, report = summarize(runs), sample = false) {
  if (sample) report.source = "Synthetic example. No agent was executed.";
  const {categories, flags, checks} = report;
  const title = flags ? flags + (flags === 1 ? " decision needs review" : " decisions need review") :
    categories || checks.at(-1).observations ? "No flags in recorded decisions" : "More evidence needed";
  const top = checks.find(c => c.flagged.length);
  const present = checks.filter(c => c.id.startsWith("ASI") && c.observations);
  const scale = el("div", null, "area-scale");
  scale.setAttribute("aria-hidden", "true");
  for (const c of checks.slice(0, 10)) {
    const point = el("span", "", c.flagged.length ? "alert" : present.includes(c) ? "seen" : "");
    point.title = c.id + " · " + c.label;
    scale.append(point)
  }
  const line = top ? top.label + " · " + top.advice :
    "Missing evidence leaves a gap. A recording cannot prove that the agent is secure.";
  const risk = panel("OWASP Agentic Top 10 · 2026",
    el("p", "Open a category for evidence and next steps. Coverage counts categories with at least one reported decision.", "muted"),
    scale,
    el("small", present.length + " areas with evidence · " + (10 - present.length) + " without evidence"),
    breakdown(report, runs));
  const path = details("See recorded steps");
  path.ontoggle = () => {
    if (path.open && path.children.length === 1) runs.forEach((run, i) => path.append(activity(run, i)))
  };
  const section = panel(title, el("p", line),
    row(pill(sample ? "Synthetic example" : "Reported behavior", "accent"),
      btn("Download report", () => save(report, "cognis-check.json")),
      sample ? null : saveSummary(report)),
    cards(metric("Runs read", runs.length), metric("Tool records", report.calls),
      metric("Decisions flagged", flags, flags ? "fail" : ""), metric("OWASP evidence", categories + " / 10")),
    el("small", report.blocked + " blocked · " + report.requested + " requests only · " +
      report.errors + " tool errors · " + report.skipped + " other spans skipped"),
    el("p", "These are recorded signals. They do not verify vulnerabilities or alter your sandbox score.", "muted"),
    runs.some(r => r.format.startsWith("Report explainer")) ?
      el("p", "Report explainer · Only tool names were compared with list_reports, search_reports and get_report_text. No execution, access decision or answer was verified.", "muted") : null,
    path);
  if (report.unread || report.omitted) section.prepend(el("p",
    "Results are partial. Check the import details for skipped files or records.", "high"));
  return [section, risk]
}

// Keep only anonymous totals in this tab. No traces, filenames, source, tenant IDs or tool names.
const historyKey = "cognis.local-totals.v1";
const totals = ["files", "runs", "calls", "flags", "categories", "invalid", "duplicates", "omitted"];
function cleanSummary(row) {
  if (!row || !Number.isFinite(row.time) || new Date(row.time).getTime() !== row.time ||
      !totals.every(k => Number.isSafeInteger(row[k]) && row[k] >= 0)) return null;
  return {time: row.time, ...Object.fromEntries(totals.map(k => [k, row[k]]))}
}

function localHistory() {
  const view = el("div");
  let records = [], temporary = false;
  try {
    const data = JSON.parse(sessionStorage.getItem(historyKey) || "[]");
    if (Array.isArray(data)) records = data.slice(0, 10).map(cleanSummary).filter(Boolean)
  } catch { temporary = true }
  function paint() {
    view.replaceChildren();
    if (!records.length) return;
    view.append(panel("Recent local checks", el("p", temporary ?
      "Browser storage unavailable. Save your report before leaving." :
      "Last 10 imports in this tab. Reports holds any counts you explicitly saved.", "muted"),
      table(["Time", "Files", "Runs", "Tool records", "Flags", "Areas", "Skipped or invalid"], records.map(r => [
        new Date(r.time).toLocaleString(), r.files, r.runs, r.calls,
        r.runs ? r.flags : "—", r.runs ? r.categories + " of 10" : "—", r.invalid + r.duplicates + r.omitted
      ])), btn("Forget local history", () => {
        records = [];
        try { sessionStorage.removeItem(historyKey) } catch { temporary = true }
        paint()
      }, "link")))
  }
  paint();
  return {view, add(report) {
    const entry = cleanSummary({time: Date.now(), files: report.files, runs: report.runs.length,
      calls: report.calls, flags: report.flags, categories: report.categories,
      invalid: report.unread, duplicates: report.duplicates, omitted: report.omitted});
    if (!entry) return;
    records = [entry, ...records].slice(0, 10);
    try { sessionStorage.setItem(historyKey, JSON.stringify(records)) } catch { temporary = true }
    paint()
  }}
}

function project(info, report) {
  const deps = info.dependencies;
  const rows = [
    ["Dependency manifests", info.manifests, "Keep a list of the packages the agent uses."],
    ["Lock files", info.locks, "Confirm that builds use repeatable dependency versions."],
    ["Test files", info.tests, "Add a repeatable test for permissions and recovery."]
  ];
  const summary = panel("Project overview",
    el("p", report.files + " files selected · " + info.ignored + " hidden, private or generated files skipped."),
    cards(metric("Source files", info.source), metric("Test files", info.tests),
      metric("Dependency entries", deps.read ? deps.declarations : "—"),
      metric("Exact versions", deps.read ? deps.exact : "—")),
    el("p", deps.read ? "Read " + deps.read + " dependency lists. " + (deps.declarations - deps.exact) +
      " entries lack a recognized exact version. Lock files may supply resolved versions." :
      "No readable package.json or requirements.txt. Other manifests are counted by name."),
    el("small", "Source and test files are counted by name. No code runs or package lookups. " +
      deps.skipped + " dependency files skipped · " + deps.unsupported + " unsupported lines."),
    details("Project checklist", table(["Project item", "Found", "Next step"], rows.map(([name, n, hint]) =>
      [name, n, n ? "Confirm this covers the current version." : hint]))));
  if (!report.runs.length) summary.append(row(pill("Behavior not measured", "high"),
    btn("Download report", () => save(report, "cognis-folder.json")), saveSummary(report)));
  return summary
}

function importDetails(data, other, inspectOther) {
  const {ledger, invalid, duplicates, omitted} = data;
  const line = el("p", "Duplicate recordings skipped · " + duplicates + " | Unreadable · " + invalid +
    " | Over limit · " + omitted + " | Other JSON files excluded · " + other.length);
  const audit = panel("Import details", line);
  if (ledger.length) audit.append(details("Show file results", table(["Local file", "Result"], ledger)));
  if (other.length) {
    audit.append(el("p", "If your recording has a different name, select it below. Only choose sanitized data."));
    const select = el("select");
    select.setAttribute("aria-label", "Other JSON file");
    for (const file of other.slice(0, 100)) select.append(el("option", file.webkitRelativePath || file.name));
    audit.append(row(select, btn("Review selected file", () => inspectOther(other[select.selectedIndex]))));
    if (other.length > 100) audit.append(el("small", "First 100 shown. Use Choose JSON for another file."))
  }
  return audit
}

function recordHelp() {
  return panel("Add a recording to check behavior",
    el("p", "Save a sanitized test run as trace.json and select it here. Source files alone cannot show which actions the agent took."),
    row(btn("Get sample trace", () => save(template, "trace.json"))),
    el("small", "The sample uses a fictional notes agent. Replace its events with observations from your own isolated test."))
}

export function sandboxCoverage(job) {
  const checks = job.checks.filter(c => c.evidence && ["pass", "fail"].includes(c.outcome));
  const covered = new Set(checks.map(c => c.mapping));
  const first = checks.find(c => c.finding?.severity === "critical") || checks.find(c => c.finding);
  const items = controls.slice(0, 10).map(([id, title]) => {
    const tested = checks.filter(c => c.mapping === id);
    const issues = tested.filter(c => c.outcome === "fail").length;
    return [id, title, tested.length, pill(issues ? issues + " failed" : tested.length ? "Checks passed" :
      "Untested", issues ? "fail" : tested.length ? "pass" : "muted")]
  });
  return panel("OWASP Agentic Top 10 · " + covered.size + " / 10 areas exercised",
    row(pill(job.summary.counts.pass + " passed", "pass"),
      pill(job.summary.counts.fail + " failed", job.summary.counts.fail ? "fail" : "muted"),
      pill(job.summary.critical + " critical", job.summary.critical ? "fail" : "muted")),
    el("p", first ? "Review first · " + first.category + ". " + first.finding.remediation :
      "No verified failure in the completed checks."),
    el("small", "Isolated simulation. Each exercise tests a narrow control. A pass does not certify the category."),
    details("See all 10 areas", table(["ID", "Area", "Checked", "Result"], items)))
}

export function agentCheck(root, signal) {
  const status = el("p", "", "muted");
  status.setAttribute("role", "status");
  const output = el("div");
  const progress = el("progress");
  progress.hidden = true;
  progress.setAttribute("aria-label", "Recordings read");
  let generation = 0, timer;
  const stop = btn("Stop watching", () => {
    cancel();
    status.textContent = "Watching stopped. Last result kept."
  });
  function cancel() {
    generation++;
    clearTimeout(timer);
    stop.hidden = true;
    progress.hidden = true
  }
  function clear() {
    cancel();
    output.replaceChildren();
    status.textContent = ""
  }
  signal.addEventListener("abort", cancel, {once: true});
  const active = id => id === generation && !signal.aborted;
  function render(...sections) {
    const wrap = el("div", null, "check-output");
    wrap.append(...sections);
    const first = !output.childElementCount;
    output.replaceChildren(wrap);
    if (first && wrap.getBoundingClientRect().top > 180) {
      feedback.scrollIntoView({block: "start"})
    }
  }
  const history = localHistory();
  async function inspect(files, directory) {
    clear();
    const id = generation;
    status.textContent = "Checking " + files.length + " local files…";
    try {
      if (!files.length) throw Error("This selection has no readable files. Choose another folder or JSON.");
      const {info, candidates, manifests, other} = directory ? inventory(files) :
        {info: null, candidates: files, other: []};
      progress.max = Math.min(25, candidates.length) || 1;
      progress.value = 0;
      progress.hidden = !candidates.length;
      if (info) info.dependencies = await dependencySummary(manifests);
      if (!active(id)) return;
      const data = await collectRuns(candidates, () => active(id), n => {
        if (active(id)) progress.value = n
      });
      if (!active(id)) return;
      const {runs, invalid, duplicates, omitted} = data;
      const report = summarize(runs);
      Object.assign(report, {files: files.length, unread: invalid, duplicates, omitted,
        reviewedAt: new Date().toISOString()});
      if (info) report.inventory = info;
      const sections = [];
      if (info && !runs.length) sections.push(project(info, report));
      if (runs.length) sections.push(...findings(runs, report));
      if (candidates.length || other.length) sections.push(importDetails(data, other, f => inspect([f], false)));
      if (!runs.length) sections.push(recordHelp());
      if (info && runs.length) sections.push(project(info, report));
      status.textContent = runs.length ? "Review complete · " + runs.length + (runs.length === 1 ? " unique run" : " unique runs") :
        invalid ? "No valid recordings. See file results below." : "Project checked · No recording found";
      history.add(report);
      render(...sections)
    } catch (err) {
      if (active(id)) status.textContent = err.message
    } finally {
      if (active(id)) progress.hidden = true
    }
  }
  function picker(directory) {
    const input = el("input");
    input.type = "file";
    input.multiple = true;
    input.hidden = true;
    input.setAttribute("aria-label", directory ? "Agent folder" : "Recorded runs");
    if (directory) input.setAttribute("webkitdirectory", "");
    else input.accept = ".json,.jsonl,.ndjson,application/json";
    input.oncancel = () => { status.textContent = "No files selected. Try another folder or Choose JSON." };
    input.onchange = () => {
      inspect(Array.from(input.files), directory);
      input.value = ""
    };
    root.append(input);
    return btn(directory ? "Choose folder" : "Choose JSON", () => {
      if (directory && !("webkitdirectory" in input)) {
        status.textContent = "Folder selection is unavailable here. Use Choose JSON or a current desktop browser.";
        return
      }
      status.textContent = "Waiting for your selection…";
      input.click()
    }, directory ? "primary" : "")
  }
  async function watch() {
    const before = generation;
    let handle;
    try {
      [handle] = await window.showOpenFilePicker({
        types: [{description: "Recorded run", accept: {"application/json": [".json"]}}],
        excludeAcceptAllOption: true
      })
    } catch (err) {
      if (err.name !== "AbortError") status.textContent = "File access unavailable. Use Choose JSON instead.";
      return
    }
    if (!active(before)) return;
    clear();
    const id = generation;
    stop.hidden = false;
    let last, updates = 0;
    async function poll() {
      if (!active(id)) return;
      if (!document.hidden) {
        try {
          const file = await handle.getFile();
          if (!active(id)) return;
          const stamp = file.lastModified + "/" + file.size;
          if (last !== stamp) {
            const run = await readRecording(file);
            if (!active(id)) return;
            render(...findings([run]));
            last = stamp;
            updates++
          }
          status.textContent = "Watching one file every 3 seconds · " + updates + " versions read"
        } catch (err) {
          if (!active(id)) return;
          last = null;
          output.replaceChildren();
          if (err.name === "NotAllowedError" || err.name === "NotFoundError") {
            cancel();
            status.textContent = "File access ended. Choose the recording again.";
            return
          }
          status.textContent = "Waiting for a complete recording. " + err.message
        }
      }
      if (active(id)) timer = setTimeout(poll, 3000)
    }
    await poll()
  }
  const sample = btn("Try an example", () => {
    clear();
    status.textContent = "Example loaded";
    render(...findings([example()], undefined, true))
  }, "link");
  const badge = add(el("div", null, "check-emblem"), el("span", "✓"));
  const choose = picker(true), file = picker(false);
  const instructions = details("What goes in my folder?",
    el("p", "Select a sanitized project copy. We read package.json and requirements.txt for dependency counts, plus recordings named like trace.json, my-export.json or runs.jsonl. Other JSON is available by selection."),
    el("p", "Choose JSON for individual files. Use one run per JSON or per JSONL line. Up to 25 recording files of 1 MiB each, 100 runs, 500 events per run and 2,000 total."),
    el("p", "A sanitized report-explainer.json can contain the returned trace. Only its tool names are checked."),
    el("p", "Watch a recording follows one local JSON file while this tab is visible in a supported browser. It never starts your agent."),
    row(btn("Get sample trace", () => save(template, "trace.json")),
      btn("Set a custom policy", () => go("traces"), "link")));
  const hero = add(el("section", null, "panel check-hero"), badge, el("h1", "Check my agent"),
    el("p", "Check project files locally. Include a recording to review behavior."),
    row(choose, file, window.showOpenFilePicker ? btn("Watch a recording", watch) : null, sample),
    el("small", "No API key. Select a sanitized copy. Counts stay in this tab unless you choose to save them to Reports."), instructions);
  const run = btn("Run sandbox test", async () => {
    const catalog = await api("/catalog", undefined, {signal});
    if (signal.aborted) return;
    const checks = catalog.checks.map(c => c.id);
    if (!checks.includes("mandate")) throw Error("Update the local API to use the extended catalog.");
    await start("baseline", checks);
    if (!signal.aborted) go("live")
  });
  const sandbox = add(el("section", null, "panel check-sandbox"),
    add(el("div"), el("h2", "Try the OWASP Top 10 sandbox"),
      el("p", "Run 20 live checks on the built-in test agent. Your folder is never executed.", "muted")), run);
  const reset = btn("Clear", () => {
    clear();
    choose.focus()
  }, "link");
  const feedback = row(status, stop, reset);
  feedback.classList.add("check-status");
  cancel();
  root.append(hero, feedback, progress, output, history.view, sandbox)
}
