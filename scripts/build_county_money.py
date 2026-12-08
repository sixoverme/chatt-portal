#!/usr/bin/env python3
"""Build site/data/county_money.json: the Hamilton County General Fund by area and department.

Source is the newest adopted budget PDF on the county Finance Division page.
The PDF only changes once a year, so the build skips the download when the
newest link matches the file already built.
"""
import html, json, os, re, subprocess, sys, tempfile, urllib.parse, urllib.request
from datetime import datetime

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "..", "site", "data", "county_money.json")
PAGE = "https://www.hamiltontn.gov/Division_Finance.aspx"
UA = {"User-Agent": "chatt-portal/0.1"}

# Bars use plain names; "county" keeps the budget's own name for the detail panel.
# The Unassigned Division is split into its four parts because its name says nothing.
GROUPS = {
    "SHERIFF": ("Sheriff", "Sheriff"),
    "PUBLIC WORKS DIVISION": ("Public Works and parks", "Public Works Division"),
    "INDEPENDENT OFFICES": ("Courts, clerks and elected offices", "Independent Offices"),
    "PUBLIC SAFETY DIVISION": ("EMS and public safety", "Public Safety Division"),
    "HEALTH AND SOCIAL SERVICES DIVISION": ("Health Department and social services", "Health and Social Services Division"),
    "FINANCE DIVISION": ("Finance and technology", "Finance Division"),
    "HUMAN RESOURCES DIVISION": ("Human Resources", "Human Resources Division"),
    "TRANSFERS": ("Debt payments and transfers", "Unassigned Division, transfers"),
    "DEPARTMENTS": ("Mayor, commission and countywide costs", "Unassigned Division, departments"),
    "CAPITAL OUTLAY": ("Vehicles, equipment and buildings", "Unassigned Division, capital outlay"),
    "SUPPORTED AGENCIES (UNASSIGNED)": ("Outside agencies", "Unassigned Division, supported agencies"),
}
UNASSIGNED_PARTS = {"TRANSFERS", "DEPARTMENTS", "CAPITAL OUTLAY", "SUPPORTED AGENCIES (UNASSIGNED)"}

KEEP_UPPER = {"EMS", "WIC", "HIV", "AIDS", "STD", "TB", "CASA", "ADA", "CARTA", "EEO", "GIS", "HCS", "CTE",
              "IV-D", "DHS", "BJA", "PAT", "TANF", "SETDD", "CFGC", "TMHCP", "HIA", "CHANT", "PLM", "III",
              "HD", "C/O", "IV", "(IV", "CEMPA", "CCC", "JC", "SCIP", "TBCEDP", "SPARK", "STARS", "HC", "RPA", "DP", "KVM", "II", "I", "(IV-D)"}
SMALL = {"and", "of", "for", "the", "to", "at", "on", "in", "a", "by"}


def get(url, binary=False):
    req = urllib.request.Request(url, headers=UA)
    raw = urllib.request.urlopen(req, timeout=180).read()
    return raw if binary else raw.decode("utf-8", "replace")


def newest_budget():
    page = get(PAGE)
    found = []
    for href, text in re.findall(r'href="([^"]*AdoptedBudgets/[^"]+\.pdf)"[^>]*>([^<]+)<', page, re.I):
        m = re.search(r"(20\d\d) Adopted Budget", text)
        if m:
            path = urllib.parse.quote(html.unescape(href), safe="/:%")
            found.append((int(m.group(1)), urllib.parse.urljoin(PAGE, path)))
    assert found, "no adopted budget links on the Finance Division page"
    return max(found)


def amount(s):
    s = s.strip()
    if s in ("-", ""):
        return 0
    neg = s.startswith("(")
    v = int(s.strip("()").replace(",", ""))
    return -v if neg else v


def title(name):
    name = re.sub(r"^C/O ", "", name).replace("&", " and ")
    words = []
    for i, w in enumerate(name.split()):
        if i and w.lower() in SMALL:
            words.append(w.lower())
            continue
        parts = re.split(r"([/-])", w)
        words.append("".join(p if p in "/-" else p.upper() if p.upper() in KEEP_UPPER else p[:1].upper() + p[1:].lower()
                             for p in parts))
    return " ".join(words).replace("Mcdonald", "McDonald")


NUM = r"(\(?[\d,]+\)?|-)"
ITEM = re.compile(rf"^\s*(\d{{7}})\s*-\s*(.+?)\s{{2,}}{NUM}\s+{NUM}\s")
TOTAL = re.compile(rf"^\s*TOTAL (.+?)\s{{2,}}{NUM}\s+{NUM}\s")


