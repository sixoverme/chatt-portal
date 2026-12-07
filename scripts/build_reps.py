#!/usr/bin/env python3
"""Build site/data/reps.json: county commissioners and city council members with contact lines."""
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
    out = {"built": datetime.now().isoformat(timespec="minutes"), "county": c, "city": y,
           "city_voicemail": "423-643-7170", "county_office": "423-209-7200"}
    with open(OUT, "w") as f:
        json.dump(out, f, indent=1)
    for r in c:
        print("county", r["district"], r["name"], r["phone"])
    for r in y:
        print("city", r["district"], r["name"], r["phone"])
    assert len(c) == 11 and len(y) == 9
    assert all(r["name"] for r in c), "missing a commissioner name"
    assert len({r["phone"] for r in y if r["phone"]}) == 9, "city phones did not map one per member"


if __name__ == "__main__":
    sys.exit(main())
