"""Daily collector for the Japanese government bond curve of the Ministry of Finance, no key.

Source: Ministry of Finance Japan, "Interest Rate" (JGB yields at constant maturities from 1 to 40 years),
historical file jgbcme_all.csv (to the end of the previous month) and current-month file jgbcme.csv.
Values in percent; '-' marks a maturity not computed on that day.

Reuse: Public Data License (Version 1.0) of the Government of Japan, compatible with CC BY 4.0,
with the mention "Source: Ministry of Finance Japan".
Writes docs/data/curves/jp.json.
"""
import csv
import io
import sys
from datetime import datetime

from common import build_curve, http_get, load_curve, merge_rows, needs_backfill, parse_float, rows_of, write_curve

BASE = "https://www.mof.go.jp/english/policy/jgbs/reference/interest_rate/"
HIST, CURRENT = BASE + "historical/jgbcme_all.csv", BASE + "jgbcme.csv"
TENORS = ["1Y", "2Y", "3Y", "5Y", "7Y", "10Y", "15Y", "20Y", "30Y", "40Y"]
META = {
    "id": "jp", "name": "Japan", "issuer": "Government of Japan (JGB)",
    "source": "Ministry of Finance Japan, JGB interest rates at constant maturities (jgbcme)",
    "source_url": "https://www.mof.go.jp/english/policy/jgbs/reference/interest_rate/index.htm",
    "license": "Public Data License 1.0, Government of Japan (Source: Ministry of Finance Japan)",
    "basis": "Constant-maturity JGB yield, %",
}


def parse_csv(text):
    """MoF CSV (a title line, a header line 'Date,1Y,...', then 'YYYY/M/D,...') -> {ISO date: [values]}."""
    lines = text.lstrip("﻿").splitlines()
    start = next((i for i, line in enumerate(lines) if line.startswith("Date,")), None)
    if start is None:
        return {}
    reader = csv.DictReader(io.StringIO("\n".join(lines[start:])))
    out = {}
    for row in reader:
        try:
            d = datetime.strptime((row.get("Date") or "").strip(), "%Y/%m/%d").date().isoformat()
        except ValueError:
            continue
        vals = [parse_float(row.get(t)) for t in TENORS]  # '-' (not computed) is not a number: parse_float gives None
        if any(v is not None for v in vals):
            out[d] = vals
    return out


def fetch(url):
    return parse_csv(http_get(url, timeout=120).decode("utf-8", "replace"))


def collect(fetcher=fetch, existing=None):
    rows = rows_of(existing)
    urls = [HIST, CURRENT] if needs_backfill(existing) or len(existing["dates"]) < 30 else [CURRENT]
    # The historical file is refreshed monthly: re-read it in the first days of a month to fill any gap.
    if urls == [CURRENT] and datetime.now().day <= 5:
        urls = [HIST, CURRENT]
    for url in urls:
        rows = merge_rows(rows, fetcher(url))
    return build_curve(META, TENORS, rows, decimals=3)


def main():
    curve = collect(existing=load_curve("jp"))
    if not curve["dates"]:
        print("[mof] no data, file left unchanged", file=sys.stderr)
        sys.exit(1)
    write_curve(curve)
    print(f"[mof] jp: {len(curve['dates'])} days, {curve['dates'][0]} to {curve['dates'][-1]}")


if __name__ == "__main__":
    main()
