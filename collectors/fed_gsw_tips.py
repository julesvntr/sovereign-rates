"""Collector for the Federal Reserve Board TIPS yield curve and inflation compensation (Gurkaynak, Sack and Wright).

Source: Federal Reserve Board, TIPS Yield Curve and Inflation Compensation (feds200805.csv). GSW fit a
Svensson curve on off-the-run TIPS and derive breakevens against their nominal curve. Kept here:
  - us_gsw_breakeven: zero-coupon breakevens (BKEVEN05, BKEVEN10, BKEVEN20), continuously compounded, %;
  - us_gsw_be5f5: the five-to-ten-year forward breakeven (BKEVEN5F05), coupon-equivalent, %, stored under
    the tenor label 10Y (the end of the forward period).
They serve as an independent check of the breakevens computed here from the Treasury par curves, and give
an exact 5y5y forward. The Board flags the file as a staff research product, not an official statistical
release (it can be delayed or revised), and states that breakevens include inflation risk and liquidity
premiums. Federal Reserve Board data is public information and may be reproduced with the source cited.

The CSV holds the whole history (a few MB) and is read in full each run, from START (common.py).
"""
import csv
import io
import sys

from common import DECOMP, build_curve, http_get, load_curve, merge_rows, parse_float, rows_of, write_curve

URL = "https://www.federalreserve.gov/data/yield-curve-tables/feds200805.csv"
COMMON = {
    "issuer": "US Treasury",
    "source_url": "https://www.federalreserve.gov/data/tips-yield-curve-and-inflation-compensation.htm",
    "license": "Federal Reserve Board public information, source cited",
}
FILES = {
    "us_gsw_breakeven": (["5Y", "10Y", "20Y"], ["BKEVEN05", "BKEVEN10", "BKEVEN20"], {
        "name": "United States, zero-coupon breakeven (Fed Board GSW)",
        "source": "Federal Reserve Board, TIPS yield curve and inflation compensation (BKEVEN05, BKEVEN10, BKEVEN20)",
        "basis": "Zero-coupon inflation compensation, continuously compounded, %"}),
    "us_gsw_be5f5": (["10Y"], ["BKEVEN5F05"], {
        "name": "United States, 5y5y forward breakeven (Fed Board GSW)",
        "source": "Federal Reserve Board, TIPS yield curve and inflation compensation (BKEVEN5F05)",
        "basis": "Five-to-ten-year forward inflation compensation, coupon-equivalent, %; tenor label = end of the forward period"}),
}


def parse_csv(text):
    """feds200805.csv (notes, then a 'Date,...' header) -> {file id: {ISO date: [values]}}."""
    lines = text.lstrip("﻿").splitlines()
    start = next((i for i, line in enumerate(lines) if line.startswith("Date,")), None)
    if start is None:
        raise ValueError("no Date header in the TIPS file")
    out = {fid: {} for fid in FILES}
    for row in csv.DictReader(io.StringIO("\n".join(lines[start:]))):
        d = (row.get("Date") or "").strip()
        if len(d) != 10:
            continue
        for fid, (_, cols, _) in FILES.items():
            vals = [parse_float(row.get(c)) for c in cols]
            if any(v is not None for v in vals):
                out[fid][d] = vals
    return out


def collect(fetched, existing):
    out = {}
    for fid, (tenors, _, meta) in FILES.items():
        rows = merge_rows(rows_of(existing.get(fid)), fetched.get(fid, {}))
        out[fid] = build_curve({"id": fid, **meta, **COMMON}, tenors, rows, decimals=3)
    return out


def main():
    try:
        fetched = parse_csv(http_get(URL, timeout=120).decode("utf-8", errors="replace"))
    except Exception as e:
        print(f"[fed_gsw_tips] download or parse failed, files left unchanged: {e}", file=sys.stderr)
        sys.exit(1)
    curves = collect(fetched, {fid: load_curve(fid, DECOMP) for fid in FILES})
    if not any(c["dates"] for c in curves.values()):
        print("[fed_gsw_tips] no data, files left unchanged", file=sys.stderr)
        sys.exit(1)
    for c in curves.values():
        if c["dates"]:
            write_curve(c, DECOMP)
            print(f"[fed_gsw_tips] {c['id']}: {len(c['dates'])} days, {c['dates'][0]} to {c['dates'][-1]}")


if __name__ == "__main__":
    main()
