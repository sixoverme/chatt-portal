# Chattanooga Mapped portal

City of Chattanooga and Hamilton County meetings, money, documents and data in one readable site. Plain static files; no database, no server.

## Pages

| Page | What it shows | Where the data comes from |
|---|---|---|
| `index.html` | Address lookup, next meetings, one number each for money and data | the files below |
| `meetings.html` | Council and commission agendas in plain language, biggest dollars first | `data/meetings.json` (daily) |
| `place.html` | Your council member, commissioner, school board member, state and federal lawmakers, zoned schools, items in your district, permits and zoning within a quarter mile | live ArcGIS and Census TIGERweb queries in the browser, plus `data/reps.json` |
| `money.html` | City and county General Funds by department, links to county spending and debt | `data/money.json` (daily), `data/county_money.json` (county adopted budget PDF, rebuilt when a new one is posted) |
| `documents.html` | One search over ~21,800 city and county records | `data/documents.json`, `data/county_records.json` |
| `data.html` | Every lookup, request form, download and dataset | `data/catalog.json` (daily) plus the city's open-data feed, live |

## Refresh

- `scripts/refresh.sh` rebuilds meetings, reps, city and county money, and catalog. A builder that fails keeps the previous file and the script exits 1.
- `.github/workflows/refresh.yml` runs it every morning at 11:47 UTC and publishes to GitHub Pages when anything changed.
- `scripts/build_documents.py` reads the civic-catalog crawl (`~/civic-catalog`). `scripts/build_county_records.py` reads journo-engine's `county.db`. Both run by hand for now.

## Live sources (read in the visitor's browser)

- Address lookup: ArcGIS World geocoder
- City council districts and members: `pwgis.chattanooga.gov` CouncilDistricts layer
- County commission and school board districts: the county's own School Board Districts layer, which carries both and has the November 2022 District 1/2 line.
- School zones: Hamilton County Schools republishes its zone layers each school year. `build_reps.py` picks the newest elementary, middle and high services in the county's ArcGIS Online org and writes their URLs to `reps.json`.
- State and federal districts: Census TIGERweb, newest layers by name. Names come from hcde.org (school board), capitol.tn.gov (General Assembly) and the congress-legislators project (Congress). A source that fails keeps yesterday's values.
- Building permits, zoning cases, short-term rentals: City of Chattanooga ArcGIS layers
- City datasets: `data.chattanooga.gov` DCAT feed

## Link preview

`site/og-image.png` (1200x630) is rendered from `scripts/og/card.html`. Edit the card, then:

    PLAYWRIGHT=/path/to/node_modules/playwright node scripts/og/render.cjs

## Check

    cd site && python3 -m http.server 8791
    PLAYWRIGHT=/path/to/node_modules/playwright node scripts/check_pages.cjs <outdir> index.html meetings.html "place.html?a=101 E 11th St" money.html documents.html data.html

It screenshots each page at phone and desktop widths and reports overflow and console errors.
