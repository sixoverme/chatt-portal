#!/usr/bin/env python3
"""Build site/data/reps.json: everyone who represents a Hamilton County address, plus the district layers to look them up."""
import html, json, os, re, sys, urllib.parse, urllib.request
from datetime import datetime

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "..", "site", "data", "reps.json")
UA = "Mozilla/5.0 (X11; Linux x86_64) chatt-portal/0.1"
PHONE = re.compile(r"\(?\b(\d{3})\)?[ .-](\d{3})-(\d{4})\b")


def fetch(url):
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=40) as r:
        return r.read().decode("utf-8", "replace")


def text_lines(page):
    page = re.sub(r"(?is)<(script|style)[^>]*>.*?</\1>", "", page)
    t = html.unescape(re.sub(r"<[^>]+>", "\n", page))
    return [" ".join(l.split()) for l in t.splitlines() if l.strip()]


def county():
    url = "https://www.hamiltontn.gov/CountyCommission_Committees.aspx"
    lines = text_lines(fetch(url))
    names = {}
    for i, l in enumerate(lines):
        m = re.match(r"^District (\d{1,2}) Commissioner$", l)
        if m and i + 1 < len(lines):
            names[int(m.group(1))] = re.sub(r",\s*(Chairman|Chairman Pro-Tempore|Vice Chair).*$", "", lines[i + 1]).strip()
    reps = []
    for d in range(1, 12):
        page_url = f"https://www.hamiltontn.gov/District{d}.aspx"
        lines = text_lines(fetch(page_url))
        phone_line = next((l for l in lines if l.lower().startswith("phone number")), "")
        m = PHONE.search(phone_line)
        phone = f"{m.group(1)}-{m.group(2)}-{m.group(3)}" if m else "423-209-7200"
        reps.append({"district": d, "name": names.get(d, ""), "phone": phone, "shared_phone": phone == "423-209-7200",
                     "page": page_url, "email_form": f"https://www.hamiltontn.gov/Commission_EmailForm.aspx?ID={d}"})
    return reps


def city():
    url = "https://chattanooga.gov/government/city-council"
    page = fetch(url)
    lines = text_lines(page)
    reps = {}
    for l in lines:
        m = re.match(r"^District (\d) - (.+)$", l)
        if m:
            reps[int(m.group(1))] = {"district": int(m.group(1)), "name": m.group(2).strip(), "page": url, "phone": ""}

    # Each member's tel: link sits just before that member's bio, which names them.
    flat = html.unescape(re.sub(r"<[^>]+>", " ", re.sub(r'<a[^>]*href="tel:\+1(\d{10})"[^>]*>', r" TEL\1 ", page)))
    for m in re.finditer(r"TEL(\d{10})", flat):
        tail = flat[m.end():m.end() + 2500]
        first = None
        for r in reps.values():
            last = r["name"].split()[-1]
            pos = tail.find(last)
            if pos >= 0 and (first is None or pos < first[0]):
                first = (pos, r)
        n = m.group(1)
        if first and not first[1]["phone"] and n != "4236437170":
            first[1]["phone"] = f"{n[:3]}-{n[3:6]}-{n[6:]}"
    return [reps[k] for k in sorted(reps)]


BOARD_PAGE = "https://hcde.org/hamilton-county-board-of-education/"
BOARD_GROUP = "hcdeboardmembers@hcde.org"


def school_board():
    page = re.sub(r'<a[^>]*href="mailto:([^"]*)"[^>]*>', r"\nMAIL:\1\n", fetch(BOARD_PAGE))
    lines = text_lines(page)
    reps, cur = {}, None
    for i, l in enumerate(lines):
        m = re.match(r"^(?:[\w -]+-\s*)?District (\d{1,2})$", l)
        if m and i + 1 < len(lines):
            name = re.sub(r"^(Mr|Ms|Mrs|Dr)\.?\s+", "", lines[i + 1]).strip()
            cur = reps[int(m.group(1))] = {"district": int(m.group(1)), "name": name, "email": "", "page": BOARD_PAGE}
        elif l.startswith("MAIL:") and cur:
            cur["email"], cur = l[5:].strip().lower(), None
    assert sorted(reps) == list(range(1, 12)) and all(r["name"] for r in reps.values()), f"board roster changed: {reps}"
    return [reps[d] for d in range(1, 12)]


