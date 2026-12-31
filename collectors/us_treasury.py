"""Daily collector for the US Treasury par yield curve (home.treasury.gov), no key.

Source: U.S. Department of the Treasury, Daily Treasury Par Yield Curve Rates. Yields are read from
the CMT (constant maturity) curve that Treasury fits on bid-side indicative quotes of the most recently
auctioned securities, at about 3:30 PM New York time. They are par yields on a bond-equivalent
(semi-annual) basis, in percent. As a work of the US federal government the data is in the public domain.

One CSV per calendar year. A first run downloads every year since 2008; later runs refresh the current
and previous year only and merge them into docs/data/curves/us.json (a failed download keeps the old file).
"""
import csv
import io
import sys
from datetime import UTC, date, datetime

from common import START, build_curve, http_get, load_curve, merge_rows, needs_backfill, parse_float, rows_of, write_curve

URL = ("https://home.treasury.gov/resource-center/data-chart-center/interest-rates/daily-treasury-rates.csv/"
       "{year}/all?type=daily_treasury_yield_curve&field_tdr_date_value={year}&page&_format=csv")
# Treasury column header -> our tenor label. "1.5 Month" (added in 2025) is skipped: too short a history.
COLUMNS = {"1 Mo": "1M", "2 Mo": "2M", "3 Mo": "3M", "4 Mo": "4M", "6 Mo": "6M", "1 Yr": "1Y", "2 Yr": "2Y",
           "3 Yr": "3Y", "5 Yr": "5Y", "7 Yr": "7Y", "10 Yr": "10Y", "20 Yr": "20Y", "30 Yr": "30Y"}
TENORS = list(COLUMNS.values())
META = {
    "id": "us",
    "name": "United States",
    "issuer": "US Treasury",
    "source": "U.S. Department of the Treasury, Daily Treasury Par Yield Curve Rates",
    "source_url": "https://home.treasury.gov/resource-center/data-chart-center/interest-rates/TextView?type=daily_treasury_yield_curve",
    "license": "Public domain (work of the US federal government)",
    "basis": "Par yield, bond-equivalent (semi-annual compounding), %",
}


def parse_csv(text):
    """Treasury yearly CSV -> {ISO date: [values in TENORS order]}."""
    reader = csv.DictReader(io.StringIO(text.lstrip("﻿")))
    out = {}
    for row in reader:
        raw = (row.get("Date") or "").strip()
        try:
            d = datetime.strptime(raw, "%m/%d/%Y").date().isoformat()
        except ValueError:
            continue
        out[d] = [parse_float(row.get(col)) for col in COLUMNS]
    return out


def fetch_year(year):
    return parse_csv(http_get(URL.format(year=year)).decode("utf-8"))


def years_to_fetch(existing, today):
    if needs_backfill(existing):
        return list(range(int(START[:4]), today.year + 1))
    return [today.year - 1, today.year]


def collect(fetch=fetch_year, existing=None, today=None):
    today = today or datetime.now(UTC).date()
    rows = rows_of(existing)
    failures = []
    for year in years_to_fetch(existing, today):
        try:
            rows = merge_rows(rows, fetch(year))
        except Exception as e:  # one bad year keeps the others
            print(f"[us_treasury] {year} failed: {e}", file=sys.stderr)
            failures.append(year)
    return build_curve(META, TENORS, rows, decimals=2), failures


def main():
    existing = load_curve("us")
    curve, failures = collect(existing=existing, today=date.today())
    if not curve["dates"]:
        print("[us_treasury] no data, file left unchanged", file=sys.stderr)
        sys.exit(1)
    if failures and len(failures) == len(years_to_fetch(existing, date.today())):
        print("[us_treasury] every download failed, file left unchanged", file=sys.stderr)
        sys.exit(1)
    write_curve(curve)
    print(f"[us_treasury] {len(curve['dates'])} days, {curve['dates'][0]} to {curve['dates'][-1]}")


if __name__ == "__main__":
    main()
