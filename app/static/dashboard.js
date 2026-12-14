import {
  S,
  add,
  api,
  el,
  go,
  notice
} from "./ui.js";
import {
  command,
  agents,
  lab,
  newPlan,
  live,
  findings
} from "./assessments.js";
import {
  graph,
  regression,
  mesh,
  reports,
  settings
} from "./explore.js";
import {traceView} from "./trace-view.js";
import {agentCheck} from "./agent-view.js";
const pages = {
  check: ["Check my agent", "✓", agentCheck],
  command: ["Command Center", "◈", command],
  agents: ["AI Agents", "◇", agents],
  traces: ["Trace Review", "≋", traceView],
  lab: ["ScenarioLab", "⬡", lab],
  new: ["New Assessment", "＋", newPlan],
  live: ["Live Assessments", "◉", live],
  findings: ["Security Findings", "≣", findings],
  graph: ["TrustGraph", "⌘", graph],
  regression: ["RegressionLab", "⇄", regression],
  mesh: ["ModelMesh", "▦", mesh],
  reports: ["Reports", "▤", reports],
  settings: ["Settings", "⚙", settings]
};
const nav = document.querySelector("#nav"),
  content = document.querySelector("#content");
let task;
const primary = ["check", "command", "live", "findings", "reports", "settings"];
const more = el("button", "＋ More tools", "nav-more");
more.type = "button";
function expand(show) {
  more.textContent = show ? "− Fewer tools" : "＋ More tools";
  more.setAttribute("aria-expanded", String(show));
  for (const a of nav.querySelectorAll("a[data-extra]")) a.hidden = !show
}
more.onclick = () => expand(more.getAttribute("aria-expanded") !== "true");
for (const [id, [label, icon]] of Object.entries(pages)) {
  const a = el("a");
  a.href = "#" + id;
  const glyph = el("span", icon);
  glyph.setAttribute("aria-hidden", "true");
  add(a, glyph, label);
  if (!primary.includes(id)) a.dataset.extra = "true";
  nav.append(a)
}
nav.append(more);
for (const link of nav.querySelectorAll("a[data-extra]")) nav.append(link);
expand(false);
const theme = document.documentElement;
try {
  theme.dataset.theme = localStorage.getItem("cognis.theme") === "light" ? "light" : "dark"
} catch { theme.dataset.theme = "dark" }
document.querySelector("#theme").onclick = () => {
  theme.dataset.theme = theme.dataset.theme === "dark" ? "light" : "dark";
  try { localStorage.setItem("cognis.theme", theme.dataset.theme) } catch { /* Tab-only theme. */ }
};
async function show() {
  task?.abort();
  task = new AbortController();
  const signal = task.signal;
  const id = Object.hasOwn(pages, location.hash.slice(1)) ? location.hash.slice(1) : "check";
  const [label, , view] = pages[id];
  if (!primary.includes(id)) expand(true);
  for (const a of nav.querySelectorAll("a")) {
    if (a.hash === "#" + id) a.setAttribute("aria-current", "page");
    else a.removeAttribute("aria-current")
  }
  document.title = "Cognis · " + label;
  document.querySelector("#crumb").textContent = label;
  notice();
  const root = el("div");
  content.replaceChildren(root);
  root.textContent = "Loading…";
  try {
    if (id === "check" || id === "traces") {
      document.querySelector("#mode").textContent = "Local review"
    } else if (id !== "settings") {
      const catalog = await api("/catalog", undefined, {signal});
      if (signal.aborted) return;
      S.catalog = catalog;
      document.querySelector("#mode").textContent = S.catalog.mode === "demo" ? "Demo Mode" : "Free AI Mode"
    }
    root.replaceChildren();
    await view(root, signal)
  } catch (e) {
    if (!signal.aborted) {
      notice(e.message);
      if (root.textContent === "Loading…") root.replaceChildren();
      if (!root.childNodes.length) {
        const a = el("a", "Open Settings");
        a.href = "#settings";
        root.append(a)
      }
    }
  }
}
document.querySelector(".skip").onclick = event => {
  event.preventDefault();
  content.focus()
};
window.addEventListener("hashchange", show);
show();
