// My neighborhood: geocode an address, find everyone who represents it and its zoned schools,
// and show what's within a quarter mile.

const GEOCODE = "https://geocode.arcgis.com/arcgis/rest/services/World/GeocodeServer/findAddressCandidates";
const LAYERS = {
  council: "https://pwgis.chattanooga.gov/server/rest/services/Administrative_Areas/CouncilDistricts/FeatureServer/0",
  permits: "https://services2.arcgis.com/OIAIimblRxPs0xxc/arcgis/rest/services/Permits_Permitted_to_Contractor/FeatureServer/0",
  zoning: "https://pwgis.chattanooga.gov/server/rest/services/CHCRPA/Zoning_Cases/FeatureServer/0",
  rentals: "https://services2.arcgis.com/OIAIimblRxPs0xxc/arcgis/rest/services/Active_STVR_Permits_view/FeatureServer/0",
};
const COUNTY_BOX = "-85.53,34.98,-84.94,35.46";
const QUARTER_MILE = 402;

// reps.json carries the names and the county, school and legislative layer URLs, which change by year.
const repsReady = loadJSON("data/reps.json").catch(() => ({ city: [], county: [] }));

const out = document.getElementById("out");
let map;

async function getJSON(url, params) {
  const u = new URL(url);
  for (const [k, v] of Object.entries(params)) u.searchParams.set(k, typeof v === "object" ? JSON.stringify(v) : v);
  const r = await fetch(u);
  if (!r.ok) throw new Error(r.status);
  const j = await r.json();
  if (j.error) throw new Error(j.error.message || "query failed");
  return j;
}

function near(layer, pt, extra = {}) {
  return getJSON(`${layer}/query`, {
    geometry: { x: pt.x, y: pt.y, spatialReference: { wkid: 4326 } },
    geometryType: "esriGeometryPoint", inSR: 4326, spatialRel: "esriSpatialRelIntersects",
    outSR: 4326, f: "json", ...extra,
  });
}

async function geocode(text) {
  const j = await getJSON(GEOCODE, {
    SingleLine: /tn|tennessee|\d{5}/i.test(text) ? text : `${text}, Hamilton County, TN`,
    searchExtent: COUNTY_BOX, maxLocations: 1, outFields: "Match_addr,Subregion,City,Addr_type", f: "json",
  });
  const c = j.candidates && j.candidates[0];
  if (!c || c.score < 80) return null;
  return { x: c.location.x, y: c.location.y, label: c.attributes.Match_addr, county: c.attributes.Subregion, city: c.attributes.City };
}

function since(days) {
  const d = new Date(Date.now() - days * 86400000);
  return d.toISOString().slice(0, 10);
}

const digits = (phone) => phone.replace(/\D/g, "");
const callBtn = (phone) => phone ? `<a class="btn" href="tel:+1${digits(phone)}">Call ${esc(phone)}</a>` : "";
const softBtn = (href, text) => href ? `<a class="btn soft" href="${esc(href)}">${text}</a>` : "";

function card(kind, who, role, acts = "") {
  return `<div class="panel rep ${kind}">${mark(kind)}
    <div class="who">${esc(who)}</div>
    <div class="role">${role}</div>
    ${acts ? `<div class="acts">${acts}</div>` : ""}</div>`;
}

function cityCard(d, rep) {
  if (!d) return card("city", "Not in Chattanooga", "This address is outside city limits, so no city council seat covers it.");
  return card("city", rep?.name || "Unknown", `City Council, District ${d}`, callBtn(rep?.phone || ""));
}

function countyCard(d, rep) {
  if (!d) return card("county", "District not found", "County Commission");
  return card("county", rep?.name || "Unknown",
    `County Commission, District ${d}${rep?.shared_phone ? ", through the commission office" : ""}`,
    callBtn(rep?.phone || "") + softBtn(rep?.email_form, "Send a message") + softBtn(rep?.spending, "Their spending"));
}

function boardCard(d, rep, group) {
  if (!d) return card("county", "District not found", "School Board");
  const mail = rep?.email
    ? `<a class="btn" href="mailto:${esc(rep.email)}">Send an email</a>`
    : `<a class="btn" href="mailto:${esc(group)}">Email the whole board</a>`;
  return card("county", rep?.name || "Unknown", `School Board, District ${d}`, mail + softBtn(rep?.page, "Board page"));
}

