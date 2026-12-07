#!/usr/bin/env python3
"""Build site/data/documents.json from the civic-catalog crawl.

Each document gets a readable title, its government, a plain kind, a year
and the page it was found on. The browser searches this file directly.
"""
import csv, json, os, re, sys, urllib.parse
from collections import Counter

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "..", "site", "data", "documents.json")
SRC = os.environ.get("INVENTORY", os.path.expanduser("~/civic-catalog/data/inventory/documents.csv"))

# Kind rules run in order; the first match wins. Each tests title + page + url.
KINDS = [
    ("Agendas", r"\bagenda"),
    ("Minutes", r"\bminutes\b|minute book"),
    ("Laws and resolutions", r"ordinances? & resolutions|\bordinance\b|\bresolution\b|^\d{4,5}\s|rules of operation"),
    ("Budgets", r"budget|cabr|\bpafr\b|capital improvement"),
    ("Financial reports", r"annual comprehensive financial|\bacfr\b|\bcafr\b|financial (report|statement|update)|debt service|discretionary spending"),
    ("Audits", r"\baudit|\bpar ?\d|post audit"),
    ("Public notices", r"notice|hearing"),
    ("Court dockets", r"docket"),
    ("Elections", r"election|ballot|candidate|campaign financ|precinct|voter"),
    ("News releases", r"press release|media release|comunicado|newsroom|/media/"),
    ("Jobs and pay", r"job description|pay plan|salary|classification"),
    ("Forms and applications", r"\bform\b|application|checklist|permit"),
    ("Plans and studies", r"\bplan\b|study|report|assessment|strategy"),
]
KIND_RX = [(k, re.compile(rx, re.I)) for k, rx in KINDS]
JUNK_TEXT = re.compile(r"^(here|link|click here|pdf|pdf format|download|view|more|read more|\(pdf\)|this|website)$", re.I)


def title_from_url(url):
    name = urllib.parse.unquote(url.rsplit("/", 1)[-1])
    name = re.sub(r"\.[A-Za-z0-9]{2,5}$", "", name)
    name = name.replace("-20", " ").replace("_", " ").replace("-", " ")
    return " ".join(name.split())


def clean_title(text, url):
    t = " ".join((text or "").split())
    t = re.sub(r"\s*\((pdf|PDF)( Format)?\)\s*$", "", t)
    if not t or JUNK_TEXT.match(t) or len(t) < 4:
        t = title_from_url(url)
    return t[:160]


def kind_of(title, page, url):

    # The document's own name decides first; the page it sits on is the fallback.
    for blob in (f"{title} | {urllib.parse.unquote(url)}", page):
        for k, rx in KIND_RX:
            if rx.search(blob):
                return k
    return "Other"


def main():
    rows = list(csv.DictReader(open(SRC)))
    docs = []
    for r in rows:
        if r["government"] not in ("city", "county"):
            continue
        title = clean_title(r["link_text"], r["url"])
        page = (r["found_on_title"] or "").replace(" | Chattanooga.gov", "").replace(" - Hamilton County Government", "").strip()
        years = [int(y) for y in r["years"].split("-") if y]
        docs.append({
            "t": title,
            "u": r["url"],
            "g": r["government"],
            "k": kind_of(title, page, r["url"]),
            "y": max(years) if years else None,
            "p": page[:80],
            "f": r["ext"].lower(),
        })
    docs.sort(key=lambda d: (-(d["y"] or 0), d["t"].lower()))
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    with open(OUT, "w") as f:
        json.dump({"built": os.environ.get("BUILT_AT", ""), "docs": docs}, f, separators=(",", ":"))
    c = Counter((d["g"], d["k"]) for d in docs)
    print(len(docs), "documents,", os.path.getsize(OUT) // 1024, "KB")
    for (g, k), n in sorted(c.items()):
        print(f"  {g:6} {k:24} {n}")
    assert len(docs) > 10000, "document count fell; check the crawl"


if __name__ == "__main__":
    sys.exit(main())
