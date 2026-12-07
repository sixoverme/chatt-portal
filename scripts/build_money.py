#!/usr/bin/env python3
"""Build site/data/money.json: the city General Fund budget by department and year.

Source is the city's Open Budget expenses file on ArcGIS (budgeted, not spent).
"""
import csv, io, json, os, sys, urllib.request
from collections import defaultdict
from datetime import datetime

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "..", "site", "data", "money.json")
ITEM = "https://www.arcgis.com/sharing/rest/content/items/27493c2775e2477cb4d7a77e104f6bcf/data"
LOCAL = os.path.expanduser("~/Desktop/journo-engine/cities/chattanooga/data/expenses.csv")


def load():
    try:
        req = urllib.request.Request(ITEM, headers={"User-Agent": "chatt-portal/0.1"})
        raw = urllib.request.urlopen(req, timeout=90).read().decode("utf-8-sig")
        return list(csv.DictReader(io.StringIO(raw))), ITEM
    except Exception as e:
        print("download failed, using local copy:", e)
        return list(csv.DictReader(open(LOCAL, encoding="utf-8-sig"))), LOCAL


def num(s):
    s = (s or "").strip().replace(",", "").replace("$", "")
    if s.startswith("(") and s.endswith(")"):
        s = "-" + s[1:-1]
    return float(s or 0)


def main():
    rows, src = load()
    by_year = defaultdict(float)
    dept_year = defaultdict(lambda: defaultdict(float))
    prog = defaultdict(lambda: defaultdict(float))
    service_of = {}
    for r in rows:
        y = int(r["Fiscal Year"])
        v = num(r["Approved Amount"])
        d = r["Department"].strip()
        by_year[y] += v
        dept_year[d][y] += v
        service_of[d] = r["Service"].strip()
        prog[(y, d)][r["Program"].strip()] += v
    latest = max(by_year)
    depts = []
    for d, ys in dept_year.items():
        if ys.get(latest, 0) <= 0:
            continue
        programs = sorted(prog[(latest, d)].items(), key=lambda kv: -kv[1])
        depts.append({"name": d, "service": service_of[d],
                      "years": {str(y): round(v) for y, v in sorted(ys.items())},
                      "programs": [{"name": p, "amount": round(v)} for p, v in programs if v > 0]})
    depts.sort(key=lambda d: -d["years"][str(latest)])
    out = {"built": datetime.now().isoformat(timespec="minutes"), "source": ITEM, "latest": latest,
           "totals": {str(y): round(v) for y, v in sorted(by_year.items())}, "departments": depts}
    with open(OUT, "w") as f:
        json.dump(out, f, separators=(",", ":"))

    # The departments must add back to the year's total.
    assert abs(sum(d["years"][str(latest)] for d in depts) - out["totals"][str(latest)]) < 5
    print(f"FY{latest} General Fund ${out['totals'][str(latest)]:,} across {len(depts)} departments; source {src}")
    for d in depts[:6]:
        print(f"  {d['name'][:40]:40} ${d['years'][str(latest)]:>12,}")


if __name__ == "__main__":
    sys.exit(main())