COUNTY_ORG = "TjrClvJQbQV0xc6q"
TIGER = "https://tigerweb.geo.census.gov/arcgis/rest/services/TIGERweb/Legislative/MapServer"
COUNTY_BOX = "-85.53,34.98,-84.94,35.46"
CITY_HALL = "-85.3074,35.0435"


def query(layer, **params):
    params = {"geometryType": "esriGeometryPoint", "inSR": 4326, "spatialRel": "esriSpatialRelIntersects",
              "returnGeometry": "false", "f": "json", **params}
    d = json.loads(fetch(f"{layer}/query?" + urllib.parse.urlencode(params)))
    assert "error" not in d, f"{layer}: {d['error']}"
    return [f["attributes"] for f in d["features"]]


def county_layers():
    """The county's newest School Board and school zone services. Zone services are republished each school year."""
    search = json.loads(fetch("https://www.arcgis.com/sharing/rest/search?" + urllib.parse.urlencode({
        "f": "json", "num": 100, "sortField": "created", "sortOrder": "desc",
        "q": f'orgid:{COUNTY_ORG} AND type:"Feature Service" AND access:public'})))
    want = {"board": r"School Board Districts", "elementary": r"Elementary\s*(School\s*)?Zones", "middle": r"Middle\s*(School\s*)?Zones",
            "high": r"High\s*(School\s*)?Zones"}
    found = {}
    for item in search["results"]:
        for key, pat in want.items():
            if key not in found and re.fullmatch(pat + r"(\s+\d.*)?", item["title"].strip(), re.I):
                found[key] = item
    assert set(found) == set(want), f"missing county layers: {set(want) - set(found)}"
    layers = {}
    for key, item in found.items():
        service = json.loads(fetch(item["url"] + "?f=json"))
        url = f"{item['url']}/{service['layers'][0]['id']}"
        field = "SCHOOLBOARD" if key == "board" else "School"
        hit = query(url, geometry=CITY_HALL, outFields=field)
        assert hit and hit[0].get(field), f"{key} layer has no {field} at City Hall"
        layers[key] = url
    made = datetime.fromtimestamp(found["elementary"]["created"] / 1000)
    start = made.year if made.month >= 4 else made.year - 1
    layers["zone_year"] = f"{start}–{str(start + 1)[2:]}"
    return layers


def legislative_layers():
    """Census TIGERweb renumbers its layers each year, so pick the newest by name."""
    names = {l["name"]: l["id"] for l in json.loads(fetch(TIGER + "?f=json"))["layers"]}
    def newest(pat):
        hits = [(int(m.group(1)), i) for n, i in names.items() if (m := re.fullmatch(pat, n))]
        assert hits, f"no TIGERweb layer like {pat}"
        return f"{TIGER}/{max(hits)[1]}"
    return {"us_house": newest(r"(\d+)\w\w Congressional Districts"),
            "state_senate": newest(r"(\d{4}) State Legislative Districts - Upper"),
            "state_house": newest(r"(\d{4}) State Legislative Districts - Lower")}


def districts_in_county(layer):
    rows = query(layer, geometry=COUNTY_BOX, geometryType="esriGeometryEnvelope", where="STATE='47'", outFields="BASENAME")
    return sorted({int(r["BASENAME"]) for r in rows if r["BASENAME"].isdigit()})


def legislator(chamber, d):
    url = f"https://wapp.capitol.tn.gov/apps/LegislatorInfo/member?district={chamber}{d}"
    page = fetch(url)
    lines = text_lines(page)
    title = "Representative" if chamber == "h" else "Senator"
    name = next((l[len(title) + 1:] for l in lines if l.startswith(title + " ")), "")
    phone = next((m for l in lines if l.startswith("Phone:") and (m := PHONE.search(l))), None)
    email = re.search(r'href=.mailto:([^"\']+)', page)
    return {"district": d, "name": name.strip(), "page": url, "email": email.group(1) if email else "",
            "phone": f"{phone.group(1)}-{phone.group(2)}-{phone.group(3)}" if phone else ""}


