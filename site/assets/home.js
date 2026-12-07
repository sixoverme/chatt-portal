// Home: the next meeting for each body, plus one number each for money and data.

function nextCard(m) {
  const d = parseDay(m.date);
  const main = m.items.filter((i) => i.tag !== "Routine").sort((a, b) => (b.money || 0) - (a.money || 0));
  const top = main[0];
  const count = m.items.length ? `${m.items.length} ${m.items.length === 1 ? "item" : "items"} on the agenda` : "Agenda not posted yet";
  return `<a class="panel mcard ${m.gov}" href="meetings.html?gov=${m.gov}">
    <div class="date" aria-hidden="true">
      <div class="dow">${d.toLocaleDateString("en-US", { weekday: "short" })}</div>
      <div class="num">${d.getDate()}</div>
      <div class="mon">${d.toLocaleDateString("en-US", { month: "short" })}</div>
    </div>
    <div>
      <div class="body">${esc(m.body)}</div>
      <div class="count">${dayLabel(m.date, { weekday: "long", month: "long", day: "numeric" })}${m.time ? ` at ${esc(m.time)}` : ""}. ${count}.</div>
      ${top ? `<div class="lead">${esc(top.plain.length > 120 ? top.plain.slice(0, 120).replace(/\s+\S*$/, "") + "…" : top.plain)} ${money(top.money) ? `<b>${money(top.money)}</b>` : ""}</div>` : ""}
    </div>
  </a>`;
}

loadJSON("data/meetings.json").then((d) => {
  const next = ["city", "county"].map((g) => d.meetings.find((m) => m.gov === g && daysFromToday(m.date) >= 0 && !m.proposed)
    || d.meetings.find((m) => m.gov === g && daysFromToday(m.date) >= 0)).filter(Boolean);
  document.getElementById("next").innerHTML = next.length ? next.map(nextCard).join("")
    : `<p class="empty">No meetings on the calendar yet.</p>`;
}).catch(() => { document.getElementById("next").innerHTML = `<p class="empty">Meetings didn't load.</p>`; });

loadJSON("data/money.json").then((d) => {
  document.getElementById("money-big").textContent = money(d.totals[String(d.latest)]);
}).catch(() => {});

loadJSON("data/catalog.json").then((c) => {
  document.getElementById("data-big").textContent = (c.tools.length + c.downloads.length + c.datasets.length).toLocaleString();
}).catch(() => {});
