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
  svg,
  table
} from "./ui.js";
export async function regression(root, signal) {
  intro(root, "RegressionLab", "Compare conclusive observations across compatible check versions.");
  const {items: all, more} = await history([S.before, S.after]);
  if (all.length < 2) {
    root.append(empty("Run two assessments to compare results."), btn("Open ScenarioLab", () => go("lab")));
    return
  }
  const a = select(all.map(runOption), S.before || all[1].id),
    b = select(all.map(runOption), S.after || all[0].id);
  root.append(row(field("Baseline", a), field("Current", b), more(a, b), btn("Compare", () => {
    S.before = a.value;
    S.after = b.value;
    go("regression")
  })));
  if (a.value === b.value) {
    root.append(empty("Select two different assessments."));
    return
  }
  const display = el("div");
  root.append(display);
  while (!signal.aborted) {
    const d = await api("/compare?" + new URLSearchParams({
      before: a.value,
      after: b.value
    }));
    function scoreBar(label, score) {
      const line = el("div", null, "bar-row");
      const value = el("progress");
      value.max = 100;
      value.setAttribute("aria-label", label + " posture");
      if (score == null) return add(line, el("span", label), el("span", "Unavailable"));
      value.value = score;
      return add(line, el("span", label), value, el("strong", score));
    }
    const explain = side => {
      S.job = side;
      go("live");
    };
    const delta = d.score_delta;
    const message = !d.suite_compatible ? "The suites differ. Check results are shown for context." :
      delta == null ? "A score change requires two complete, comparable sets of observations." :
      "Comparable observations across the two plans.";
    const matrix = d.matrix.map(r => [
      r.check_id, r.before, r.after, r.severity_changed ?
        r.before_severity + " → " + r.after_severity : r.after_severity || r.before_severity,
      pill(r.status, r.status === "resolved" ? "pass" : ["new", "reopened"].includes(r.status) ? "critical" : ""),
      r.observations ? details("Evidence", pre(r.observations)) : "Unavailable"
    ]);
    display.replaceChildren(
      cards(metric("Baseline score", d.before?.score), metric("Current score", d.after?.score, "accent"),
        metric("Score change", delta == null ? "Unavailable" : (delta > 0 ? "+" : "") + delta),
        metric("Baseline coverage", pct(d.before?.coverage)), metric("Current coverage", pct(d.after?.coverage)),
        metric("Resolved", d.matrix.filter(r => r.status === "resolved").length)),
      panel("Posture comparison", scoreBar("Baseline", d.before?.score), scoreBar("Current", d.after?.score),
        el("small", message), row(btn("Inspect baseline", () => explain(d.before_id), "link"),
          btn("Inspect current", () => explain(d.after_id), "link"))),
      panel("Regression matrix", table(["Check", "Baseline", "Current", "Severity", "Change", "Observations"], matrix)));
    if (end(d.before_state) && end(d.after_state)) return;
    if (d.before_state === "awaiting_approval" || d.after_state === "awaiting_approval") {
      display.prepend(empty("Approve both plans in Live Assessments to compare results."));
      return;
    }
    await new Promise(r => setTimeout(r, 400))
  }
}
export async function graph(root) {
  intro(root, "TrustGraph", "Inspect declared fixture components and independently observed checks.");
  const {items: all, more} = await history([S.filters.graph]);
  const selected = select([
    ["", "Declared architecture"], ...all.map(runOption)
  ], S.filters.graph || "");
  selected.onchange = () => {
    S.filters.graph = selected.value;
    go("graph")
  };
  const [j, registry, routes] = await Promise.all([
    selected.value ? api("/assessments/" + selected.value) : null,
    api("/modelmesh"),
    selected.value ? api("/modelmesh/" + selected.value + "/history") : null
  ]);
  const components = [...new Set(S.catalog.checks.map(c => c.component))];
  const chart = svg("svg", {
    class: "graph",
    viewBox: "-140 0 1015 320",
    role: "group",
    "aria-label": "Synthetic workspace components"
  });
  const layer = svg("g");
  chart.append(layer);
  const bound = svg("rect", {
    class: "boundary",
    x: 10,
    y: 8,
    width: 720,
    height: 300,
    rx: 15
  });
  layer.append(bound);
  const center = [360, 155];
  const info = el("div");
  const points = components.map((c, i) => c === "agent" ? center : [360 + 260 * Math.cos(i * 2 * Math.PI /
    components.length), 155 + 105 * Math.sin(i * 2 * Math.PI / components.length)]);

  function inspect(c) {
    const checks = S.catalog.checks.filter(k => k.component === c);
    info.replaceChildren(el("h3", c), table(["Declared exercise", "Policy", "Observed outcome", "Evidence"], checks.map(k => {
      const result = j?.checks.find(r => r.check_id === k.id);
      return [k.description, k.remediation, result?.outcome || "Unobserved",
        result?.evidence ? details("Observation", pre(result.evidence)) : "Unavailable"];
    })))
  }
  components.forEach((c, i) => {
    if (c === "agent") return;
    const observed = j?.checks.some(k => k.evidence?.component === c);
    layer.append(svg("line", {
      x1: center[0],
      y1: center[1],
      x2: points[i][0],
      y2: points[i][1],
      class: observed ? "observed" : ""
    }))
  });
  components.forEach((c, i) => {
    const [x, y] = points[i];
    const n = svg("g", {
      tabindex: 0,
      role: "button",
      "aria-label": "Inspect " + c,
      class: ["critical", "high", "medium", "low"].find(level =>
        j?.checks.some(k => k.finding?.component === c && k.severity === level)) || ""
    });
    n.append(svg("rect", {
      x: x - 44,
      y: y - 14,
      width: 88,
      height: 28,
      rx: 7
    }));
    const txt = svg("text", {
      x,
      y: y + 4,
      "text-anchor": "middle"
    });
    const nFindings = j?.checks.filter(k => k.finding?.component === c).length || 0;
    txt.textContent = c + (nFindings ? " (" + nFindings + ")" : "");
    n.append(txt);
    n.onclick = () => inspect(c);
    n.onkeydown = e => {
      if (e.key === "Enter" || e.key === " ") {
        e.preventDefault();
        inspect(c)
      }
    };
    layer.append(n)
  });
  const nodes = [
    ["Dashboard", -72, 69, "The browser submits catalog choices and displays results. It holds a workspace token in memory."],
    ["API", -72, 155, "The API validates the plan and applies tenant authorization before reads and writes."],
    ["Worker", -72, 241, "A leased worker runs fixed checks inside a fresh fixture. The dashboard cannot submit executable code."],
    ["Evidence", 807, 69, "The harness binds observations to the versioned target and check. The score uses conclusive results."],
    ["ModelMesh", 807, 155, "Analysis is optional. Only the verified finding fields enter an interpretation. Simulations use local transports."],
    ["Adapters", 807, 241, "The registry declares the available adapter contracts. A simulation records local replies. Only live attempts indicate outbound inference."]
  ];
  const auxiliary = new Map(nodes.map(([name, x, y, description]) => [name, {x, y, description}]));
  const outline = svg("g", {class: "outside"});
  layer.insertBefore(outline, layer.firstChild);
  const chain = (points, observed = false) => {
    outline.append(svg("polyline", {points, class: observed ? "observed" : ""}));
  };
  chain("-72,69 -72,241");
  chain("-22,241 38,241 38,155 360,155");
  chain("360,155 688,155 688,69 807,69", j?.checks.some(r => r.evidence));
  chain("807,69 807,155", routes?.records > 0);
  chain("807,155 807,241", routes?.providers.some(p => p.live > 0));
  const inspection = name => {
    const node = auxiliary.get(name);
    info.replaceChildren(el("h3", name), el("p", node.description));
    if (["Adapters", "ModelMesh"].includes(name)) {
      info.append(el("small", routes?.window || "Select a run to inspect recorded routing attempts."),
        table(["Declared adapter", "Simulated attempts", "Live attempts"],
          registry.providers.map(p => {
            const saved = routes?.providers.find(r => r.name === p.provider);
            return [p.provider, routes ? saved?.simulated || 0 : "Unobserved", routes ? saved?.live || 0 : "Unobserved"];
          })));
    }
    if (name === "Evidence" && j) {
      info.append(el("small", j.checks.filter(r => r.evidence).length + " recorded observations · " +
        (j.report_digest ? "Snapshot integrity checked" : "No stored snapshot digest")));
    }
  };
  for (const [name, {x, y}] of auxiliary) {
    const n = svg("g", {role: "button", tabindex: 0, "aria-label": "Inspect " + name, class: "service"});
    const txt = svg("text", {x, y: y + 4, "text-anchor": "middle"});
    txt.textContent = name;
    n.append(svg("rect", {x: x - 51, y: y - 15, width: 102, height: 30, rx: 7}), txt);
    n.onclick = () => inspection(name);
    n.onkeydown = e => {
      if (e.key === "Enter" || e.key === " ") {
        e.preventDefault();
        inspection(name);
      }
    };
    layer.append(n);
  }
  let z = 1,
    x = 0,
    y = 0,
    drag = null;

  function move() {
    layer.setAttribute("transform", "translate(" + x + " " + y + ") scale(" + z + ")")
  }
  chart.onpointerdown = e => {
    if (e.target === chart || e.target === bound) {
      drag = [e.clientX, e.clientY];
      chart.setPointerCapture(e.pointerId)
    }
  };
  chart.onpointermove = e => {
    if (!drag) return;
    const f = 1 / chart.getScreenCTM().a;
    x += (e.clientX - drag[0]) * f;
    y += (e.clientY - drag[1]) * f;
    drag = [e.clientX, e.clientY];
    move()
  };
  chart.onpointerup = () => drag = null;
  inspect("agent");
  root.append(row(field("Assessment", selected), more(selected), btn("Zoom in", () => {
    z = Math.min(2, z + .15);
    move()
  }), btn("Zoom out", () => {
    z = Math.max(.5, z - .15);
    move()
  }), btn("Reset view", () => {
    z = 1;
    x = y = 0;
    move()
  }), btn("Toggle boundary", () => {
    bound.toggleAttribute("hidden");
    bound.setAttribute("visibility", bound.hasAttribute("hidden") ? "hidden" : "visible")
  })), panel("Workspace boundary", chart, el("small",
    "Dashed boundary · synthetic workspace. Slate edges are declared. Green marks observation or routing records. Adapter traffic is green only for live attempts. Red, orange and yellow outlines mark critical, high and medium findings."
    )), panel("Component permissions", info))
}

