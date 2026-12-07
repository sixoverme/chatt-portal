// Meetings: upcoming agendas first, then each body's most recent meeting.

let DATA = [];
let GOV = new URLSearchParams(location.search).get("gov") || "all";

function itemHTML(it) {
  const amt = money(it.money);
  const bits = [];
  if (it.tag && it.tag !== "Routine") bits.push(`<span class="tag">${esc(it.tag)}</span>`);
  if (it.district) bits.push(`<span class="tag">District ${it.district}</span>`);
  if (it.number) bits.push(`<span>${esc(it.number)}</span>`);
  const what = it.text !== it.plain
    ? `<details class="what"><summary>${esc(it.plain)}</summary><p>${esc(it.text)}</p></details>`
    : `<div class="what">${esc(it.plain)}</div>`;
  return `<li>${what}<div class="amt">${amt}</div>
    ${bits.length ? `<div class="meta">${bits.join("")}</div>` : ""}</li>`;
}

function meetingHTML(m) {
  const d = parseDay(m.date);
  const away = daysFromToday(m.date);
  const rel = away === 0 ? "Today" : away === 1 ? "Tomorrow" : away > 1 && away < 7 ? `In ${away} days` : "";
  const main = m.items.filter((i) => i.tag !== "Routine");
  const routine = m.items.filter((i) => i.tag === "Routine");
  main.sort((a, b) => (b.money || 0) - (a.money || 0));
  const links = [
    m.packet ? `<a class="btn soft" href="${esc(m.packet)}">Full agenda (PDF)</a>` : "",
    `<a class="btn soft" href="${esc(m.video)}">${away >= 0 ? "Watch live" : "Watch"}</a>`,
  ].join("");
  const TOP = 5;
  const extra = main.length - TOP;
  const body = m.items.length
    ? `<ul class="items">${main.slice(0, TOP).map(itemHTML).join("")}</ul>
       ${extra > 0 ? `<details class="more"><summary>Show ${extra} more ${extra === 1 ? "item" : "items"}</summary>
         <ul class="items">${main.slice(TOP).map(itemHTML).join("")}</ul></details>` : ""}
       ${routine.length ? `<details class="routine"><summary>${routine.length} routine ${routine.length === 1 ? "item" : "items"}</summary>
         <ul>${routine.map((i) => `<li>${esc(i.plain)}</li>`).join("")}</ul></details>` : ""}`
    : `<p class="pending empty">The agenda isn't posted yet. It usually appears a day or two before.</p>`;
  return `<article class="meeting ${m.gov} reveal">
    <div class="date" aria-hidden="true">
      <div class="dow">${d.toLocaleDateString("en-US", { weekday: "short" })}</div>
      <div class="num">${d.getDate()}</div>
      <div class="mon">${d.toLocaleDateString("en-US", { month: "short" })}</div>
    </div>
    <div>
      <div class="mhead">${mark(m.gov)}<h2>${esc(m.body)}</h2></div>
      <div class="when">${dayLabel(m.date)}${m.time ? ` at ${esc(m.time)}` : ""}
        ${rel ? `<span class="tag">${rel}</span>` : ""}${m.proposed ? `<span class="tag">Proposed, may change</span>` : ""}</div>
      <div class="links">${links}</div>
      ${body}
    </div>
  </article>`;
}

function render() {
  const shown = DATA.filter((m) => GOV === "all" || m.gov === GOV);
  const upcoming = shown.filter((m) => daysFromToday(m.date) >= 0);
  const past = shown.filter((m) => daysFromToday(m.date) < 0);
  const lastPer = ["city", "county"].map((g) => past.filter((m) => m.gov === g).pop()).filter(Boolean);
  document.getElementById("upcoming").innerHTML =
    `<h2 class="sr-only">Coming up</h2>` +
    (upcoming.length ? upcoming.map(meetingHTML).join("") : `<p class="empty">No meetings on the calendar yet.</p>`);
  document.getElementById("recent").innerHTML = lastPer.length
    ? `<h2>Last meeting</h2>${lastPer.map(meetingHTML).join("")}` : "";
  document.querySelectorAll(".chip[data-gov]").forEach((b) => b.setAttribute("aria-pressed", String(b.dataset.gov === GOV)));
}

document.querySelectorAll(".chip[data-gov]").forEach((b) =>
  b.addEventListener("click", () => {
    GOV = b.dataset.gov;
    const u = new URL(location.href);
    GOV === "all" ? u.searchParams.delete("gov") : u.searchParams.set("gov", GOV);
    history.replaceState(null, "", u);
    render();
  }));

loadJSON("data/meetings.json")
  .then((d) => { DATA = d.meetings; render(); })
  .catch(() => { document.getElementById("upcoming").innerHTML = `<p class="empty">Meetings didn't load. Refresh to try again.</p>`; });
