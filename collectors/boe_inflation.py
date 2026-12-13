"""Daily collector for UK gilt zero-coupon nominal and real yields and implied inflation (Bank of England).

Source: Bank of England Interactive Statistical Database (IADB), series fitted by the Bank on conventional
and index-linked gilts (Anderson and Sleath variable roughness spline). Spot rates are continuously
compounded and quoted annually, in percent. Implied inflation is the Bank's nominal minus real spot rate
at the same maturity, so it is RPI inflation compensation: index-linked gilts pay RPI, not CPI.

Contains Bank of England data licensed under the Open Government Licence v3.0 (IADB terms). The Bank's
zip files of full curves are not used: their reuse is not clearly covered by the OGL.

The whole window since START (common.py) is a few thousand rows and nine series, so every run downloads it in one request
and merges it over the existing files (a failed download keeps them). Three files are written to
docs/data/decomposition/: uk_nominal_zc, uk_real_zc and uk_implied_inflation, each at 5, 10 and 20 years.
"""
import csv
import io
import sys
from datetime import datetime

from common import DECOMP, START, build_curve, http_get, load_curve, merge_rows, parse_float, rows_of, write_curve

TENORS = ["5Y", "10Y", "20Y"]
# Series code per (file id, tenor). S, M and L are the Bank's short (5Y), medium (10Y) and long (20Y) points.
SERIES = {
    "uk_nominal_zc": ["IUDSNZC", "IUDMNZC", "IUDLNZC"],
    "uk_real_zc": ["IUDSRZC", "IUDMRZC", "IUDLRZC"],
    "uk_implied_inflation": ["IUDSIZC", "IUDMIZC", "IUDLIZC"],
}
COMMON = {
    "issuer": "HM Treasury (gilts)",
    "source_url": "https://www.bankofengland.co.uk/statistics/yield-curves",
    "license": "Contains Bank of England data licensed under the Open Government Licence v3.0",
}
META = {
    "uk_nominal_zc": {"name": "United Kingdom, nominal zero-coupon",
                      "source": "Bank of England, IADB, nominal zero-coupon gilt yields (IUDSNZC, IUDMNZC, IUDLNZC)",
                      "basis": "Spot (zero-coupon) yield, continuously compounded, %"},
    "uk_real_zc": {"name": "United Kingdom, real zero-coupon (index-linked gilts)",
                   "source": "Bank of England, IADB, real zero-coupon gilt yields (IUDSRZC, IUDMRZC, IUDLRZC)",
                   "basis": "Real spot yield on RPI-linked gilts, continuously compounded, %"},
    "uk_implied_inflation": {"name": "United Kingdom, implied RPI inflation",
                             "source": "Bank of England, IADB, implied inflation from gilts (IUDSIZC, IUDMIZC, IUDLIZC)",
                             "basis": "Nominal minus real spot yield, RPI inflation compensation, continuously compounded, %"},
}
URL = ("https://www.bankofengland.co.uk/boeapps/database/_iadb-fromshowcolumns.asp?csv.x=yes"
       "&Datefrom={start}&Dateto=now&SeriesCodes={codes}&CSVF=TN&UsingCodes=Y")
# The IADB sometimes rejects clients that do not look like a browser.
HEADERS = {"User-Agent": "Mozilla/5.0 (compatible; sovereign-rates-collector; +https://github.com/julesvntr/sovereign-rates)",
           "Accept": "text/csv,text/plain,*/*"}


def url():
    start = datetime.strptime(START, "%Y-%m-%d").strftime("%d/%b/%Y")
    codes = ",".join(c for codes in SERIES.values() for c in codes)
    return URL.format(start=start, codes=codes)


def parse_csv(text):
    """IADB CSV (DATE, code, code, ...) -> {file id: {ISO date: [values in TENORS order]}}."""
    reader = csv.DictReader(io.StringIO(text.lstrip("﻿")))
    out = {fid: {} for fid in SERIES}
    for row in reader:
        raw = (row.get("DATE") or "").strip()
        try:
            d = datetime.strptime(raw, "%d %b %Y").date().isoformat()
        except ValueError:
            continue
        for fid, codes in SERIES.items():
            vals = [parse_float(row.get(c)) for c in codes]
            if any(v is not None for v in vals):
                out[fid][d] = vals
    return out


def fetch():
    body = http_get(url(), headers=HEADERS).decode("utf-8", errors="replace")
    if not body.lstrip("﻿").startswith("DATE"):
        raise ValueError(f"unexpected IADB answer: {body[:120]!r}")
    return parse_csv(body)


def collect(fetched, existing):
    """Merge freshly fetched rows over existing curves; returns {file id: curve}."""
    out = {}
    for fid in SERIES:
        rows = merge_rows(rows_of(existing.get(fid)), fetched.get(fid, {}))
        out[fid] = build_curve({"id": fid, **META[fid], **COMMON}, TENORS, rows, decimals=4)
    return out


def main():
    try:
        fetched = fetch()
    except Exception as e:
        print(f"[boe_inflation] download failed, files left unchanged: {e}", file=sys.stderr)
        sys.exit(1)
    existing = {fid: load_curve(fid, DECOMP) for fid in SERIES}
    curves = collect(fetched, existing)
    if not any(c["dates"] for c in curves.values()):
        print("[boe_inflation] no data, files left unchanged", file=sys.stderr)
        sys.exit(1)
    for c in curves.values():
        if c["dates"]:
            write_curve(c, DECOMP)
            print(f"[boe_inflation] {c['id']}: {len(c['dates'])} days, {c['dates'][0]} to {c['dates'][-1]}")


if __name__ == "__main__":
    main()
