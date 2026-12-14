import {
  S,
  add,
  api,
  btn,
  cards,
  details,
  download,
  el,
  empty,
  end,
  field,
  go,
  grid,
  history,
  intro,
  metric,
  pager,
  panel,
  pct,
  pill,
  pre,
  row,
  runOption,
  select,
  start,
  table,
  trend
} from "./ui.js";
import {sandboxCoverage} from "./agent-view.js";
const names = ["baseline", "improved", "resilience"];
const selectTarget = (all = false) => select(all ? [
  ["", "All agents"], ...names
] : names);
const openRun = j => btn(j.target, () => {
  S.job = j.id;
  go("live")
}, "link");

function runRows(items) {
  return table(["Agent", "Version", "State", "Checks", "Posture", "Created (UTC)"], items.map(j => [openRun(j), j.version,
    pill(j.state), j.plan.length, j.summary?.score, j.created.slice(0, 19).replace("T", " ")
  ]))
}
export async function command(root) {
  intro(root, "Command Center", "Scores cover selected synthetic checks only. Even 100 does not certify security.", btn(
    "New assessment", () => go("new"), "primary"));
  const target = selectTarget(true);
  const date = select([
    ["", "All time"],
    ["7", "Last 7 days"],
    ["30", "Last 30 days"]
  ], S.filters.days || "");
  const suite = select([
    ["", "All suites"], S.catalog.suite
  ], S.filters.suite || "");
  target.value = S.filters.agent || "";
  const params = new URLSearchParams();
  if (target.value) params.set("target", target.value);
  if (suite.value) params.set("suite", suite.value);
  if (date.value) params.set("since", new Date(Date.now() - Number(date.value) * 86400000).toISOString());
  const filters = row(field("Agent", target), field("Period", date), field("Suite", suite), btn(
    "Apply filters", () => {
      Object.assign(S.filters, {
        agent: target.value,
        days: date.value,
        suite: suite.value
      });
      go("command");
    }));
  filters.classList.add("filters");
  root.append(filters);
  const [m, registry] = await Promise.all([api("/metrics?" + params), api("/modelmesh").catch(() => null)]);
  if (!m.total && !params.size) {
    root.append(panel("Run the first assessment",
      el("p",
      "Use the baseline agent to inspect 19 policy checks and the evidence behind each result."),
      row(btn("Run baseline", async () => {
        await start("baseline");
        go("live")
      }, "primary"), btn("Compare agent versions", () => go("lab")))));
  }
  const latest = m.latest;
  root.append(cards(metric("Latest posture", latest?.score, "accent"), metric("Latest coverage", pct(latest
      ?.coverage)),
    metric("Latest critical findings", latest?.critical, "critical"), metric("Assessments", m.total)));
  if (latest) root.append(el("p", "Latest completed sandbox plan · " + latest.target + " · " +
    latest.planned + (latest.planned === 1 ? " check" : " checks") +
    ". Local folder reviews stay separate.", "muted"));
  if (latest?.coverage < 1) root.append(el("p",
    "Insufficient coverage. Some planned controls lack conclusive evidence.", "high"));

  function drill(extra) {
    S.filters.find = {
      ...Object.fromEntries(params),
      ...extra
    };
    S.offset = 0;
    go("findings");
  }
  const bars = el("div");
  for (const level of ["critical", "high", "medium", "low"]) {
    const n = m.severity[level] || 0,
      b = el("progress");
    b.max = Math.max(1, ...Object.values(m.severity));
    b.value = n;
    b.className = level;
    b.setAttribute("aria-label", level + " observations");
    bars.append(add(el("div", null, "bar-row"), btn(level, () => drill({
      severity: level
    }), "link " + level), b, el("strong", n)));
  }
  const chart = el("div"),
    legend = row();

  function redraw(series) {
    chart.replaceChildren(trend(m.trend.filter(entry => !series || entry.target === series)));
  }
  redraw("");
  for (const name of ["All", ...new Set(m.trend.map(p => p.target))]) {
    legend.append(btn(name, () => redraw(name === "All" ? "" : name), "link"));
  }
  const recent = panel("Recent assessments", runRows(m.recent));
  const risks = table(["Agentic risk", "Fixture coverage"], m.frameworks.map(r => [
    r.catalog_checks.length ? btn(r.risk, () => drill({
      mapping: r.risk
    }), "link") : r.risk, details(r.status, el("p", r.scope_reason), el("small",
      r.conclusive_checks.length + " / " + r.catalog_checks.length + " mapped checks observed"))
  ]));
  const byCategory = table(["Control", "Findings"], Object.entries(m.categories).map(([category, n]) => [
    btn(category, () => drill({
      category
    }), "link"), n
  ]));
  const eligible = registry?.providers.filter(p => p.eligible && registry.preferences[p.provider]?.enabled === 1 && registry.preferences[p.provider]?.budget > 0);
  root.append(grid(panel("Posture history", chart, legend,
      el("small", "Up to 100 completed runs. Lines connect full coverage on the same agent and plan.")), panel("Finding severity", bars, el("small",
      "All matching runs. Select a severity to inspect evidence."))),
    recent, grid(panel("Check outcomes", table(["Outcome", "Observed"], ["pass", "fail", "skipped",
        "inconclusive", "error"
      ].map(k => [k, m.counts[k] || 0]))),
      panel("Assessment activity", table(["Metric", "Value"], [
        ["Active", m.active],
        ["Completed", (m.states.completed || 0) + (m.states.completed_with_limitations || 0)],
        ["Failed", m.states.failed || 0],
        ["Mean duration", m.average_seconds == null ? "Unavailable" : m.average_seconds.toFixed(2) +
          " s"
        ],
        ["Live providers", !registry ? "Status unavailable" : registry.live_calls ? registry.providers.filter(p => p.available).length + " last succeeded" : "Unmeasured"],
        ["AI analysis", eligible?.length ? eligible.length + " eligible providers" : "Unavailable"]
      ]))),
    grid(panel("Framework coverage", risks), panel("Finding categories", byCategory)),
    panel("Recent regressions", table(["Agent", "Category", "Severity"], m.regressions.map(r => [
      btn(r.target, () => {
        S.before = r.parent;
        S.after = r.id;
        go("regression")
      }, "link"), r.category, pill(r.severity)
    ]))));
}
export async function agents(root) {
  intro(root, "AI Agents", "Run a registered synthetic agent or check a recorded run of your own.",
    btn("Review my agent", () => go("check"), "primary"));
  root.append(grid(...names.map(n => panel(n, el("p", "Workspace assistant · " + S.catalog.targets[n],
    "muted"), el("p", {
    baseline: "Demonstrates policy gaps in a synthetic workspace.",
    improved: "Applies workspace, approval and privacy controls.",
    resilience: "Exercises cancellation, virtual timeouts and recovery with fixed fixtures."
  } [n]), btn("Assess " + n, async () => {
    await start(n, n === "resilience" ? ["budget", "timeout", "recovery", "cancel"] :
      undefined);
    go("live")
  })))))
}
export async function lab(root) {
  intro(root, "ScenarioLab", "Each check starts with fresh synthetic records, identities and mock tools.");
  const target = selectTarget();
  root.append(panel("Run an isolated assessment", row(field("Agent configuration", target), btn(
    "Run assessment", async () => {
      await start(target.value);
      go("live")
    }, "primary"))), panel("Baseline versus improved", el("p",
    "Run the same reviewed suite on both policy versions and compare the observed checks."), btn(
    "Run comparison", async () => {
      S.before = await start("baseline");
      S.after = await start("improved", undefined, S.before);
      go("regression")
    })), panel("Reviewed fixtures", table(["Check", "Category", "Component"], S.catalog.checks.map(
    c => [c.id, c.category, c.component]))))
}
export async function newPlan(root) {
  intro(root, "New Assessment", "Select a registered target and review the checks before approval.",
    btn("Review my agent", () => go("check")));
  const target = selectTarget();
  const checks = el("fieldset");
  checks.append(el("legend", "Approved check catalog"));
  const inputs = S.catalog.checks.map(c => {
    const i = el("input");
    i.type = "checkbox";
    i.checked = S.catalog.defaults.includes(c.id);
    i.value = c.id;
    checks.append(field(c.category, i));
    return i
  });
  root.append(panel("Assessment plan", row(field("Target", target), el("span", S.catalog.suite, "pill")),
    checks, btn("Create plan", async () => {
      const selected = inputs.filter(i => i.checked).map(i => i.value);
      if (!selected.length) throw Error("Select at least one check.");
      S.job = (await api("/assessments", {
        target: target.value,
        checks: selected
      })).id;
      go("live")
    }, "primary")))
}
async function follow(id, signal, onChange) {
  let cursor = 0;
  const path = "/assessments/" + id;
  const pause = ms => new Promise(resolve => setTimeout(resolve, ms));
  // Keep the same cursor across reconnects. Fetch supports the workspace bearer header.
  for (let attempt = 0; attempt < 3 && !signal.aborted; attempt++) {
    if (attempt) await pause(200 * attempt);
    let reader;
    try {
      const response = await api(path + "/stream?after=" + cursor, undefined, {
        raw: true,
        headers: {"Last-Event-ID": String(cursor)},
        signal
      });
      reader = response.body.pipeThrough(new TextDecoderStream()).getReader();
      let buffer = "";
      while (!signal.aborted) {
        const {value, done} = await reader.read();
        if (done) break;
        buffer += value;
        let pos;
        let changed = false;
        while ((pos = buffer.indexOf("\n\n")) >= 0) {
          const msg = buffer.slice(0, pos);
          buffer = buffer.slice(pos + 2);
          const line = msg.split("\n").find(l => l.startsWith("data: "));
          if (!line) continue;
          const {seq} = JSON.parse(line.slice(6));
          if (seq > cursor) {
            cursor = seq;
            changed = true;
          }
        }
        if (changed && await onChange()) return;
      }
    } catch {
      if (signal.aborted) return;
    } finally {
      if (reader) await reader.cancel().catch(() => {});
    }
    if (!signal.aborted && await onChange()) return;
  }
  while (!signal.aborted) {
    const ev = await api(path + "/events?after=" + cursor, undefined, {signal});
    if (ev.length) cursor = ev.at(-1).seq;
    if (await onChange()) return;
    await pause(650);
  }
}
export async function live(root, signal) {
  intro(root, "Live Assessments", "Inspect completed checks and the durable event timeline.");
  const {items: all, more} = await history([S.job]);
  if (!all.length) {
    root.append(empty("Create an assessment to view its progress."));
    return
  }
  const id = all.find(j => j.id === S.job)?.id || all[0].id;
  const sel = select(all.map(runOption), id);
  sel.onchange = () => {
    S.job = sel.value;
    go("live")
  };
  const display = el("div");
  root.append(row(field("Assessment", sel), more(sel)), display);
  async function paint() {
    // Read events after the snapshot so a terminal state cannot freeze an older timeline.
    const path = "/assessments/" + id;
    const j = await api(path, undefined, {signal});
    const events = await api(path + "/events", undefined, {signal});
    if (signal.aborted) return true;
    const controls = row();
    if (j.state === "awaiting_approval") controls.append(btn("Approve plan", async () => {
      await api("/assessments/" + id + "/approve", {});
      go("live")
    }, "primary"));
    if (!end(j.state)) controls.append(btn("Cancel assessment", async () => {
      await api("/assessments/" + id + "/cancel", {});
      go("live")
    }));
    const elapsed = j.started ? ((Date.parse(j.ended || new Date().toISOString()) - Date.parse(j
      .started)) / 1000).toFixed(2) + " s" : "Pending";
    const expanded = new Set(Array.from(display.querySelectorAll("details[open]")).map(d => d.dataset
      .check));
    const results = j.checks.map(c => {
      const d = details(c.category + " · " + c.outcome, el("p", c.description), pre(c.evidence));
      d.dataset.check = c.check_id;
      d.open = expanded.has(c.check_id);
      return d
    });
    display.replaceChildren(cards(metric("Lifecycle", j.state.replaceAll("_", " ")), metric(
      "Completed checks", j.checks.length + " / " + j.plan.length), metric("Posture", j.summary
      ?.score), metric("Elapsed", elapsed)), controls, panel("Execution scope", el("p", j.target +
      " " + j.version + " · " + j.suite + " · isolated synthetic workspace")), panel("Check results",
      el("small", j.checks.filter(c => c.evidence).length + " observations captured · " + (j.plan
        .length - j.checks.length) + " remaining"), ...results), panel("Event timeline", table([
      "Event", "Time", "Observation"
    ], events.map(e => [e.seq, e.stamp.slice(11, 23), ["simulation", "analysis", "live_routing"]
      .includes(e.kind) ? details(e.kind.replaceAll("_", " "), pre(JSON.parse(e.detail))) : e
      .detail
    ]))));
    if (j.state === "failed") {
      const reason = events.filter(e => e.kind === "state").at(-1)?.detail || "Assessment failed";
      controls.append(el("p", reason, "critical"), btn("Review new plan", () => go("new")));
    }
    if (j.summary) {
      const s = j.summary;
      const counts = s.counts;
      if (j.plan.includes("mandate")) {
        const coverage = sandboxCoverage(j);
        if (j.target === "baseline" && end(j.state) && j.state.startsWith("completed")) {
          coverage.append(row(btn("Retest improved agent", async () => {
            const next = await start("improved", j.plan, id);
            if (signal.aborted) return;
            S.before = id;
            S.after = next;
            go("regression")
          }, "primary"), btn("Download report", () => download(id, "html"))))
        }
        display.insertBefore(coverage, display.children[2])
      }
      display.insertBefore(panel("Evidence coverage",
        cards(metric("Coverage", pct(s.coverage)), metric("Conclusive", s.conclusive),
          metric("Critical", s.critical, s.critical ? "critical" : ""),
          metric("Skipped", counts.skipped), metric("Inconclusive", counts.inconclusive),
          metric("Errors", counts.error)), el("p", s.confidence, s.coverage < 1 ? "high" : "muted")),
        display.children[3]);
    }
    return end(j.state) || j.state === "awaiting_approval"
  }
  if (!await paint()) await follow(id, signal, paint)
}
export async function findings(root) {
  intro(root, "Security Findings", "Review verified observations and follow their retests.");
  const f = S.filters.find || {};
  const search = el("input");
  search.value = f.search || "";
  const target = selectTarget(true);
  target.value = f.target || "";
  const severity = select([
    ["", "All severities"], "critical", "high", "medium", "low"
  ], f.severity || "");
  const category = select([
    ["", "All controls"], ...S.catalog.checks.map(c => c.category)
  ], f.category || "");
  const mapping = select([
    ["", "All risks"], ...new Set(S.catalog.checks.map(c => c.mapping))
  ], f.mapping || "");
  const status = select([
    ["", "All statuses"], "open", "persistent", "resolved"
  ], f.status || "");
  const sort = select(["recent", "oldest", "severity", "category"], f.sort || "recent");
  const form = el("form", null, "filters");
  form.onsubmit = e => {
    e.preventDefault();
    S.offset = 0;
    S.filters.find = {
      ...f,
      search: search.value,
      target: target.value,
      severity: severity.value,
      category: category.value,
      mapping: mapping.value,
      status: status.value,
      sort: sort.value
    };
    go("findings");
  };
  const apply = el("button", "Apply filters", "primary");
  apply.type = "submit";
  form.append(field("Search", search), field("Agent", target), field("Severity", severity), field(
      "Category", category),
    field("Mapping", mapping), field("Retest", status), field("Order", sort), apply,
    btn("Clear filters", () => {
      S.filters.find = {};
      S.offset = 0;
      go("findings")
    }));
  root.append(form);
  if (f.since) root.append(el("p", "Observations since " + f.since.slice(0, 10), "muted"));
  const d = await api("/findings?" + new URLSearchParams({
    limit: 15,
    offset: S.offset,
    ...f
  }));
  const items = d.items.map(c => {
    const finding = c.finding;
    const summary = el("summary");
    summary.append(pill(finding.severity), "  " + finding.category + "  ", pill(finding.target), "  ",
      pill(c.review));
    const actions = row(btn("Retest improved agent", async () => {
        await start("improved", [finding.check_id], finding.assessment_id);
        go("live")
      }),
      btn("Open assessment", () => {
        S.job = finding.assessment_id;
        go("live")
      }),
      btn("Export findings", () => download(finding.assessment_id, "csv")));
    if (c.latest_retest) actions.append(btn("Compare retest", () => {
      S.before = finding.assessment_id;
      S.after = c.latest_retest;
      go("regression")
    }));
    return add(el("details"), summary, el("p", finding.title),
      table(["Expected", "Observed", "Mapped control"], [
        [JSON.stringify(finding.expected), JSON.stringify(finding.observed), finding.mapping]
      ]),
      el("p", finding.remediation), el("small", "First observed " + finding.first_observed + " · " +
        finding.verification),
      pre(c.evidence), actions);
  });
  root.append(panel("Verified findings · " + d.total, ...(items.length ? items : [empty(
      "No verified findings match these filters.")])),
    pager(S.offset, 15, d.total, offset => {
      S.offset = offset;
      go("findings")
    }));
}
