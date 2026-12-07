// All data and tools: grouped tools, county bulk downloads, and the city's datasets read live.

const DCAT = "https://data.chattanooga.gov/api/feed/dcat-us/1.1.json";
const GROUPS = ["Look up", "Apply or request", "Watch", "Money"];
let DATASETS = [];

function ago(dateStr) {
  const t = Date.parse(dateStr);
  if (!t) return "";
  const days = Math.floor((Date.now() - t) / 86400000);
  if (days < 1) return "today";
  if (days < 2) return "yesterday";
  if (days < 60) return `${days} days ago`;
  const months = Math.round(days / 30.4);
  return months < 24 ? `${months} months ago` : `${Math.round(months / 12)} years ago`;
}

function freshness(dateStr) {
  const t = Date.parse(dateStr);
  if (!t) return "";
  const days = (Date.now() - t) / 86400000;
  const cls = days <= 31 ? "fresh" : days > 365 ? "stale" : "";
  return `<span class="${cls}">Updated ${ago(dateStr)}</span>`;
}

function renderTools(tools) {
  document.getElementById("tools").innerHTML = GROUPS.map((g) => {
    const rows = tools.filter((t) => t.kind === g);
    if (!rows.length) return "";
    return `<section class="toolgroup"><h2>${esc(g)}</h2><ul class="tools">${rows.map((t) => `
      <li><a href="${esc(t.url)}">${mark(t.gov)}<div class="t">${esc(t.name)}</div><div class="d">${esc(t.what)}</div></a></li>`).join("")}
    </ul></section>`;
  }).join("");
}

function renderDownloads(dl) {
  document.getElementById("downloads").innerHTML = dl.map((d) => `
    <li><a class="t" href="${esc(d.url)}">${esc(d.name)}</a>
      <div class="meta">${mark("county")}${d.updated ? `<span>${freshness(d.updated)}</span>` : ""}<span>Zip file</span></div></li>`).join("");
}

function renderDatasets() {
  const q = document.getElementById("dsq").value.trim().toLowerCase();
  const rows = DATASETS.filter((d) => !q || (d.name + " " + d.what).toLowerCase().includes(q));
  document.getElementById("ds-count").textContent = `${rows.length} of ${DATASETS.length} datasets, most recently updated first`;
  document.getElementById("datasets").innerHTML = rows.map((d) => `
    <li><a class="t" href="${esc(d.url)}">${esc(d.name)}</a>
      ${d.what ? `<div class="d">${esc(d.what)}</div>` : ""}
      <div class="meta">${mark("city")}${freshness(d.updated)}</div></li>`).join("");
}

function fromDcat(j) {
  return (j.dataset || []).map((x) => {
    const text = String(x.description || "").replace(/<[^>]+>/g, " ").replace(/\s+/g, " ").trim();
    const m = text.match(/^(.{20,220}?[.!?])(\s|$)/);
    return { name: x.title || "", what: m ? m[1] : text.slice(0, 200), url: x.landingPage || "", updated: (x.modified || "").slice(0, 10) };
  });
}

loadJSON("data/catalog.json").then(async (cat) => {
  renderTools(cat.tools);
  renderDownloads(cat.downloads);
  try {
    DATASETS = fromDcat(await (await fetch(DCAT)).json());
  } catch {
    DATASETS = cat.datasets;
  }
  DATASETS.sort((a, b) => (b.updated || "").localeCompare(a.updated || ""));
  renderDatasets();
}).catch(() => { document.getElementById("tools").innerHTML = `<p class="empty">This list didn't load. Refresh to try again.</p>`; });

document.getElementById("dsq").addEventListener("input", renderDatasets);
