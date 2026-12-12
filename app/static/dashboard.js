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
const pages = {
  command: ["Command Center", "◈", command],
  agents: ["AI Agents", "◇", agents],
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
for (const [id, [label, icon]] of Object.entries(pages)) {
  const a = el("a");
  a.href = "#" + id;
  const glyph = el("span", icon);
  glyph.setAttribute("aria-hidden", "true");
  add(a, glyph, label);
  nav.append(a)
}
const theme = document.documentElement;
theme.dataset.theme = localStorage.getItem("cognis.theme") === "light" ? "light" : "dark";
document.querySelector("#theme").onclick = () => {
  theme.dataset.theme = theme.dataset.theme === "dark" ? "light" : "dark";
  localStorage.setItem("cognis.theme", theme.dataset.theme)
};
async function show() {
  task?.abort();
  task = new AbortController();
  const signal = task.signal;
  const id = Object.hasOwn(pages, location.hash.slice(1)) ? location.hash.slice(1) : "command";
  const [label, , view] = pages[id];
  for (const a of nav.children) {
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
    if (id !== "settings") {
      S.catalog = await api("/catalog");
      if (signal.aborted) return;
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