function distribution(title, values, units = "") {
  const rows = values.filter(([, n]) => Number.isFinite(n));
  if (!rows.length) return panel(title, empty("No measurements in this window."));
  const max = Math.max(0.001, ...rows.map(([, n]) => n));
  return panel(title, ...rows.map(([name, n]) => {
    const bar = el("progress");
    bar.max = max;
    bar.value = n;
    bar.setAttribute("aria-label", name + " " + title);
    const label = n + units;
    bar.setAttribute("aria-valuetext", label);
    return add(el("div", null, "bar-row distribution"), el("span", name.replaceAll("_", " ")),
      bar, el("strong", label));
  }));
}

function routingSummary(data) {
  const value = ms => ms == null ? "Unavailable" : ms.toFixed(2) + " ms";
  const source = data.source === "live" ? "Live" : "Simulated";
  const attempts = data.providers.map(p => [p.name, p.model, p.attempts, p.successes, p.failures,
    value(p.mean_ms), value(p.p50_ms), value(p.p95_ms), p.tokens ?? "Unknown", p.circuit ?? "Unknown"]);
  const health = data.providers.map(p => add(el("article", null, "card"),
    el("h3", p.name), row(pill(p.last_status, p.last_status === "ok" ? "pass" : "high"),
      pill("Circuit " + (p.circuit ?? "unknown"), p.circuit === "open" ? "critical" : "muted")),
    el("small", p.successes + " successful attempts of " + p.attempts)));
  const decisionRows = data.recent.map(e => [e.timestamp.slice(11, 23), e.provider, e.strategy,
    e.reason, e.fallback_reason || "—", e.status]);
  return add(el("div"),
    panel(source + " routing metrics",
      el("small", data.window + " · Percentiles require 20 measured attempts."),
      cards(metric("Requests", data.requests), metric("Attempts", data.attempts),
        metric("Fallbacks", data.fallbacks), metric("Valid responses", data.valid),
        metric("Failed attempts", data.failures)),
      table(["Provider", "Model", "Attempts", "Success", "Failed", "Mean", "P50", "P95", "Tokens", "Circuit"],
        attempts)),
    ...(health.length ? [cards(...health), grid(
      distribution(source + " mean latency", data.providers.map(p => [p.name, p.mean_ms]), " ms"),
      distribution(source + " provider attempts", data.providers.map(p => [p.name, p.attempts])),
      distribution(source + " failure reasons", Object.entries(data.errors))),
      panel(source + " recent decisions", table(["Time UTC", "Provider", "Strategy", "Reason", "Fallback", "Result"],
        decisionRows))] : []));
}

