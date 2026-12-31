"""Daily collector for the US Treasury real yield curve (TIPS), home.treasury.gov, no key.

Source: U.S. Department of the Treasury, Daily Treasury Par Real Yield Curve Rates. Treasury fits a
monotone convex spline on indicative bid-side prices of the most recently auctioned TIPS at about
3:30 PM New York time and reads real par yields at 5, 7, 10, 20 and 30 years, bond-equivalent basis,
in percent. The curve starts at 5 years: there is no on-the-run TIPS shorter than that. Public domain.

Same layout as the nominal collector: one CSV per year, full backfill from START (common.py) on the first run, then
the current and previous year. Written to docs/data/decomposition/us_real.json; breakevens are computed
from it by analysis/decomposition.py.
"""
import csv
import io
import sys
from datetime import UTC, date, datetime

from common import DECOMP, START, build_curve, http_get, load_curve, merge_rows, needs_backfill, parse_float, rows_of, write_curve

URL = ("https://home.treasury.gov/resource-center/data-chart-center/interest-rates/daily-treasury-rates.csv/"
       "{year}/all?type=daily_treasury_real_yield_curve&field_tdr_date_value={year}&page&_format=csv")
COLUMNS = {"5 YR": "5Y", "7 YR": "7Y", "10 YR": "10Y", "20 YR": "20Y", "30 YR": "30Y"}
TENORS = list(COLUMNS.values())
META = {
    "id": "us_real",
    "name": "United States, real (TIPS)",
    "issuer": "US Treasury",
    "source": "U.S. Department of the Treasury, Daily Treasury Par Real Yield Curve Rates",
    "source_url": "https://home.treasury.gov/resource-center/data-chart-center/interest-rates/TextView?type=daily_treasury_real_yield_curve",
    "license": "Public domain (work of the US federal government)",
    "basis": "Real par yield on TIPS, bond-equivalent (semi-annual compounding), %",
}


def parse_csv(text):
    """Treasury yearly real-curve CSV -> {ISO date: [values in TENORS order]}."""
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
            print(f"[us_real] {year} failed: {e}", file=sys.stderr)
            failures.append(year)
    return build_curve(META, TENORS, rows, decimals=2), failures


def main():
    existing = load_curve("us_real", DECOMP)
    curve, failures = collect(existing=existing, today=date.today())
    if not curve["dates"]:
        print("[us_real] no data, file left unchanged", file=sys.stderr)
        sys.exit(1)
    if failures and len(failures) == len(years_to_fetch(existing, date.today())):
        print("[us_real] every download failed, file left unchanged", file=sys.stderr)
        sys.exit(1)
    write_curve(curve, DECOMP)
    print(f"[us_real] {len(curve['dates'])} days, {curve['dates'][0]} to {curve['dates'][-1]}")


if __name__ == "__main__":
    main()