function lawRow(r, role) {
  const contact = [
    r.phone ? `<a href="tel:+1${digits(r.phone)}">${esc(r.phone)}</a>` : "",
    r.email ? `<a href="mailto:${esc(r.email)}">Email</a>` : r.page ? `<a href="${esc(r.page)}">Contact</a>` : "",
  ].join("");
  return `<li><div class="t">${esc(r.name)}</div><div class="meta"><span>${role}</span>${contact}</div></li>`;
}

function lawmakers(reps, house, senate, cong) {
  const find = (list, d) => d && (list || []).find((r) => String(r.district) === String(d));
  const rows = [
    [find(reps.state_house, house), `Tennessee House, District ${house}`],
    [find(reps.state_senate, senate), `Tennessee Senate, District ${senate}`],
    [find(reps.us_house, cong), `US House, Tennessee District ${cong}`],
    ...(reps.us_senate || []).map((r) => [r, "US Senate, Tennessee"]),
  ].filter(([r]) => r);
  const missed = !house || !senate || !cong;
  return `<section class="section"><h2>In Nashville and Washington</h2>
    ${rows.length ? `<ul class="row-list laws">${rows.map(([r, role]) => lawRow(r, role)).join("")}</ul>` : ""}
    ${missed ? `<p class="quiet">The state and federal district lookup didn't answer, so some seats are missing. Try again in a minute.</p>` : ""}
  </section>`;
}

function schoolRow(level, a) {
  if (!a?.School) return "";
  const name = a.URL && /^https?:/.test(a.URL) ? `<a href="${esc(a.URL)}">${esc(a.School)}</a>` : esc(a.School);
  const grades = a.Grades ? `, grades ${esc(String(a.Grades).replace(/\s*-\s*/, "–"))}` : "";
  return `<li><div class="t">${name}</div><div class="meta"><span>${level}${grades}</span><span>${esc(a.Address || "")}</span></div></li>`;
}

function schools(year, el, mid, high) {

  // Signal Mountain and Lookout Valley run one school for grades 6 to 12.
  const shared = mid?.Address && mid.Address === high?.Address;
  const rows = [schoolRow("Elementary", el), shared ? schoolRow("Middle and high", high) : schoolRow("Middle", mid) + schoolRow("High", high)].join("");
  return `<section class="section"><h2>Your zoned schools</h2>
    ${rows ? `<ul class="row-list">${rows}</ul>
      <p class="note">Hamilton County Schools zones for the ${esc(year || "current")} school year. The district also runs magnet and choice schools you can apply to.</p>`
      : `<p class="quiet">The school zone lookup didn't answer. Try again in a minute.</p>`}
  </section>`;
}

function cap(s) {
  s = String(s || "").trim();
  return s ? s[0].toUpperCase() + s.slice(1) : s;
}

// Builders often pull one permit per unit. Group same work on the same street into one row.
function permitGroups(features) {
  const groups = new Map();
  for (const f of features) {
    const a = f.attributes;
    const street = String(a.originaladdress1 || "").replace(/^\d+[A-Z]?\s+/, "").replace(/\s+(STE|UNIT|APT|#)?\s*\d+$/i, "").trim();
    const what = cap(a.description || a.permitclassmapped || "Permit");
    const key = what.toLowerCase() + "|" + street;
    if (!groups.has(key)) groups.set(key, { what, street, first: a, n: 0 });
    groups.get(key).n += 1;
  }
  return [...groups.values()];
}

function permitRow(g) {
  const a = g.first;
  const when = a.applieddate ? new Date(a.applieddate).toLocaleDateString("en-US", { month: "short", day: "numeric" }) : "";
  const where = g.n > 1 ? `${g.n} permits on ${cap(g.street.toLowerCase())}` : esc(a.originaladdress1 || "");
  return `<li><div class="t clamp">${esc(g.what)}</div>
    <div class="meta"><span>${where}</span><span>${when}</span>
    ${a.statuscurrentmapped ? `<span class="tag">${esc(a.statuscurrentmapped)}</span>` : ""}</div></li>`;
}

function zoningRow(a) {
  const link = a.DocumentLink && /^https?:/.test(a.DocumentLink) ? `<a href="${esc(a.DocumentLink)}">Case file</a>` : "";
  const zone = a.ZONE ? `, rezoned to ${esc(a.ZONE)}` : "";
  const meta = (a.COND ? `<span class="tag">With conditions</span>` : "") + link;
  return `<li><div class="t">Case ${esc(a.CASE_NUM)}${zone}</div>
    ${meta ? `<div class="meta">${meta}</div>` : ""}</li>`;
}

function drawMap(pt, permits, zoning, rentals) {
  if (map) map.remove();
  map = L.map("map", { scrollWheelZoom: false }).setView([pt.y, pt.x], 16);
  L.tileLayer("https://tile.openstreetmap.org/{z}/{x}/{y}.png", {
    maxZoom: 19, attribution: '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors',
  }).addTo(map);
  const css = getComputedStyle(document.documentElement);
  const cityC = css.getPropertyValue("--city").trim(), countyC = css.getPropertyValue("--county").trim();
  L.circle([pt.y, pt.x], { radius: QUARTER_MILE, color: "#17232a", weight: 1.5, fill: false, dashArray: "4 4" }).addTo(map);
  for (const f of zoning) {
    const rings = (f.geometry?.rings || []).map((r) => r.map(([x, y]) => [y, x]));
    L.polygon(rings, { color: countyC, weight: 2, fillOpacity: 0.12 }).bindPopup(`Zoning case ${esc(f.attributes.CASE_NUM)}`).addTo(map);
  }
  for (const f of rentals) {
    if (f.geometry) L.circleMarker([f.geometry.y, f.geometry.x], { radius: 4, color: "#5a6970", weight: 1, fillOpacity: 0.6 })
      .bindPopup(`Short-term rental: ${esc(f.attributes.Address || "")}`).addTo(map);
  }
  for (const f of permits) {
    if (f.geometry) L.circleMarker([f.geometry.y, f.geometry.x], { radius: 6, color: cityC, weight: 2, fillOpacity: 0.5 })
      .bindPopup(`${esc(f.attributes.description || "Permit")}<br>${esc(f.attributes.originaladdress1 || "")}`).addTo(map);
  }
  L.marker([pt.y, pt.x]).addTo(map);
}

async function lookup(text) {
  out.innerHTML = `<p class="loading matched">Looking up ${esc(text)}…</p>`;
  let pt;
  try {
    pt = await geocode(text);
  } catch {
    out.innerHTML = `<p class="empty">The address service didn't answer. Try again in a minute.</p>`;
    return;
  }
  if (!pt) {
    out.innerHTML = `<p class="empty">No match for that address. Add a street number and city, like “101 E 11th St, Chattanooga”.</p>`;
    return;
  }
  if (pt.county && !/hamilton/i.test(pt.county)) {
    out.innerHTML = `<p class="empty">${esc(pt.label)} is outside Hamilton County.</p>`;
    return;
  }

  const reps = await repsReady;
  const layers = reps.layers || {};
  const at = (url, outFields) => url
    ? near(url, pt, { outFields, returnGeometry: false }).then((j) => j.features?.[0]?.attributes || null).catch(() => null)
    : Promise.resolve(null);
  const SCHOOL = "School,Address,Grades,URL";

  const [meetings, council, board, el, mid, high, house, senate, cong, permits, zoning, rentals] = await Promise.all([
    loadJSON("data/meetings.json").catch(() => ({ meetings: [] })),
    near(LAYERS.council, pt, { outFields: "COUNCIL,REP_COUNCIL", returnGeometry: false }).catch(() => null),
    at(layers.board, "COMMISSION,SCHOOLBOARD"),
    at(layers.elementary, SCHOOL), at(layers.middle, SCHOOL), at(layers.high, SCHOOL),
    at(layers.state_house, "BASENAME"), at(layers.state_senate, "BASENAME"), at(layers.us_house, "BASENAME"),
    near(LAYERS.permits, pt, { distance: QUARTER_MILE, units: "esriSRUnit_Meter", returnGeometry: true,
      where: `applieddate >= DATE '${since(180)}'`, orderByFields: "applieddate DESC", resultRecordCount: 200,
      outFields: "permitnum,description,applieddate,originaladdress1,permitclassmapped,statuscurrentmapped" }).catch(() => null),
    near(LAYERS.zoning, pt, { distance: QUARTER_MILE, units: "esriSRUnit_Meter", returnGeometry: true,
      outFields: "CASE_NUM,ZONE,COND,DocumentLink", resultRecordCount: 200 }).catch(() => null),
    near(LAYERS.rentals, pt, { distance: QUARTER_MILE, units: "esriSRUnit_Meter", returnGeometry: true,
      outFields: "Address", resultRecordCount: 500 }).catch(() => null),
  ]);

  const cd = council?.features?.[0]?.attributes?.COUNCIL;
  const kd = board?.COMMISSION, sd = board?.SCHOOLBOARD;
  const byDistrict = (list, d) => d ? (list || []).find((r) => String(r.district) === String(d)) : null;

  const upcoming = cd ? meetings.meetings
    .filter((m) => m.gov === "city" && daysFromToday(m.date) >= 0)
    .flatMap((m) => m.items.filter((i) => String(i.district) === String(cd)).map((i) => ({ ...i, date: m.date }))) : [];

  const P = permits?.features || [], Z = zoning?.features || [], R = rentals?.features || [];
  Z.sort((a, b) => String(b.attributes.CASE_NUM).localeCompare(String(a.attributes.CASE_NUM)));

  const u = new URL(location.href);
  u.searchParams.set("a", text);
  history.replaceState(null, "", u);

  out.innerHTML = `
    <p class="matched reveal">${esc(pt.label)}</p>
    <div class="reps">
      ${cityCard(cd, byDistrict(reps.city, cd))}
      ${countyCard(kd, byDistrict(reps.county, kd))}
      ${boardCard(sd, byDistrict(reps.school_board, sd), reps.board_group)}
    </div>
    ${lawmakers(reps, house?.BASENAME, senate?.BASENAME, cong?.BASENAME)}
    ${cd ? `<section class="section"><h2>Coming up in District ${cd}</h2>
      ${upcoming.length ? `<ul class="row-list">${upcoming.map((i) => `<li><div class="t">${esc(i.plain)}</div>
        <div class="meta"><span>${dayLabel(i.date, { weekday: "short", month: "short", day: "numeric" })}</span>${i.tag ? `<span class="tag">${esc(i.tag)}</span>` : ""}${money(i.money) ? `<b>${money(i.money)}</b>` : ""}</div></li>`).join("")}</ul>`
        : `<p class="quiet">Nothing on the next council agendas names District ${cd}. <a href="meetings.html?gov=city">See all council items.</a></p>`}
    </section>` : ""}
    ${schools(layers.zone_year, el, mid, high)}
    <section class="section near"><h2>Within a quarter mile</h2>
      ${cd ? "" : `<p class="note">Building permits, zoning cases and short-term rentals come from the City of Chattanooga, so they stop at city limits.</p>`}
      <div class="stats"${cd ? "" : " hidden"}>
        <div class="stat"><b>${P.length}</b><span>building permits, last 6 months</span></div>
        <div class="stat"><b>${Z.length}</b><span>zoning cases on record</span></div>
        <div class="stat"><b>${R.length}</b><span>short-term rentals</span></div>
      </div>
      <div id="map" role="img" aria-label="Map of permits, zoning cases and rentals near ${esc(pt.label)}"></div>
      ${P.length ? `<h3>Recent building permits</h3><ul class="row-list">${permitGroups(P).slice(0, 8).map(permitRow).join("")}</ul>` : ""}
      ${Z.length ? `<h3>Zoning cases</h3><ul class="row-list">${Z.slice(0, 6).map((f) => zoningRow(f.attributes)).join("")}</ul>` : ""}
    </section>`;
  if (window.L) drawMap(pt, P, Z, R);
}

document.getElementById("lookup").addEventListener("submit", (e) => {
  e.preventDefault();
  const v = document.getElementById("addr").value.trim();
  if (v) lookup(v);
});

const start = new URLSearchParams(location.search).get("a");
if (start) {
  document.getElementById("addr").value = start;
  lookup(start);
}
