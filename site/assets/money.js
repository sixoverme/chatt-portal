// Money: the city and county General Funds as bar lists, plus links to deeper sources.

const DEEPER = [
  { gov: "county", t: "Commissioner spending", d: "Every commissioner's travel and gift spending since 2017, line by line", u: "https://commission.chattanoogamapped.com/" },
  { gov: "county", t: "County debt", d: "What the county owes and when each payment comes due", u: "https://commission.chattanoogamapped.com/debt.html" },
  { gov: "county", t: "County budgets and audits", d: "Adopted budgets, annual audits and quarterly updates", u: "https://www.hamiltontn.gov/Services_Transparency.aspx" },
  { gov: "city", t: "City budget dashboard", d: "The city's own budget explorer", u: "https://budget.chattanooga.gov/" },
  { gov: "city", t: "City capital projects", d: "Construction and building projects the city is paying for", u: "https://projects.chattanooga.gov/" },
  { gov: "city", t: "City budget documents", d: "Budget books and annual audits back to 1996", u: "documents.html?gov=city&kind=Budgets" },
];

// Rows shown in an opened bar before "Show all".
const SHOW = 12;

const $ = (id) => document.getElementById(id);

function short$(v) {
  if (v >= 1e9) return "$" + (v / 1e9).toFixed(2) + " billion";
  if (v >= 1e6) return "$" + (v / 1e6).toFixed(1) + " million";
  return money(v);
}

function trend(amount, prev) {
  if (!prev) return "";
  const change = Math.round(((amount - prev) / prev) * 100);
  if (change === 0) return `About the same as last year's ${short$(prev)}.`;
  return `${change > 0 ? "Up" : "Down"} ${Math.abs(change)}% from last year's ${short$(prev)}.`;
}

function table(items) {
  const rows = items.map((x, i) => `<tr${i >= SHOW ? " hidden" : ""}>
    <td>${esc(x.name)}${x.agency ? ' <span class="tag">Outside group</span>' : ""}</td><td>${money(x.amount)}</td></tr>`).join("");
  const more = items.length > SHOW ? `<button class="more-rows" type="button">Show all ${items.length}</button>` : "";
  return `<table><tbody>${rows}</tbody></table>${more}`;
}

function bars(el, rows, total, prefix) {
  const max = rows[0].amount;
  el.innerHTML = rows.map((r, i) => {
    const notes = [trend(r.amount, r.prev), r.note].filter(Boolean).join(" ");
    return `<li>
      <button class="bar-row" aria-expanded="false" aria-controls="${prefix}${i}">
        <span class="name">${esc(r.name)}</span>
        <span class="track" aria-hidden="true"><span class="fill" style="width:${(r.amount / max) * 100}%"></span></span>
        <span class="val">${short$(r.amount)}<small>${((r.amount / total) * 100).toFixed(1)}%</small></span>
      </button>
      <div class="programs" id="${prefix}${i}" hidden>
        ${notes ? `<p class="trend">${esc(notes)}</p>` : ""}
        ${table(r.items)}
      </div>
    </li>`;
  }).join("");
}

function city(d) {
  const y = String(d.latest);
  const total = d.totals[y];
  const first = Object.keys(d.totals)[0];
  $("city-total").textContent = money(total);
  $("city-sub").textContent = `City General Fund budget for fiscal year ${y}. In fiscal ${first} it was ${short$(d.totals[first])}.`;
  bars($("city-bars"), d.departments.map((dep) => ({
    name: dep.name, amount: dep.years[y], prev: dep.years[String(d.latest - 1)], items: dep.programs,
  })), total, "c");
}

function county(d) {
  $("county-total").textContent = money(d.total);
  $("county-sub").textContent = `County General Fund budget for fiscal year ${d.fy}. Last year it was ${short$(d.prev_total)}.`;
  bars($("county-bars"), d.groups.map((g) => ({
    name: g.name, amount: g.amount, prev: g.prev, items: g.departments,
    note: g.county.replace(/ Division$/, "") === g.name ? "" : `The county's budget calls this ${g.county}.`,
  })), d.total, "k");
  $("county-note").innerHTML = `Hamilton County Schools have their own budget of ${short$(d.schools)}, separate from this one.
    <a href="${esc(d.source)}">The county's adopted budget (PDF)</a>`;
  $("county-note").hidden = false;
}

document.addEventListener("click", (e) => {
  const row = e.target.closest(".bar-row");
  if (row) {
    const open = row.getAttribute("aria-expanded") === "true";
    row.setAttribute("aria-expanded", String(!open));
    $(row.getAttribute("aria-controls")).hidden = open;
  }
  const more = e.target.closest(".more-rows");
  if (more) {
    more.previousElementSibling.querySelectorAll("tr[hidden]").forEach((tr) => { tr.hidden = false; });
    more.remove();
  }
});

$("deeper").innerHTML = DEEPER.map((x) => `
  <li><a class="t" href="${esc(x.u)}">${esc(x.t)}</a>
    <div class="meta">${mark(x.gov)}<span>${esc(x.d)}</span></div></li>`).join("");

loadJSON("data/money.json").then(city)
  .catch(() => { $("city-total").textContent = "Budget didn't load."; });
loadJSON("data/county_money.json").then(county)
  .catch(() => { $("county-total").textContent = "Budget didn't load."; });
