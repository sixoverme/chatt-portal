#!/usr/bin/env python3
"""Build site/data/catalog.json: tools, county bulk downloads and a city dataset snapshot.

The data page reads the city's open-data feed live; this snapshot is its fallback.
"""
import csv, html, json, os, re, sys, urllib.request
from datetime import datetime

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "..", "site", "data", "catalog.json")
UA = "Mozilla/5.0 (X11; Linux x86_64) chatt-portal/0.1"
DCAT = "https://data.chattanooga.gov/api/feed/dcat-us/1.1.json"
COUNTY_DL = "https://www.hamiltontn.gov/DownloadRecords.aspx"


def fetch(url):
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=60) as r:
        return r.read().decode("utf-8", "replace")


def first_sentence(s):
    s = re.sub(r"<[^>]+>", " ", html.unescape(s or ""))
    s = " ".join(s.split())
    m = re.match(r"(.{20,220}?[.!?])(\s|$)", s)
    return m.group(1) if m else s[:200]


def county_downloads():
    page = fetch(COUNTY_DL)
    page = re.sub(r"(?is)<(script|style)[^>]*>.*?</\1>", "", page)
    out = []
    for href, label, tail in re.findall(r'<a[^>]*href="([^"]+\.(?:zip|ZIP))"[^>]*>(.*?)</a>((?:(?!<a\s).){0,900})', page, re.S):
        label = " ".join(html.unescape(re.sub(r"<[^>]+>", " ", label)).split())
        upd = re.search(r"Last updated\s*([\d/]+)", re.sub(r"<[^>]+>", " ", tail))
        out.append({"gov": "county", "kind": "Download", "name": label.replace("Download ", ""),
                    "what": "Bulk data file (zip)", "url": href if href.startswith("http") else "https://www.hamiltontn.gov/" + href.lstrip("/"),
                    "updated": upd.group(1) if upd else ""})
    return out


def city_datasets():
    d = json.loads(fetch(DCAT))
    out = []
    for x in d.get("dataset", []):
        out.append({"gov": "city", "kind": "Dataset", "name": x.get("title", ""),
                    "what": first_sentence(x.get("description")), "url": x.get("landingPage", ""),
                    "updated": (x.get("modified") or "")[:10],
                    "formats": sorted({k.get("format", "") for k in x.get("distribution", []) if k.get("format")})})
    return out


def main():
    tools = list(csv.DictReader(open(os.path.join(HERE, "directory.csv"))))
    downloads = county_downloads()
    datasets = city_datasets()
    with open(OUT, "w") as f:
        json.dump({"built": datetime.now().isoformat(timespec="minutes"), "tools": tools,
                   "downloads": downloads, "datasets": datasets}, f, separators=(",", ":"))
    print(len(tools), "tools,", len(downloads), "county downloads,", len(datasets), "city datasets")
    for d in downloads:
        print("  ", d["name"], d["updated"], d["url"][-40:])
    assert len(datasets) > 50 and len(downloads) >= 3


if __name__ == "__main__":
    sys.exit(main())
