"""Collector for the Kim and Wright (2005) Treasury term premium (Federal Reserve Board), no key.

Source: Federal Reserve Board, Three-Factor Nominal Term Structure Model (feds200533.csv). Kim and Wright
fit a three-factor arbitrage-free affine model on zero-coupon Treasury yields, adding survey forecasts of
short rates to pin down expectations. THREEFYTPxx00 is the term premium on an xx-year zero-coupon bond,
THREEFYxx00 the fitted yield, percent. The Board describes it as a staff research product, not an official
statistical release: it can be delayed or revised without notice. Federal Reserve Board data is public
information and may be reproduced with the source cited.

The CSV holds the whole history (about 1 MB) and is downloaded in full each run. Kept from 1990, like ACM.
One file: docs/data/decomposition/us_kw_tp.json (1 to 10 years).
"""
import csv
import io
import sys

from common import DECOMP, build_curve, http_get, load_curve, merge_rows, parse_float, rows_of, write_curve

URL = "https://www.federalreserve.gov/data/yield-curve-tables/feds200533.csv"
HISTORY_START = "1990-01-01"
TENORS = [f"{n}Y" for n in range(1, 11)]
COLUMNS = [f"THREEFYTP{n:02d}00.B" for n in range(1, 11)]
META = {
    "id": "us_kw_tp",
    "name": "US term premium (Kim-Wright)",
    "issuer": "US Treasury",
    "source": "Federal Reserve Board, Kim and Wright three-factor model (THREEFYTP0100 to THREEFYTP1000)",
    "source_url": "https://www.federalreserve.gov/data/three-factor-nominal-term-structure-model.htm",
    "license": "Federal Reserve Board public information, source cited",
    "basis": "Model term premium on a zero-coupon Treasury, %",
}


def parse_csv(text):
    """feds200533.csv (notes, then a 'Date,...' header) -> {ISO date: [term premium 1Y..10Y]}."""
    lines = text.lstrip("﻿").splitlines()
    start = next((i for i, line in enumerate(lines) if line.startswith("Date,")), None)
    if start is None:
        raise ValueError("no Date header in the Kim-Wright file")
    out = {}
    for row in csv.DictReader(io.StringIO("\n".join(lines[start:]))):
        d = (row.get("Date") or "").strip()
        if len(d) != 10 or d < HISTORY_START:
            continue
        out[d] = [parse_float(row.get(c)) for c in COLUMNS]
    return out


def main():
    try:
        rows = parse_csv(http_get(URL, timeout=120).decode("utf-8", errors="replace"))
    except Exception as e:
        print(f"[fed_kim_wright] download or parse failed, file left unchanged: {e}", file=sys.stderr)
        sys.exit(1)
    rows = merge_rows(rows_of(load_curve("us_kw_tp", DECOMP)), rows)
    curve = build_curve(META, TENORS, rows, decimals=3, start=HISTORY_START)
    if not curve["dates"]:
        print("[fed_kim_wright] no data, file left unchanged", file=sys.stderr)
        sys.exit(1)
    write_curve(curve, DECOMP)
    print(f"[fed_kim_wright] {len(curve['dates'])} days, {curve['dates'][0]} to {curve['dates'][-1]}")


if __name__ == "__main__":
    main()
