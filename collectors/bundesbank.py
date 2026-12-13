"""Daily collector for the German government yield curve of the Deutsche Bundesbank, no key.

Source: Deutsche Bundesbank, time series database, dataset BBSIS, "Term structure of interest rates on
listed Federal securities (method by Svensson)". The Bundesbank fits a Svensson model every business day
on listed Federal bonds, notes and Treasury notes and publishes zero-coupon yields by residual maturity,
in percent. Key BBSIS/D.I.ZST.ZI.EUR.S1311.B.A604.R<nn>XX.R.A.A._Z._Z.A.

Reuse: ESCB statistics, free reuse with the mention "Source: Deutsche Bundesbank".
Writes docs/data/curves/de.json. The fitted curve, not a benchmark bond, also serves as the Bund leg of the
sovereign spreads: it has no jumps when the benchmark rolls.
"""
import csv
import io
import re
import sys
from datetime import date, timedelta

from common import START, build_curve, http_get, load_curve, merge_rows, needs_backfill, parse_float, rows_of, write_curve

URL = ("https://api.statistiken.bundesbank.de/rest/data/BBSIS/D.I.ZST.ZI.EUR.S1311.B.A604.{mats}.R.A.A._Z._Z.A"
       "?format=csv&lang=en&startPeriod={start}")
TENORS = ["1Y", "2Y", "3Y", "5Y", "7Y", "10Y", "15Y", "20Y", "30Y"]
META = {
    "id": "de", "name": "Germany", "issuer": "Federal Republic of Germany (Bund)",
    "source": "Deutsche Bundesbank, term structure of interest rates on listed Federal securities (Svensson method), dataset BBSIS",
    "source_url": "https://www.bundesbank.de/en/statistics/money-and-capital-markets/interest-rates-and-yields/term-structure-of-interest-rates",
    "license": "ESCB statistics, free reuse with source acknowledgement (Source: Deutsche Bundesbank)",
    "basis": "Spot (zero-coupon) rate, Svensson model, %",
}
OVERLAP_DAYS = 10


def code(tenor):
    return f"R{int(tenor[:-1]):02d}XX"


def parse_csv(text):
    """Bundesbank wide CSV -> {ISO date: [values in TENORS order]}.

    Row 0 holds the series keys (one value column then one _FLAGS column per series), a few metadata rows
    follow, then one row per date. Weekends and holidays come as '.' and are dropped."""
    rows = list(csv.reader(io.StringIO(text.lstrip("﻿"))))
    if not rows:
        return {}
    col = {}
    for i, key in enumerate(rows[0]):
        m = re.search(r"\.R(\d{2})XX\.", key)
        if m and not key.endswith("_FLAGS"):
            col[f"{int(m.group(1))}Y"] = i
    out = {}
    for r in rows[1:]:
        if not r or not re.fullmatch(r"\d{4}-\d{2}-\d{2}", r[0].strip()):
            continue
        vals = [parse_float(r[col[t]]) if t in col and col[t] < len(r) else None for t in TENORS]
        if any(v is not None for v in vals):
            out[r[0].strip()] = vals
    return out


def start_for(existing):
    if needs_backfill(existing):
        return START
    return (date.fromisoformat(existing["dates"][-1]) - timedelta(days=OVERLAP_DAYS)).isoformat()


def fetch(start):
    mats = "+".join(code(t) for t in TENORS)
    return parse_csv(http_get(URL.format(mats=mats, start=start), timeout=120).decode("utf-8"))


def collect(fetcher=fetch, existing=None):
    rows = merge_rows(rows_of(existing), fetcher(start_for(existing)))
    return build_curve(META, TENORS, rows, decimals=3)


def main():
    curve = collect(existing=load_curve("de"))
    if not curve["dates"]:
        print("[bundesbank] no data, file left unchanged", file=sys.stderr)
        sys.exit(1)
    write_curve(curve)
    print(f"[bundesbank] de: {len(curve['dates'])} days, {curve['dates'][0]} to {curve['dates'][-1]}")


if __name__ == "__main__":
    main()
