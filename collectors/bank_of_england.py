"""Daily collector for UK gilt yields from the Bank of England database (IADB), no key.

Source: Bank of England, Interactive Database, nominal par yields estimated from the gilt curve at
5, 10 and 20 years (series IUDSNPY, IUDMNPY, IUDLNPY), in percent. Par yields are on the same footing as
the US Treasury curve: the coupon at which a gilt of that maturity would price at par. The Bank states that
its spot and forward rates are continuously compounded, but not how these par yields are compounded.

Reuse: the database is licensed under the Open Government Licence v3.0, with the mention
"Contains Bank of England data licensed under the Open Government Licence v3.0".
Writes docs/data/curves/uk.json.
"""
import csv
import io
import sys
from datetime import date, datetime, timedelta

from common import START, build_curve, http_get, load_curve, merge_rows, needs_backfill, parse_float, rows_of, write_curve

URL = ("https://www.bankofengland.co.uk/boeapps/database/_iadb-fromshowcolumns.asp?csv.x=yes&Datefrom={start}"
       "&Dateto=now&SeriesCodes={codes}&CSVF=TN&UsingCodes=Y")
SERIES = {"IUDSNPY": "5Y", "IUDMNPY": "10Y", "IUDLNPY": "20Y"}
TENORS = list(SERIES.values())
# The IADB rejects some non-browser clients: identify as a browser-compatible client, collector name kept.
HEADERS = {"User-Agent": "Mozilla/5.0 (compatible; sovereign-rates-collector; +https://github.com/julesvntr/sovereign-rates)",
           "Accept": "text/csv,*/*"}
META = {
    "id": "uk", "name": "United Kingdom", "issuer": "HM Treasury (gilts)",
    "source": "Bank of England, Interactive Database, nominal par yields (IUDSNPY, IUDMNPY, IUDLNPY)",
    "source_url": "https://www.bankofengland.co.uk/statistics/yield-curves",
    "license": "Open Government Licence v3.0 (Contains Bank of England data licensed under the Open Government Licence v3.0)",
    "basis": "Par yield (compounding not stated by the publisher), %",
}
OVERLAP_DAYS = 10


def parse_csv(text):
    reader = csv.DictReader(io.StringIO(text.lstrip("﻿")))
    out = {}
    for row in reader:
        try:
            d = datetime.strptime((row.get("DATE") or "").strip(), "%d %b %Y").date().isoformat()
        except ValueError:
            continue
        vals = [parse_float(row.get(c)) for c in SERIES]
        if any(v is not None for v in vals):
            out[d] = vals
    return out


def start_for(existing):
    d = date.fromisoformat(START) if needs_backfill(existing) else date.fromisoformat(existing["dates"][-1]) - timedelta(days=OVERLAP_DAYS)
    return d.strftime("%d/%b/%Y")


def fetch(start):
    return parse_csv(http_get(URL.format(start=start, codes=",".join(SERIES)), timeout=120, headers=HEADERS).decode("utf-8", "replace"))


def collect(fetcher=fetch, existing=None):
    return build_curve(META, TENORS, merge_rows(rows_of(existing), fetcher(start_for(existing))), decimals=3)


def main():
    curve = collect(existing=load_curve("uk"))
    if not curve["dates"]:
        print("[boe] no data, file left unchanged", file=sys.stderr)
        sys.exit(1)
    write_curve(curve)
    print(f"[boe] uk: {len(curve['dates'])} days, {curve['dates'][0]} to {curve['dates'][-1]}")


if __name__ == "__main__":
    main()
