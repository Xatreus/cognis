export const S = {
  job: null,
  before: null,
  after: null,
  token: "",
  filters: {},
  offset: 0,
  catalog: null
};
export const end = s => ["completed", "completed_with_limitations", "cancelled", "failed"].includes(s);
export function el(tag, text, cls) {
  const e = document.createElement(tag);
  if (text !== undefined && text !== null) e.textContent = String(text);
  if (cls) e.className = cls;
  return e
}
export function add(e, ...children) {
  e.append(...children.filter(c => c != null));
  return e
}
export function btn(label, fn, cls = "") {
  const b = el("button", label, cls);
  b.type = "button";
  b.onclick = async () => {
    b.disabled = true;
    try {
      await fn()
    } catch (err) {
      notice(err.message)
    } finally {
      b.disabled = false
    }
  };
  return b
}
export function notice(s = "") {
  document.querySelector("#notice").textContent = s
}
export async function api(path, body, opts = {}) {
  const headers = {
    ...opts.headers
  };
  if (S.token) headers.Authorization = "Bearer " + S.token;
  if (body !== undefined) headers["Content-Type"] = "application/json";
  const r = await fetch("/api/v1" + path, {
    ...opts,
    headers,
    method: opts.method || (body === undefined ? "GET" : "POST"),
    body: body === undefined ? undefined : JSON.stringify(body)
  });
  if (!r.ok) {
    const d = await r.json().catch(() => ({}));
    const ref = r.headers.get("X-Request-ID");
    const message = r.status === 401 ? "Enter a workspace token in Settings." :
      typeof d.detail === "string" ? d.detail : "Request failed (" + r.status + ")";
    throw Error(message + (ref && r.status >= 500 ? " Request ID " + ref : ""))
  }
  return opts.raw ? r : r.status === 204 ? null : r.json()
}
export const panel = (title, ...children) => add(el("section", null, "panel"), el("h2", title), ...children);
export const row = (...items) => add(el("div", null, "row"), ...items);
export const grid = (...items) => add(el("div", null, "grid"), ...items);
export const empty = t => el("p", t, "empty");
export const pill = (t, cls = t) => el("span", t, "pill " + cls);
export const pre = v => el("pre", JSON.stringify(v, null, 2));
export const pct = v => v == null ? "Unavailable" : (100 * v).toFixed(0) + "%";
export const metric = (label, value, cls = "") => add(el("article", null, "card"), el("small", label), el(
  "strong", value ?? "—", cls));
export const cards = (...items) => add(el("div", null, "cards"), ...items);
export function field(name, input) {
  input.setAttribute("aria-label", name);
  return add(el("label", name), input)
}
export function select(values, initial) {
  const s = el("select");
  for (const item of values) {
    const [value, label] = Array.isArray(item) ? item : [item, item];
    const o = el("option", label);
    o.value = value;
    s.append(o)
  }
  if (initial != null) s.value = initial;
  return s
}
export function table(cols, rows) {
  if (!rows.length) return empty("No matching records.");
  const t = el("table");
  const head = el("tr");
  cols.forEach(c => head.append(el("th", c)));
  t.append(add(el("thead"), head));
  const body = el("tbody");
  for (const values of rows) {
    const tr = el("tr");
    for (const v of values) tr.append(v instanceof Node ? add(el("td"), v) : el("td", v ?? "—"));
    body.append(tr)
  }
  return add(el("div", null, "table-wrap"), add(t, body))
}
export const details = (name, ...children) => add(el("details"), el("summary", name), ...children);
export function go(page) {
  if (location.hash === "#" + page) window.dispatchEvent(new Event("hashchange"));
  else location.hash = page
}
export function intro(root, title, subtitle, action) {
  root.append(add(el("div", null, "intro"), add(el("div"), el("h1", title), el("p", subtitle)), action))
}
export async function start(target, checks, parent) {
  const data = await api(parent ? "/assessments/" + parent + "/retest" : "/assessments", {
    target,
    ...(checks ? {
      checks
    } : {})
  });
  await api("/assessments/" + data.id + "/approve", {});
  S.job = data.id;
  return data.id
}
export async function download(id, fmt) {
  const r = await api("/assessments/" + id + "/report?format=" + fmt, undefined, {
    raw: true
  });
  const url = URL.createObjectURL(await r.blob());
  const a = el("a");
  a.href = url;
  a.download = "cognis-" + id + "." + fmt;
  a.click();
  setTimeout(() => URL.revokeObjectURL(url), 1000)
}