def state_lawmakers(layers):
    out = {}
    for key, chamber in (("state_house", "h"), ("state_senate", "s")):
        out[key] = [r for d in districts_in_county(layers[key]) if (r := legislator(chamber, d))["name"]]
        assert out[key], f"no {key} members found"
    return out


def congress(layers):
    people = json.loads(fetch("https://unitedstates.github.io/congress-legislators/legislators-current.json"))
    ours = set(districts_in_county(layers["us_house"]))
    house, senate = [], []
    for p in people:
        t = p["terms"][-1]
        if t["state"] != "TN":
            continue
        n = p["name"]
        rep = {"name": f"{n.get('nickname') or n['first']} {n['last']}", "phone": t.get("phone", ""),
               "page": t.get("contact_form") or t.get("url", "")}
        if t["type"] == "sen":
            senate.append(rep)
        elif t.get("district") in ours:
            house.append({"district": t["district"], **rep})
    assert house and len(senate) == 2, "Tennessee delegation looks wrong"
    return {"us_house": sorted(house, key=lambda r: r["district"]), "us_senate": senate}


def keep_old(old, keys, build):
    """A new source that fails keeps yesterday's values instead of failing the whole file."""
    try:
        return build()
    except Exception as e:
        print(f"kept old {', '.join(keys)}: {e}")
        return {k: old[k] for k in keys if k in old}


LEDGER = "https://commission.chattanoogamapped.com/data/ledger.csv"


def dashboard_keys():
    """Map district -> the commission dashboard's commissioner key for the latest fiscal year."""
    import csv, io
    try:
        rows = list(csv.DictReader(io.StringIO(fetch(LEDGER))))
    except Exception as e:
        print("dashboard ledger unavailable:", e)
        return {}
    latest = max(int(r["fiscal_year"]) for r in rows)
    return {int(r["district"]): r["commissioner"] for r in rows if int(r["fiscal_year"]) == latest}


def main():
    c = county()
    keys = dashboard_keys()
    for r in c:
        k = keys.get(r["district"])
        r["spending"] = f"https://commission.chattanoogamapped.com/?cm={r['district']}:{urllib.parse.quote(k)}" if k else "https://commission.chattanoogamapped.com/"
    y = city()
    old = json.load(open(OUT)) if os.path.exists(OUT) else {}
    out = {"built": datetime.now().isoformat(timespec="minutes"), "county": c, "city": y,
           "city_voicemail": "423-643-7170", "county_office": "423-209-7200", "board_group": BOARD_GROUP}
    out.update(keep_old(old, ["school_board"], lambda: {"school_board": school_board()}))
    layers = {**keep_old(old.get("layers", {}), ["board", "elementary", "middle", "high", "zone_year"], county_layers),
              **keep_old(old.get("layers", {}), ["us_house", "state_senate", "state_house"], legislative_layers)}
    out["layers"] = layers
    out.update(keep_old(old, ["state_house", "state_senate"], lambda: state_lawmakers(layers)))
    out.update(keep_old(old, ["us_house", "us_senate"], lambda: congress(layers)))
    with open(OUT, "w") as f:
        json.dump(out, f, indent=1)
    for r in c:
        print("county", r["district"], r["name"], r["phone"])
    for r in y:
        print("city", r["district"], r["name"], r["phone"])
    for key in ("school_board", "state_house", "state_senate", "us_house", "us_senate"):
        for r in out.get(key, []):
            print(key, r.get("district", ""), r["name"], r.get("phone") or r.get("email", ""))
    print("layers", json.dumps(layers, indent=1))
    assert len(c) == 11 and len(y) == 9
    assert all(r["name"] for r in c), "missing a commissioner name"
    assert len({r["phone"] for r in y if r["phone"]}) == 9, "city phones did not map one per member"


if __name__ == "__main__":
    sys.exit(main())
