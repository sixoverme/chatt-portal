#!/usr/bin/env python3
"""Build site/data/county_records.json: every county resolution and set of minutes.

The county only offers these through a search form. Here they become one
browsable list with plain titles and direct PDF links.
"""
import json, os, re, sqlite3, sys
from collections import Counter

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "..", "site", "data", "county_records.json")
DB = os.environ.get("COUNTY_DB", os.path.expanduser("~/Desktop/journo-engine/cities/hamilton-county/data/county.db"))
PDF = "http://resolutions.hamiltontn.gov/resolutions/{year}/{num}.pdf"

SMALL = {"a", "an", "and", "as", "at", "by", "for", "from", "in", "into", "of", "on", "or", "the", "to", "with", "upon", "under"}
KEEP_UPPER = re.compile(r"^(?:[A-Z]{1,3}-?\d+[A-Z]?|[IVX]+|LLC|LP|USA|TN|TDOT|TVA|EPB|HCDE|UTC|ARPA|CARES|IDB|PILOT|EMS|RPA|CDBG|HUD|FY\d*|PUD|WWTA|ADA|GIS|II|III|IV|\d[\w-]*)$")


def title_case(s):
    words = s.split()
    out = []
    for i, w in enumerate(words):
        core = re.sub(r"[^\w-]", "", w)
        if KEEP_UPPER.match(core):
            out.append(w)
        elif i and core.lower() in SMALL:
            out.append(w.lower())
        else:
            out.append(w[:1].upper() + w[1:].lower())
    return " ".join(out)


def res_title(text):
    t = re.sub(r"^RESOLUTION NO\.?\s*\S+\s*", "", text.strip(), flags=re.I)
    t = re.sub(r"^A RESOLUTION\s+", "", t, flags=re.I)
    t = title_case(t)
    t = t[:1].upper() + t[1:]
    return t if len(t) <= 220 else t[:220].rsplit(" ", 1)[0] + "…"


def res_year(num, date):
    m = re.match(r"(\d{1,2})(\d{2})-", num)
    return 2000 + int(m.group(2)) if m else int(date[:4])


def main():
    con = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
    recs = []
    for date, action, mtype, idx, text, has_res in con.execute(
            "select date, action, meeting_type, index_number, text, has_resolution from resolutions "
            "where kind='resolution' order by date desc, index_number"):
        num = re.sub(r"\s+", "", idx or "")
        if not re.match(r"^\d{3,4}-\d+[A-Za-z]?$", num):
            continue
        recs.append({
            "n": num,
            "d": date,
            "t": res_title(text),
            "a": (action or "").title(),
            "u": PDF.format(year=res_year(num, date), num=num) if has_res else "",
        })
    minutes = [{"d": d, "t": t or "Commission minutes", "u": u}
               for d, t, u in con.execute("select date, title, url from documents where kind='minutes' order by date desc")]
    with open(OUT, "w") as f:
        json.dump({"resolutions": recs, "minutes": minutes}, f, separators=(",", ":"))
    print(len(recs), "resolutions,", len(minutes), "minutes,", os.path.getsize(OUT) // 1024, "KB")
    print(Counter(r["a"] for r in recs).most_common(6))
    print(sum(1 for r in recs if r["u"]), "with PDF links")
    for r in recs[:3]:
        print(" ", r)
    assert len(recs) > 7000, "resolution count fell"


if __name__ == "__main__":
    sys.exit(main())