// Only fixed control identifiers and counts cross the boundary on an explicit save.
export function saveSummary(report) {
  if (location.protocol === "file:") return null;
  function policyRun(run) {
    return {runs: 1, calls: run.events.length, controls: Object.fromEntries(run.checks.map(c =>
      [c.name, {observed: c.evaluated, flagged: c.mismatch.length, unknown: c.unknown.length}]))}
  }
  function payload() {
    if (report.current) return {
      kind: "policy", current: policyRun(report.current),
      previous: report.previous ? policyRun(report.previous) : null
    };
    const info = report.inventory;
    return {
      kind: report.runs.length ? "recording" : "inventory",
      incomplete: Boolean(report.unread || report.omitted || info?.dependencies.skipped),
      inventory: info ? {source: info.source, tests: info.tests, manifests: info.manifests, locks: info.locks} : null,
      current: {runs: report.runs.length, calls: report.calls, controls: Object.fromEntries(
        report.checks.map(c => [c.id, {observed: c.observations, flagged: c.flagged.length}]))}
    }
  }
  const message = el("span");
  message.setAttribute("role", "status");
  const button = btn("Save counts to Reports", async () => {
    message.textContent = "Saving…";
    try {
      await api("/reviews", payload());
      button.remove();
      message.replaceChildren(btn("Saved · View Reports", () => go("reports"), "link"))
    } catch (err) {
      message.textContent = err.message
    }
  });
  return row(button, message)
}
export async function history(selected = [], completed = false) {
  const limit = 50;
  const page = offset => api("/assessments?" + new URLSearchParams({limit, offset, completed}));
  const first = await page(0);
  const items = first.items;
  const loaded = new Set(items.map(item => item.id));
  let offset = items.length;
  for (const id of selected) {
    if (!id || loaded.has(id)) continue;
    const item = await api("/assessments/" + id);
    if (!completed || item.state.startsWith("completed")) {
      items.push(item);
      loaded.add(item.id);
    }
  }
  function more(...controls) {
    if (offset >= first.total) return null;
    const button = btn("Load older assessments", async () => {
      const next = await page(offset);
      for (const record of next.items) {
        if (loaded.has(record.id)) continue;
        loaded.add(record.id);
        const [value, label] = runOption(record);
        for (const control of controls) {
          const option = el("option", label);
          option.value = value;
          control.append(option);
        }
      }
      offset += next.items.length;
      if (!next.items.length || offset >= next.total) button.remove();
    }, "link");
    return button;
  }
  return {items, more};
}
export function pager(offset, size, total, change) {
  const prev = btn("Previous page", () => change(Math.max(0, offset - size)));
  const next = btn("Next page", () => change(offset + size));
  prev.disabled = offset === 0;
  next.disabled = offset + size >= total;
  return row(prev, el("span", total ? (offset + 1) + " to " + Math.min(total, offset + size) + " of " +
    total : "0 results"), next);
}
export const runOption = j => [j.id, j.target + " · " + j.created.slice(0, 19).replace("T", " ") + " · " + j
  .id.slice(0, 6)
];
export function svg(tag, attrs = {}) {
  const n = document.createElementNS("http://www.w3.org/2000/svg", tag);
  for (const [k, v] of Object.entries(attrs)) n.setAttribute(k, v);
  return n
}
export function trend(points) {
  if (!points.length) return empty("Run an assessment to start the posture history.");
  const data = points.filter(p => p.score != null);
  if (!data.length) return empty("No conclusive scores in the selected history.");
  const view = el("div");
  const g = svg("svg", {
    class: "chart",
    viewBox: "0 0 560 150",
    role: "img",
    "aria-label": "Posture by assessment, oldest to newest. " + data.length + " scored runs."
  });
  for (const score of [0, 50, 100]) {
    const y = 126 - 1.06 * score;
    g.append(svg("line", {x1: 45, x2: 548, y1: y, y2: y}));
    const label = svg("text", {x: 35, y: y + 5, "text-anchor": "end"});
    label.textContent = score;
    g.append(label);
  }
  const coords = data.map((p, i) => ({
    x: data.length === 1 ? 295 : 50 + 490 * i / (data.length - 1),
    y: 126 - 1.06 * p.score, p
  }));
  // Adjacent scores from different plans cannot show a change in posture.
  for (let i = 1; i < coords.length; i++) {
    const a = coords[i - 1], b = coords[i];
    if (a.p.target === b.p.target && a.p.coverage === 1 && b.p.coverage === 1 &&
        a.p.scope && JSON.stringify(a.p.scope) === JSON.stringify(b.p.scope)) {
      g.append(svg("polyline", {points: a.x + "," + a.y + " " + b.x + "," + b.y}))
    }
  }
  const info = el("small", "", "trend-reading");
  const describe = p => p.target + " · " + p.planned + " checks · " + p.score + " / 100 · " + p.at.slice(0, 19).replace("T", " ") + " UTC";
  info.textContent = describe(data.at(-1));
  for (const {x, y, p} of coords) {
    const c = svg("circle", {cx: x, cy: y, r: data.length > 40 ? 3 : 5});
    const tip = svg("title");
    tip.textContent = describe(p);
    c.onpointerenter = () => info.textContent = describe(p);
    c.append(tip);
    g.append(c);
  }
  const accessible = details("Score history table", table(["Assessment", "Agent", "Checks", "Score", "Coverage"],
    data.map(p => [btn(p.at.slice(0, 19).replace("T"," "), () => {
      S.job = p.id;
      go("live");
    }, "link"), p.target, p.planned, p.score, pct(p.coverage)])));
  view.append(g, info, accessible);
  return view;
}