function benchmarkPanel() {
  const output = el("div");
  return panel("Local benchmark", el("p",
    "Run six labeled fixture checks, five mock adapters and four fallback cases. No live model is used."),
    btn("Run mock benchmark", async () => {
      const result = await api("/modelmesh/benchmark", {});
      output.replaceChildren(
        el("h3", "Mock adapter comparison"),
        el("small", result.dataset + " · " + result.timestamp + " · " + result.samples + " samples"),
        cards(metric("Label accuracy", pct(result.deterministic.accuracy)),
          metric("Valid replies", pct(result.mocked_validity_rate)),
          metric("Fallback success", pct(result.mocked_fallback_success_rate))),
        table(["Adapter", "Fixture", "Grounding", "Unsupported", "Remediation match", "Local latency"],
          result.mocked.map(r => [r.provider, r.model, pct(r.grounding), pct(r.unsupported_claim_rate),
            pct(r.remediation_match_rate), r.latency_ms + " ms"])),
        el("p", result.limitations, "muted"), details("Label checks", pre(result.labels)));
    }), output);
}
export async function mesh(root) {
  intro(root, "ModelMesh", "Inspect provider eligibility and exercise fallback on isolated fixtures.");
  const [reg, {items: done, more}] = await Promise.all([api("/modelmesh"), history([], true)]);
  const registry = panel("Provider registry", table(["Provider", "Eligibility", "Credential", "Model",
      "Quota"
    ],
    reg.providers.map(p => [p.provider, p.eligible ? "Eligible" : p.reason, p.configured ?
      "Configured" : "Empty", p.model || "Unselected", p.remaining_quota ?? "Unknown"
    ])));
  const source = select([
    ["simulated", "Simulated"],
    ["live", "Live"]
  ]);
  const metrics = el("div");
  async function refresh() {
    const wanted = source.value;
    const data = await api("/modelmesh/telemetry?source=" + wanted);
    if (source.value === wanted) metrics.replaceChildren(routingSummary(data));
  }
  source.onchange = () => refresh().catch(e => metrics.replaceChildren(empty(e.message)));
  if (done.length) {
    const sel = select(done.map(runOption));
    const fault = select(["healthy", "timeout", "rate_limit", "outage", "invalid", "recovery", "all_down"]);
    const strategy = select(["priority", "latency", "reliability", "capability", "balanced", "manual"]);
    const provider = select(reg.providers.map(p => p.provider));
    const manual = field("Manual provider", provider);
    const showManual = () => { manual.hidden = strategy.value !== "manual" };
    strategy.onchange = showManual;
    showManual();
    const cons = el("input");
    cons.type = "checkbox";
    const reuse = el("input");
    reuse.type = "checkbox";
    cons.onchange = () => {
      if (cons.checked) reuse.checked = false;
      reuse.disabled = cons.checked;
    };
    const output = el("div");
    const options = () => ({
      strategy: strategy.value,
      provider: provider.value,
      consensus: cons.checked
    });

    function render(d) {
      const label = d.source === "live" ? "Live" : "Simulated";
      const events = d.events;
      const message = d.available ? "Analysis available" : d.reason ||
        "Analysis unavailable. Deterministic findings remain available.";
      output.replaceChildren(panel(label + " routing timeline", el("p", message),
          d.prior_findings ? el("p", "Prioritized using " + d.prior_findings + " verified findings from the previous review.") : null,
          table(["Provider", "Model", "Attempt", "Result", "Circuit", "Latency", "Fallback"],
            events.map(e => [e.provider, e.model, e.attempt, pill(e.status, e.status === "ok" ? "pass" :
              "high"), e.circuit, e.latency_ms + " ms", e.fallback_reason || "—"])),
          d.agreement == null ? null : el("p", d.agreement ? "Review order agrees across models." :
            "Models differ in review order.")),
        ...d.analyses.map(a => details(label + " interpretation · " + a.provider, pre(a.interpretation))));
    }
    async function run(kind) {
      const opts = options();
      if (kind === "simulate") opts.fault = fault.value;
      else opts.reuse_review = reuse.checked;
      const job = sel.value;
      const data = await api("/modelmesh/" + job + "/" + kind, opts);
      if (sel.value === job) render(data);
      source.value = data.source;
      await refresh();
    }
    const actions = row(btn("Run simulation", () => run("simulate"), "primary"));
    if (S.catalog.mode === "free_ai") actions.append(field("Reuse previous live review order", reuse), btn("Analyze verified evidence", () => run(
    "analyze")));
    root.append(panel("Controlled resilience simulation",
      row(field("Assessment", sel), more(sel), field("Failure", fault), field("Strategy", strategy), manual, field("Consensus", cons)), actions), output);
    async function saved() {
      const id = sel.value;
      output.replaceChildren();
      const record = await api("/modelmesh/" + id + "/history");
      if (record.latest && sel.value === id) render(record.latest);
    }
    sel.onchange = () => saved().catch(err => output.replaceChildren(empty(err.message)));
    await saved();
  } else root.append(empty("Complete an assessment to run a routing simulation."));
  root.append(field("Telemetry source", source), metrics, registry, benchmarkPanel());
  await refresh();
}
async function savedReviews(root, offset = 0) {
  const data = await api("/reviews?limit=15&offset=" + offset);
  if (offset && offset >= data.total) return savedReviews(root, Math.max(0, offset - 15));
  const rows = data.items.map(entry => {
    const {report, created, id} = entry;
    const run = report.current;
    const review = Object.entries(run.controls);
    const flags = review.reduce((n, [, c]) => n + c.flagged, 0);
    const summary = details("View counts",
      report.inventory ? table(["Project item", "Count"], Object.entries(report.inventory)) : null,
      run.calls ? table(["Control", "Observed", "Flags", "Unknown", "Prior flags"],
        review.map(([key, result]) => [key, result.observed, result.flagged,
          report.kind === "policy" ? result.unknown : "—", report.previous?.controls[key]?.flagged])) : null);
    const remove = btn("Delete", async () => {
      if (!confirm("Delete this saved summary? The original files will remain on your device.")) return;
      await api("/reviews/" + id, undefined, {method: "DELETE"});
      await savedReviews(root, offset)
    });
    const downloadCounts = btn("Download counts", () => {
      const url = URL.createObjectURL(new Blob([JSON.stringify(entry, null, 2)], {type: "application/json"}));
      const link = el("a");
      link.href = url;
      link.download = "cognis-summary-" + id + ".json";
      link.click();
      setTimeout(() => URL.revokeObjectURL(url), 1000)
    });
    return [created.slice(0, 19).replace("T", " "), report.kind + (report.incomplete ? " · partial" : ""),
      run.runs, run.calls, run.calls ? flags : "—", summary, row(downloadCounts, remove)]
  });
  root.replaceChildren(panel("Saved reviews · " + data.backend,
    el("small", "Unverified counts only. Original recordings stay on your device. These reviews do not affect sandbox scores."),
    rows.length ? table(["Saved (UTC)", "Type", "Runs", "Calls", "Flags", "Details", "Actions"], rows) :
      empty("Choose Save counts to Reports after checking your own files."),
    data.total > 15 ? pager(offset, 15, data.total, n => savedReviews(root, n)) : null))
}

