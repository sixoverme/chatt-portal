#!/usr/bin/env python3
"""Build site/data/meetings.json: upcoming and latest meetings for council and commission.

Reads the county's agenda PDFs and meeting calendar, and the city's newest
council agenda PDF (which also carries next week's proposed items).
"""
import json, os, re, subprocess, sys, urllib.parse, urllib.request
from datetime import date, datetime

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "..", "site", "data", "meetings.json")
UA = "Mozilla/5.0 (X11; Linux x86_64) chatt-portal/0.1"

COUNTY_AGENDAS = {
    "Regular Meeting": "https://www.hamiltontn.gov/Agendas/Regular%20Meeting.pdf",
    "Agenda Session": "https://www.hamiltontn.gov/Agendas/Agenda%20Session.pdf",
    "Special Called Meeting": "https://www.hamiltontn.gov/Agendas/Special%20Called%20Meeting%20Agenda.pdf",
    "Recessed Meeting": "https://www.hamiltontn.gov/Agendas/Recessed%20Current%20Agenda.pdf",
}
COUNTY_CALENDAR = "https://www.hamiltontn.gov/pdf/commission/{year}%20Commission%20Calendar.pdf"
CITY_LIST = "https://chattanooga.gov/stay-informed/council-agendas-minutes"
VIDEO = {
    "county": "https://www.youtube.com/@HamiltonCountyTN/streams",
    "city": "https://www.youtube.com/@chattanoogacitycouncil8743/streams",
}
MONTHS = "JANUARY|FEBRUARY|MARCH|APRIL|MAY|JUNE|JULY|AUGUST|SEPTEMBER|OCTOBER|NOVEMBER|DECEMBER"


def fetch(url, binary=False, timeout=60):
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        data = r.read()
    return data if binary else data.decode("utf-8", "replace")


def pdf_text(url):
    raw = fetch(url, binary=True)
    if not raw.startswith(b"%PDF"):
        return None
    p = subprocess.run(["pdftotext", "-layout", "-", "-"], input=raw, capture_output=True)
    txt = p.stdout.decode("utf-8", "replace")

    # City PDFs separate words with zero-width spaces. Replace them; never strip.
    txt = re.sub(r"[​‌‍﻿]", " ", txt)
    return re.sub(r"(?<=\S)  +(?=\S)", " ", txt)


def money(text):
    best = 0.0
    for m in re.finditer(r"\$\s?(\d[\d,]*(?:\.\d+)?)\s*(million|billion)?", text or "", re.I):
        v = float(m.group(1).replace(",", "") or 0)
        if m.group(2):
            v *= 1e6 if m.group(2).lower() == "million" else 1e9
        best = max(best, v)
    return best


TAGS = [
    ("Rezoning", r"rezon|special permit|planned unit|zoning ordinance|lift condition"),
    ("District fund", r"travel discretionary monies|council districts? to support|discretionary funding"),
    ("Contract or purchase", r"\bcontract\b|\bbid\b|purchase|agreement|blanket"),
    ("Grant", r"\bgrant\b"),
    ("Budget", r"\bbudget\b|appropriat"),
    ("Property", r"quitclaim|convey|lease|easement|sale of|acquisition|surplus"),
    ("Appointment", r"appoint|reappoint|confirm"),
    ("Routine", r"notar|oaths|minutes|invocation"),
]


def tag_of(text):
    for t, rx in TAGS:
        if re.search(rx, text, re.I):
            return t
    return ""


def district_of(text):
    m = re.search(r"\(District (?:No\.\s*)?(\d{1,2})\)|District No\.\s*(\d{1,2})", text)
    return int(m.group(1) or m.group(2)) if m else None


VERBS = [
    ("authorizing", "Authorizes"), ("approving", "Approves"), ("to approve", "Approves"), ("making", "Makes"),
    ("confirming", "Confirms"), ("to confirm", "Confirms"), ("appropriating", "Appropriates"),
    ("amending", "Amends"), ("to amend", "Amends"), ("accepting", "Accepts"), ("to accept", "Accepts"),
    ("adopting", "Adopts"), ("to adopt", "Adopts"), ("establishing", "Establishes"), ("to establish", "Establishes"),
    ("repealing", "Repeals"), ("to repeal", "Repeals"), ("requesting", "Requests"), ("declaring", "Declares"),
    ("indicating", "Indicates"), ("to reappoint", "Reappoints"), ("to appoint", "Appoints"), ("closing", "Closes"),
    ("abandoning", "Abandons"), ("granting", "Grants"), ("awarding", "Awards"), ("ratifying", "Ratifies"),
]


def shorten(t, n=210):
    return t if len(t) <= n else t[:n].rsplit(" ", 1)[0].rstrip(",;:") + "…"


