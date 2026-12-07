// Shared shell (sidebar, top search, phone tabs) and small helpers for every page.

const NAV = [
  { id: "place", href: "place.html", label: "My neighborhood", short: "Nearby",
    icon: '<path d="M12 21s-6.5-6.2-6.5-11.2a6.5 6.5 0 0 1 13 0C18.5 14.8 12 21 12 21z"/><circle cx="12" cy="9.8" r="2.4"/>' },
  { id: "meetings", href: "meetings.html", label: "Meetings", short: "Meetings",
    icon: '<rect x="3.5" y="5" width="17" height="15" rx="2"/><path d="M3.5 9.5h17M8 3v4M16 3v4"/>' },
  { id: "money", href: "money.html", label: "Money", short: "Money",
    icon: '<circle cx="12" cy="12" r="8.5"/><path d="M14.8 9.2c-.5-1-1.6-1.6-2.8-1.6-1.6 0-2.8.9-2.8 2.1 0 2.9 5.8 1.5 5.8 4.4 0 1.2-1.3 2.2-3 2.2-1.3 0-2.5-.7-3-1.7M12 6v1.6M12 16.4V18"/>' },
  { id: "documents", href: "documents.html", label: "Documents", short: "Documents",
    icon: '<path d="M7 3.5h7l4 4V20a.5.5 0 0 1-.5.5h-10.5a.5.5 0 0 1-.5-.5V4a.5.5 0 0 1 .5-.5z"/><path d="M14 3.5V8h4M9 12.5h6M9 16h6"/>' },
  { id: "data", href: "data.html", label: "All data and tools", short: "All data",
    icon: '<rect x="4" y="4" width="6.5" height="6.5" rx="1.2"/><rect x="13.5" y="4" width="6.5" height="6.5" rx="1.2"/><rect x="4" y="13.5" width="6.5" height="6.5" rx="1.2"/><rect x="13.5" y="13.5" width="6.5" height="6.5" rx="1.2"/>' },
];

const svg = (paths) =>
  `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${paths}</svg>`;

function buildShell() {
  const page = document.body.dataset.page;
  const main = document.querySelector("main");
  const app = document.createElement("div");
  app.className = "app";
  const links = (cls) => NAV.map((n) =>
    `<a href="${n.href}"${n.id === page ? ' aria-current="page"' : ""}>${svg(n.icon)}<span>${cls === "tabs" ? n.short : n.label}</span></a>`
  ).join("");
  const home = page === "home" ? ' aria-current="page"' : "";
  app.innerHTML = `
    <aside class="side">
      <a class="brand" href="index.html"${home}>Chattanooga <span>Mapped</span></a>
      <nav aria-label="Sections">${links("side")}</nav>
      <div class="foot">Public records from the City of Chattanooga and Hamilton County.</div>
    </aside>
    <div class="col">
      <header class="top">
        <a class="brand" href="index.html"${home}>Chattanooga <span>Mapped</span></a>
      </header>
    </div>
    <nav class="tabs" aria-label="Sections">${links("tabs")}</nav>`;
  document.body.prepend(app);
  app.querySelector(".col").append(main);
}

function esc(s) {
  return String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
}

function mark(gov) {
  return gov === "city" ? '<span class="mark city">City</span>' : '<span class="mark county">County</span>';
}

function money(v, short = false) {
  if (!v || v < 10) return "";
  if (short && v >= 1e6) return "$" + (v / 1e6).toFixed(v >= 1e8 ? 0 : 1).replace(/\.0$/, "") + "M";
  return "$" + Math.round(v).toLocaleString("en-US");
}

function parseDay(iso) {
  const [y, m, d] = iso.split("-").map(Number);
  return new Date(y, m - 1, d);
}

function dayLabel(iso, opts = { weekday: "long", month: "long", day: "numeric" }) {
  return parseDay(iso).toLocaleDateString("en-US", opts);
}

function daysFromToday(iso) {
  const t = new Date(); t.setHours(0, 0, 0, 0);
  return Math.round((parseDay(iso) - t) / 86400000);
}

async function loadJSON(path) {
  const r = await fetch(path, { cache: "no-cache" });
  if (!r.ok) throw new Error(`${path}: ${r.status}`);
  return r.json();
}

buildShell();
