// Documents: one search over city and county records.

const PAGE = 50;
let ALL = [];
let shown = PAGE;
const params = new URLSearchParams(location.search);
const state = {
  q: params.get("q") || "",
  gov: params.get("gov") || "all",
  kind: params.get("kind") || "",
  year: params.get("year") || "",
};

const $ = (id) => document.getElementById(id);

function fmtDate(r) {
  if (r.d) return parseDay(r.d).toLocaleDateString("en-US", { month: "short", day: "numeric", year: "numeric" });
  return r.y ? String(r.y) : "";
}

function normalize(docs, county) {
  const out = docs.map((d) => ({ ...d, sort: d.y ? `${d.y}-00-00` : "0000" }));
  for (const r of county.resolutions) {
    out.push({
      t: `Resolution ${r.n}: ${r.t}`, u: r.u, g: "county", k: "Laws and resolutions",
      y: Number(r.d.slice(0, 4)), d: r.d, p: r.a ? `Commission resolution, ${r.a.toLowerCase()}` : "Commission resolution",
      f: r.u ? "pdf" : "", sort: r.d,
    });
  }
  for (const m of county.minutes) {
    out.push({ t: m.t, u: m.u, g: "county", k: "Minutes", y: Number(m.d.slice(0, 4)), d: m.d,
      p: "County Commission minutes", f: "pdf", sort: m.d });
  }
  for (const r of out) r.hay = (r.t + " " + (r.p || "")).toLowerCase();
  out.sort((a, b) => (a.sort < b.sort ? 1 : a.sort > b.sort ? -1 : 0));
  return out;
}

function tokens(q) {
  return q.toLowerCase().replace(/[“”"]/g, " ").split(/\s+/).filter((t) => t.length > 1);
}

function filtered() {
  const toks = tokens(state.q);
  const phrase = state.q.trim().toLowerCase().replace(/[“”"]/g, "");
  let rows = ALL.filter((r) =>
    (state.gov === "all" || r.g === state.gov) &&
    (!state.kind || r.k === state.kind) &&
    (!state.year || String(r.y) === state.year) &&
    toks.every((t) => r.hay.includes(t)));
  if (toks.length > 1 && phrase) {
    const hit = rows.filter((r) => r.hay.includes(phrase));
    const rest = rows.filter((r) => !r.hay.includes(phrase));
    rows = hit.concat(rest);
  }
  return rows;
}

function highlight(text) {
  let h = esc(text);
  for (const t of tokens(state.q)) {
    const rx = new RegExp(`(${t.replace(/[.*+?^${}()|[\]\\]/g, "\\$&")})`, "gi");
    h = h.replace(rx, "<mark>$1</mark>");
  }
  return h;
}

function render() {
  const rows = filtered();
  const n = rows.length;
  $("count").textContent = n === ALL.length && !state.q
    ? `${n.toLocaleString()} records, newest first`
    : `${n.toLocaleString()} ${n === 1 ? "record" : "records"}`;
  $("results").innerHTML = rows.slice(0, shown).map((r) => `
    <li>
      ${r.u ? `<a class="title" href="${esc(r.u)}">${highlight(r.t)}</a>` : `<span class="title">${highlight(r.t)}</span>`}
      <div class="meta">${mark(r.g)}<span class="tag">${esc(r.k)}</span><span>${fmtDate(r)}</span>
        ${r.p ? `<span>${esc(r.p)}</span>` : ""}${r.f ? `<span class="ext">${esc(r.f)}</span>` : ""}</div>
    </li>`).join("") || `<li class="empty">Nothing matches. Try fewer words, or switch to Both.</li>`;
  $("more").hidden = n <= shown;
  $("more").textContent = `Show more (${(n - shown).toLocaleString()} left)`;
  document.querySelectorAll(".chip[data-gov]").forEach((b) => b.setAttribute("aria-pressed", String(b.dataset.gov === state.gov)));
}

function sync() {
  const u = new URL(location.href);
  for (const [k, v] of Object.entries(state)) {
    if (v && !(k === "gov" && v === "all")) u.searchParams.set(k, v); else u.searchParams.delete(k);
  }
  history.replaceState(null, "", u);
}

function fillSelects() {
  const kinds = [...new Set(ALL.map((r) => r.k))].sort((a, b) => (a === "Other") - (b === "Other") || a.localeCompare(b));
  $("kind").insertAdjacentHTML("beforeend", kinds.map((k) => `<option>${esc(k)}</option>`).join(""));
  const years = [...new Set(ALL.map((r) => r.y).filter(Boolean))].sort((a, b) => b - a);
  $("year").insertAdjacentHTML("beforeend", years.map((y) => `<option>${y}</option>`).join(""));
  $("q").value = state.q;
  $("kind").value = state.kind;
  $("year").value = state.year;
}

let timer;
$("q").addEventListener("input", () => {
  clearTimeout(timer);
  timer = setTimeout(() => { state.q = $("q").value; shown = PAGE; sync(); render(); }, 140);
});
$("kind").addEventListener("change", () => { state.kind = $("kind").value; shown = PAGE; sync(); render(); });
$("year").addEventListener("change", () => { state.year = $("year").value; shown = PAGE; sync(); render(); });
document.querySelectorAll(".chip[data-gov]").forEach((b) =>
  b.addEventListener("click", () => { state.gov = b.dataset.gov; shown = PAGE; sync(); render(); }));
$("more").addEventListener("click", () => { shown += PAGE * 2; render(); });

Promise.all([loadJSON("data/documents.json"), loadJSON("data/county_records.json")])
  .then(([docs, county]) => {
    ALL = normalize(docs.docs, county);
    fillSelects();
    render();
    if (state.q) $("q").focus();
  })
  .catch(() => { $("count").textContent = "Records didn't load. Refresh to try again."; });