def plain(text):
    """A short, readable line for an agenda item. The full text stays alongside."""
    t = text

    # City rezoning: "2026-0134 Applicant (A Zone to B Zone). An ordinance ... located at ADDRESS, from ..."
    m = re.match(r"^(\d{4}-\d{4})\s+(.+?)\s+\(([^()]*?(?:to|Lift)[^()]*?)\)\.?\s+An ordinance.*?(?:located at|in the)\s+(.+?),?\s+from\s", t, re.I)
    if m:
        zones = re.sub(r"\s*(Residential|Commercial|Neighborhood|Mixed-Use|Corridor|Open Space)\s*", " ", m.group(3))
        zones = re.sub(r"\s*Zone\b", "", zones).strip()
        return shorten(f"Rezone {m.group(4)}: {' '.join(zones.split())}. Applicant {m.group(2).rstrip('.')}.")
    m = re.match(r"^(\d{4}-\d{4})\s+(.+?)\s+\((Lift Conditions)\)\.\s+An ordinance.*?(?:located at)\s+(.+?)\.", t, re.I)
    if m:
        return shorten(f"Lift zoning conditions at {m.group(4)}. Applicant {m.group(2).rstrip('.')}.")

    t = re.sub(r"^(A|An)\s+(Resolution|Ordinance)\s+", "", t, flags=re.I)
    for v, rep in VERBS:
        if t.lower().startswith(v + " "):
            t = rep + t[len(v):]
            break
    else:
        t = t[:1].upper() + t[1:]

    # Keep a second joined verb in step: "Approves and accept" -> "Approves and accepts".
    def agree(m):
        w = m.group(2)
        if w.endswith("ating"):
            w = w[:-3] + "es"
        elif w.endswith("ing"):
            w = w[:-3] + "s"
        elif not w.endswith("s"):
            w += "s"
        return f"{m.group(1)} and {w}"
    t = re.sub(r"^(\w+s) and (accept|adopt|approve|confirm|authorize|amend|appropriate|\w+ing)\b", agree, t)
    t = re.sub(r"the Administrator (?:for|of) the Department of ([A-Z][\w&,' ]+?) to\b", r"\1 to", t)
    t = re.sub(r",?\s*in substantially the form attached,?", "", t, flags=re.I)
    t = re.sub(r"\s*\((?:Added|Revised|Deferred)[^)]*\)\s*$", "", t)
    t = re.sub(r"\s*\(previously Resolution No\.[^)]*\)", "", t, flags=re.I)
    return shorten(t.strip())


def tidy(it):
    it["text"] = re.sub(r"\s+", " ", it["text"]).strip()
    it["plain"] = plain(it["text"])
    it["money"] = money(it["text"])
    it["tag"] = tag_of(it["text"])
    it["district"] = district_of(it["text"])
    return it


def parse_county(txt, url):
    """Return (meeting date, items) for the meeting a county agenda PDF covers."""
    heads = re.findall(r"(Agenda Session|Regular Meeting|Special Called Meeting|Recessed Meeting)[^:\n]*:\s*"
                       r"([A-Z][a-z]+ \d{1,2}, \d{4})", txt)
    dates = []
    for label, d in heads:
        try:
            dates.append((label, datetime.strptime(d, "%B %d, %Y").date()))
        except ValueError:
            pass
    if not dates:
        return None, []
    label, when = max(dates, key=lambda x: x[1])
    items, cur = [], None
    for line in txt.splitlines():
        m = re.match(r"^(Res\. No\.|Ord\. No\.|Ordinance No\.)\s*(\S+)\s+(.*)", line)
        if m:
            cur = {"number": f"{'Res.' if m.group(1).startswith('Res') else 'Ord.'} {m.group(2)}",
                   "text": m.group(3).strip()}
            items.append(cur)
        elif cur and line.startswith("    ") and line.strip():
            cur["text"] += " " + line.strip()
        else:
            cur = None
    return when, [tidy(i) for i in items]


def parse_city(txt):
    """One city PDF holds this week's agenda and next week's proposed agenda."""
    out, cur, section, when, proposed = {}, None, "", None, False
    for line in txt.splitlines():
        s = line.strip()
        if not s:
            cur = None
            continue
        dm = re.search(rf"\b({MONTHS}) (\d{{1,2}}), (\d{{4}})", s)
        if dm and s.upper() == s:
            when = datetime.strptime(f"{dm.group(1)} {dm.group(2)} {dm.group(3)}", "%B %d %Y").date()
            continue

        # Only the all-caps heading starts next week's list; "Next Week's Proposed Agenda Items" does not.
        if "PROPOSED AGENDA" in s:
            proposed = True
            continue
        if re.match(r"^(r?oposed )?(C|c)?ouncil Agenda for|^Page\s*\d+$|^[A-Z]$|^Last saved", s):
            continue
        rm = re.match(r"^([IVX]+|\d{1,2})\.\s+(.*)", s)
        if rm:
            section = rm.group(2).rstrip(":.").split(":")[0].strip()
            cur = None
            continue
        m = re.match(r"^([a-z]{1,2})\.\s+(.+)", s)
        if m and when:
            key = (when.isoformat(), proposed)
            cur = {"number": "", "section": section, "text": m.group(2)}
            out.setdefault(key, []).append(cur)
        elif cur and line.startswith("      "):
            cur["text"] += " " + s
        else:
            cur = None
    return {k: [tidy(i) for i in v] for k, v in out.items()}