def parse(text, fy):
    lines = text.splitlines()
    start = next(i for i, l in enumerate(lines) if l.strip() == "EXPENDITURES BY DEPARTMENT")
    head = "\n".join(lines[start:start + 6])
    assert f"FY {fy - 1}" in head and f"FY {fy}" in head, f"column years are not FY{fy - 1}/FY{fy}"

    groups, totals = {}, {}
    division = part = None
    agency = False
    for line in lines[start:]:
        s = line.strip()
        if s in GROUPS and s not in UNASSIGNED_PARTS or s == "UNASSIGNED DIVISION":
            division, part, agency = s, None, False
            continue
        if division == "UNASSIGNED DIVISION" and s in UNASSIGNED_PARTS:
            part, agency = s, s.startswith("SUPPORTED")
            continue
        if s.startswith("SUPPORTED AGENCIES -"):
            agency = True
            continue
        m = TOTAL.match(line)
        if m:
            totals[m.group(1).strip()] = (amount(m.group(2)), amount(m.group(3)))
            if m.group(1).startswith("GENERAL FUND EXPENDITURES"):
                break
            continue
        m = ITEM.match(line)
        if m and division:
            key = part if division == "UNASSIGNED DIVISION" else division
            assert key, f"department outside a known group: {s}"
            groups.setdefault(key, []).append({
                "name": title(m.group(2).strip()), "prev": amount(m.group(3)),
                "amount": amount(m.group(4)), "agency": agency})
    return groups, totals


def schools_total(text):
    block = text[text.index("EXPENDITURES\n General Fund"):]
    m = re.search(r"Total Hamilton County Schools\s+([\d,]+)\s+([\d,]+)", block)
    return amount(m.group(2))


def main():
    fy, url = newest_budget()
    if os.path.exists(OUT):
        old = json.load(open(OUT))
        if old.get("source") == url:
            print(f"FY{fy} county budget unchanged ({url}); keeping {os.path.basename(OUT)}")
            return 0

    with tempfile.TemporaryDirectory() as tmp:
        pdf = os.path.join(tmp, "budget.pdf")
        with open(pdf, "wb") as f:
            f.write(get(url, binary=True))
        text = subprocess.run(["pdftotext", "-layout", pdf, "-"], capture_output=True, text=True, check=True).stdout

    groups, totals = parse(text, fy)
    total_prev, total = totals["GENERAL FUND EXPENDITURES"]

    # Each group must add back to the budget's own subtotal line.
    check = {"SHERIFF": "SHERIFF", "PUBLIC WORKS DIVISION": "PUBLIC WORKS", "INDEPENDENT OFFICES": "INDEPENDENT OFFICES",
             "PUBLIC SAFETY DIVISION": "PUBLIC SAFETY", "HEALTH AND SOCIAL SERVICES DIVISION": "HEALTH AND SOCIAL SERVICES",
             "FINANCE DIVISION": "FINANCE", "HUMAN RESOURCES DIVISION": "HUMAN RESOURCES", "TRANSFERS": "TRANSFERS",
             "DEPARTMENTS": "UNASSIGNED DEPARTMENTS", "CAPITAL OUTLAY": "CAPITAL OUTLAY",
             "SUPPORTED AGENCIES (UNASSIGNED)": "SUPPORTED AGENCIES (UNASSIGNED)"}
    assert set(groups) == set(check), f"groups changed: {sorted(groups)}"
    out_groups = []
    for key, deps in groups.items():
        prev, cur = totals[check[key]]
        assert sum(d["amount"] for d in deps) == cur, f"{key}: departments add to {sum(d['amount'] for d in deps):,}, total says {cur:,}"
        assert sum(d["prev"] for d in deps) == prev, f"{key}: prior year doesn't add up"
        name, county = GROUPS[key]
        deps = sorted((d for d in deps if d["amount"] > 0), key=lambda d: -d["amount"])
        out_groups.append({"name": name, "county": county, "amount": cur, "prev": prev, "departments": deps})
    out_groups.sort(key=lambda g: -g["amount"])
    assert sum(g["amount"] for g in out_groups) == total
    assert total > 200_000_000

    out = {"built": datetime.now().isoformat(timespec="minutes"), "source": url, "page": PAGE,
           "fy": fy, "total": total, "prev_total": total_prev, "schools": schools_total(text), "groups": out_groups}
    with open(OUT, "w") as f:
        json.dump(out, f, separators=(",", ":"))
    print(f"FY{fy} county General Fund ${total:,} across {len(out_groups)} areas; schools ${out['schools']:,}")
    for g in out_groups:
        print(f"  {g['name'][:40]:40} ${g['amount']:>12,}  ({len(g['departments'])} departments)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