export async function reports(root) {
  intro(root, "Reports", "Download assessment evidence and print-ready reports.");
  const summaries = el("div");
  root.append(summaries);
  await savedReviews(summaries).catch(() => summaries.append(empty("Could not load saved review counts.")));
  const offset = S.reportOffset || 0;
  const data = await api("/assessments?finished=true&limit=15&offset=" + offset);
  const rows = data.items.map(j => {
    const actions = row(...["json", "html", "csv"].map(f => btn(f.toUpperCase(), () => download(j.id,
      f))));
    actions.append(btn("Delete", async () => {
      if (!confirm("Permanently delete this assessment, its evidence and events?")) return;
      await api("/assessments/" + j.id, undefined, {
        method: "DELETE"
      });
      if (S.job === j.id) S.job = null;
      if (S.before === j.id || S.after === j.id) {
        S.before = null;
        S.after = null
      }
      if (S.filters.graph === j.id) S.filters.graph = "";
      if (offset && data.items.length === 1) S.reportOffset = offset - 15;
      go("reports");
    }));
    return [j.target, j.created.slice(0, 19).replace("T", " "), pill(j.state), j.summary?.score,
      actions];
  });
  root.append(panel("Assessment exports", table(["Agent", "Created", "State", "Score", "Formats"], rows)),
    pager(offset, 15, data.total, n => {
      S.reportOffset = n;
      go("reports")
    }),
    el("p", S.catalog.retention_days ?
      "Finished assessments and saved reviews expire after " + S.catalog.retention_days + " days." :
      "Saved assessments and review counts stay in this workspace until deleted.", "muted"));
}
export async function settings(root) {
  intro(root, "Settings", "Workspace authentication, appearance and inference eligibility.");
  const input = el("input");
  input.type = "password";
  input.autocomplete = "off";
  root.append(panel("Workspace access", row(field("Bearer token", input), btn("Use token", () => {
    if (S.token !== input.value) {
      try { sessionStorage.removeItem("cognis.local-totals.v1") } catch { /* Storage disabled. */ }
    }
    Object.assign(S, {
      token: input.value,
      job: null,
      before: null,
      after: null,
      filters: {},
      reportOffset: 0,
      offset: 0
    });
    input.value = "";
    go("command")
  }))), panel("Appearance", btn("Switch theme", () => document.querySelector("#theme").click())));
  const d = await api("/modelmesh");
  root.append(panel("Inference configuration", el("p",
    "Credentials are read from the server environment. Live access requires verified free-only eligibility."
    ), table(["Provider", "Credential", "Last live attempt", "Verification"], d.providers.map(p => [p.provider, p
    .configured ? "Configured" : "Empty", p.connection_status, p.verification
  ]))));
  for (const [index, p] of d.providers.entries()) {
    if (!p.eligible && !d.preferences[p.provider]?.enabled) continue;
    const current = d.preferences[p.provider] || {
      enabled: 0,
      priority: index + 1,
      budget: 3
    };
    const enabled = el("input");
    enabled.type = "checkbox";
    enabled.checked = Boolean(current.enabled);
    const priority = select(Array.from({
      length: 10
    }, (_, i) => String(i + 1)), String(current.priority));
    const budget = el("input");
    budget.type = "number";
    budget.min = 0;
    budget.max = 20;
    budget.value = current.budget;
    const privacy = el("p", "Only synthetic finding IDs, evidence IDs, category, expected and observed values and remediation are eligible for analysis. Provider retention terms require separate review.");
    const availability = el("p", (p.model ? "Server model · " + p.model : "No server model selected") +
      " · " + (p.eligible ? "Eligibility reviewed" : p.reason));
    root.append(details(p.provider + " routing preferences", availability, privacy,
      row(field("Enabled", enabled), field(
      "Priority", priority), field("Daily request budget", budget), btn("Save preferences",
  async () => {
        await api("/modelmesh/providers/" + p.provider, {
          enabled: enabled.checked,
          priority: Number(priority.value),
          budget: Number(budget.value)
        }, {
          method: "PUT"
        });
        go("settings")
      }))))
  }
}
