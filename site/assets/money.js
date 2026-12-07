// Money: the city General Fund by department, plus links to county spending and debt.

const DEEPER = [
  { gov: "county", t: "Commissioner spending", d: "Every commissioner's travel and gift spending since 2017, line by line", u: "https://commission.chattanoogamapped.com/" },
  { gov: "county", t: "County debt", d: "What the county owes and when each payment comes due", u: "https://commission.chattanoogamapped.com/debt.html" },
  { gov: "county", t: "County budgets and audits", d: "Adopted budgets, annual audits and quarterly updates", u: "https://www.hamiltontn.gov/Services_Transparency.aspx" },
  { gov: "city", t: "City budget dashboard", d: "The city's own budget explorer", u: "https://budget.chattanooga.gov/" },
  { gov: "city", t: "City capital projects", d: "Construction and building projects the city is paying for", u: "https://projects.chattanooga.gov/" },
  { gov: "city", t: "City budget documents", d: "Budget books and annual audits back to 1996", u: "documents.html?gov=city&kind=Budgets" },
];

function short$(v) {
  if (v >= 1e9) return "$" + (v / 1e9).toFixed(2) + " billion";
  if (v >= 1e6) return "$" + (v / 1e6).toFixed(1) + " million";
  return money(v);
}

function render(d) {
  const y = String(d.latest);
  const total = d.totals[y];
  const first = Object.keys(d.totals)[0];
  document.getElementById("total").textContent = money(total);
  document.getElementById("total-sub").textContent =
    `City General Fund budget for fiscal year ${y}. In fiscal ${first} it was ${short$(d.totals[first])}.`;
  const max = d.departments[0].years[y];
  document.getElementById("bars").innerHTML = d.departments.map((dep, i) => {
    const v = dep.years[y];
    const share = ((v / total) * 100).toFixed(1);
    const prev = dep.years[String(d.latest - 1)];
    const change = prev ? Math.round(((v - prev) / prev) * 100) : null;
    const progs = dep.programs.slice(0, 12).map((p) => `<tr><td>${esc(p.name)}</td><td>${money(p.amount)}</td></tr>`).join("");
    return `<li>
      <button class="bar-row" aria-expanded="false" aria-controls="p${i}" title="${esc(dep.name)}: ${share}% of the General Fund">
        <span class="name">${esc(dep.name)}</span>
        <span class="track" aria-hidden="true"><span class="fill" style="display:block;width:${(v / max) * 100}%"></span></span>
        <span class="val">${short$(v)}<small>${share}%</small></span>
      </button>
      <div class="programs" id="p${i}" hidden>
        ${change !== null ? `<p class="trend">${change >= 0 ? "Up" : "Down"} ${Math.abs(change)}% from last year's ${short$(prev)}.</p>` : ""}
        <table><tbody>${progs}</tbody></table>
      </div>
    </li>`;
  }).join("");
  document.querySelectorAll(".bar-row").forEach((b) => b.addEventListener("click", () => {
    const open = b.getAttribute("aria-expanded") === "true";
    b.setAttribute("aria-expanded", String(!open));
    document.getElementById(b.getAttribute("aria-controls")).hidden = open;
  }));
}

document.getElementById("deeper").innerHTML = DEEPER.map((x) => `
  <li><a class="t" href="${esc(x.u)}">${esc(x.t)}</a>
    <div class="meta">${mark(x.gov)}<span>${esc(x.d)}</span></div></li>`).join("");

loadJSON("data/money.json").then(render)
  .catch(() => { document.getElementById("total").textContent = "Budget didn't load."; });