COUNTY_TIME = ["5:00 PM"]


def county_calendar(year):
    try:
        txt = pdf_text(COUNTY_CALENDAR.format(year=year)) or ""
    except Exception:
        return []
    t = re.search(r"(\d{1,2}:\d{2})\s*([ap])\.?m\.?", txt, re.I)
    if t:
        COUNTY_TIME[0] = f"{t.group(1)} {t.group(2).upper()}M"
    days = []
    for m in re.finditer(r"([A-Z][a-z]+) (\d{1,2}), (\d{4})", txt):
        try:
            days.append(datetime.strptime(" ".join(m.groups()), "%B %d %Y").date())
        except ValueError:
            pass
    return sorted(set(days))


def city_agenda_urls():
    html = fetch(CITY_LIST)
    links = re.findall(r'href="([^"]+?(\d{2})-(\d{2})-(\d{4})[^"]*Council-Agenda[^"]*\.pdf)"', html)
    found = []
    for href, mm, dd, yyyy in links:
        try:
            found.append((date(int(yyyy), int(mm), int(dd)), urllib.parse.urljoin(CITY_LIST, href)))
        except ValueError:
            pass
    return sorted(set(found), reverse=True)


def main():
    today = date.today()
    meetings, health = [], []

    for label, url in COUNTY_AGENDAS.items():
        try:
            txt = pdf_text(url)
        except Exception as e:
            health.append(f"county {label}: {e}")
            continue
        if not txt:
            continue
        when, items = parse_county(txt, url)
        if when and items:
            meetings.append({"gov": "county", "body": "County Commission", "label": "Commission meeting",
                             "date": when.isoformat(), "packet": url, "video": VIDEO["county"],
                             "proposed": False, "items": items})

    cal = county_calendar(today.year) + county_calendar(today.year + 1)
    upcoming_county = [d for d in cal if d >= today]
    posted = {m["date"] for m in meetings if m["gov"] == "county"}
    for d in upcoming_county[:3]:
        if d.isoformat() not in posted:
            meetings.append({"gov": "county", "body": "County Commission", "label": "Commission meeting",
                             "date": d.isoformat(), "packet": "", "video": VIDEO["county"],
                             "proposed": False, "items": []})

    try:
        city_urls = city_agenda_urls()
    except Exception as e:
        city_urls = []
        health.append(f"city list: {e}")
    for when, url in city_urls[:2]:
        try:
            txt = pdf_text(url)
        except Exception as e:
            health.append(f"city {when}: {e}")
            continue
        body_txt = re.sub(r"Last saved on[^\n]*", "", txt or "")
        tm = re.search(r"(\d{1,2}:\d{2})\s*([AP])\.?M", body_txt, re.I)
        city_time = f"{tm.group(1)} {tm.group(2).upper()}M" if tm else ""
        for (d, proposed), items in parse_city(txt or "").items():
            if any(m["gov"] == "city" and m["date"] == d and not m["proposed"] for m in meetings) and proposed:
                continue
            meetings.append({"gov": "city", "body": "City Council", "label": "Next week, proposed" if proposed else "Council meeting",
                             "date": d, "time": city_time, "packet": url, "video": VIDEO["city"], "proposed": proposed, "items": items})

    for m in meetings:
        if m["gov"] == "county":
            m["time"] = COUNTY_TIME[0]

    # One entry per body and date; a real agenda beats a proposed one.
    best = {}
    for m in meetings:
        k = (m["gov"], m["date"])
        if k not in best or (best[k]["proposed"] and not m["proposed"]) or (len(m["items"]) > len(best[k]["items"]) and m["proposed"] == best[k]["proposed"]):
            best[k] = m
    meetings = sorted(best.values(), key=lambda m: m["date"])

    with open(OUT, "w") as f:
        json.dump({"built": datetime.now().isoformat(timespec="minutes"), "meetings": meetings, "health": health},
                  f, separators=(",", ":"))
    for m in meetings:
        print(m["date"], m["body"], m["label"], len(m["items"]), "items", m["packet"][-40:])
    assert any(m["items"] for m in meetings), "no agenda items read from either government"
    if health:
        print("health:", health)


if __name__ == "__main__":
    sys.exit(main())
