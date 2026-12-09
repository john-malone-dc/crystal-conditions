"""One-time: fill data/avalanche_history.csv with past West Slopes South products from avalanche.org's archive.
The archive starts with the 2019-20 season. Safe to rerun: rows are de-duplicated on product id.

python backfill_avy.py [first_season_start_year]   (default 2019)"""
import sys
import time
from datetime import date

import requests

import config
from fetch_avy import append_history, history_row

LIST_API = "https://api.avalanche.org/v2/public/products"
PRODUCT_API = "https://api.avalanche.org/v2/public/product/{id}"
HEADERS = {"User-Agent": config.USER_AGENT}


def season_products(year):
    """Products for zone AVY_ZONE_ID from Oct 1 of `year` to Jun 30 of the next year, fetched a month at a time."""
    ids = set()
    for m in range(10, 19):  # Oct..Jun
        y, mo = year + (m - 1) // 12, (m - 1) % 12 + 1
        start = date(y, mo, 1)
        end = date(y + (mo == 12), mo % 12 + 1, 1)
        if start > date.today():
            break
        r = requests.get(LIST_API, params={"avalanche_center_id": "NWAC", "date_start": start.isoformat(),
                                           "date_end": end.isoformat()}, headers=HEADERS, timeout=120)
        r.raise_for_status()
        ids |= {p["id"] for p in r.json() if config.AVY_ZONE_ID in [z.get("id") for z in p.get("forecast_zone", [])]}
    return sorted(ids)


def main():
    first = int(sys.argv[1]) if len(sys.argv) > 1 else 2019
    last = date.today().year if date.today().month >= 10 else date.today().year - 1
    for year in range(first, last + 1):
        rows = []
        for pid in season_products(year):
            r = requests.get(PRODUCT_API.format(id=pid), headers=HEADERS, timeout=60)
            r.raise_for_status()
            rows.append(history_row(r.json()))
            time.sleep(0.2)  # be polite to a free public API
        total = append_history(rows) if rows else None
        print(f"{year}-{(year + 1) % 100:02d}: {len(rows)} products (file now {total} rows)")


if __name__ == "__main__":
    main()
