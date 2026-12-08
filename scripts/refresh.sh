#!/bin/bash
# Daily refresh: meetings, representatives, the city and county budgets and the data catalog.
# Each builder checks its own counts and exits nonzero on a bad read, so a
# failed source keeps yesterday's file instead of publishing a broken one.

set -u
cd "$(dirname "$0")/.."

status=0
for b in build_meetings build_reps build_money build_county_money build_catalog; do
  cp "site/data/${b#build_}.json" "/tmp/${b}.bak" 2>/dev/null
  if ! python3 -I "scripts/$b.py"; then
    echo "!! $b failed; keeping the previous file" >&2
    cp "/tmp/${b}.bak" "site/data/${b#build_}.json" 2>/dev/null
    status=1
  fi
done

# The document and county-record indexes come from the full crawl, which runs
# separately (scripts/build_documents.py, scripts/build_county_records.py).

exit $status
