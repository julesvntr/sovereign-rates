"""Policy rates of the Federal Reserve, the ECB and the Bank of England, from each central bank's own data.

  - Fed: federal funds target range (lower and upper bound) and the effective federal funds rate (EFFR),
    from the New York Fed Markets Data API (markets.newyorkfed.org), no key. One request per year.
  - ECB: deposit facility rate (DFR), main refinancing operations fixed rate (MRO) and marginal lending
    facility rate (MLF), from the ECB Data Portal, dataset FM, daily series.
  - BoE: Bank Rate, from the Bank of England Interactive Statistical Database (IADB), series IUDBEDR.

The Bank of Japan does not publish its target as a downloadable series (the guideline is set in its
statements), so Japan comes from the BIS policy-rate dataset, see bis_policy_rates.py.

Writes docs/data/policy/fed.json, ecb.json, boe.json (layout in policy.py). FRED is not used: its terms
forbid storing its content. A failed bank keeps its previous file; the run fails only if all three fail.
"""
import csv
import io
import json
import sys
from datetime import date, datetime

from common import START, http_get, parse_float
from policy import series_entry, write_policy

NYFED_URL = "https://markets.newyorkfed.org/api/rates/unsecured/effr/search.json?startDate={start}&endDate={end}"
ECB_URL = "https://data-api.ecb.europa.eu/service/data/FM/D.U2.EUR.4F.KR.DFR+MRR_FR+MLFR.LEV?startPeriod={start}&format=csvdata"
BOE_URL = ("https://www.bankofengland.co.uk/boeapps/database/_iadb-fromshowcolumns.asp?csv.x=yes"
           "&Datefrom=01/Jan/2008&Dateto=now&SeriesCodes=IUDBEDR&CSVF=TN&UsingCodes=Y&VPD=Y&VFD=N")
BROWSER_UA = {"User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36"}

META = {
    "fed": {"id": "fed", "name": "Federal Reserve", "bank": "Federal Reserve (FOMC)", "country": "United States",
            "source": "Federal Reserve Bank of New York, Markets Data API (EFFR and target range)",
            "source_url": "https://www.newyorkfed.org/markets/reference-rates/effr",
            "license": "New York Fed terms of use: copying and distribution allowed with attribution",
            "attribution": "Content from the New York Fed subject to the Terms of Use at newyorkfed.org",
            "headline": "upper", "headline_label": "Federal funds target range"},
    "ecb": {"id": "ecb", "name": "European Central Bank", "bank": "European Central Bank (Governing Council)", "country": "Euro area",
            "source": "European Central Bank, Data Portal, key ECB interest rates (dataset FM)",
            "source_url": "https://data.ecb.europa.eu/data/datasets/FM/FM.D.U2.EUR.4F.KR.DFR.LEV",
            "license": "ECB statistics, free reuse with source acknowledgement",
            "attribution": "Source: ECB statistics",
            "headline": "dfr", "headline_label": "Deposit facility rate"},
    "boe": {"id": "boe", "name": "Bank of England", "bank": "Bank of England (Monetary Policy Committee)", "country": "United Kingdom",
            "source": "Bank of England, Interactive Statistical Database, series IUDBEDR (Bank Rate)",
            "source_url": "https://www.bankofengland.co.uk/boeapps/database/Bank-Rate.asp",
            "license": "Open Government Licence v3.0",
            "attribution": "Contains Bank of England data licensed under the Open Government Licence v3.0",
            "headline": "bank_rate", "headline_label": "Bank Rate"},
}


# ---------- Fed ----------
def parse_nyfed(payload):
    """NY Fed JSON -> {date: (effr, lower, upper)}."""
    out = {}
    for r in (payload or {}).get("refRates", []):
        d = (r.get("effectiveDate") or "")[:10]
        if len(d) != 10:
            continue
        out[d] = tuple(None if r.get(k) in (None, "") else float(r[k]) for k in ("percentRate", "targetRateFrom", "targetRateTo"))
    return out


def fetch_fed(today=None):
    today = today or date.today()
    rows = {}
    for year in range(int(START[:4]), today.year + 1):
        end = min(date(year, 12, 31), today).isoformat()
        rows.update(parse_nyfed(json.loads(http_get(NYFED_URL.format(start=f"{year}-01-01", end=end)))))
    return rows


def build_fed(rows):
    # Before 16 Dec 2008 the FOMC set a single target, which the API reports as targetRateFrom only:
    # it is stored as both bounds so that the band collapses to a line.
    rows = {d: (e, lo, hi if hi is not None else lo) for d, (e, lo, hi) in rows.items()}
    pick = lambda k: {d: v[k] for d, v in rows.items()}
    return {**META["fed"], "series": {
        "lower": series_entry("Target range, lower bound", pick(1)),
        "upper": series_entry("Target range, upper bound", pick(2)),
        "effr": series_entry("Effective federal funds rate (EFFR)", pick(0), decimals=2),
    }}


# ---------- ECB ----------
ECB_SERIES = {"DFR": ("dfr", "Deposit facility rate"), "MRR_FR": ("mro", "Main refinancing operations, fixed rate"),
              "MLFR": ("mlf", "Marginal lending facility rate")}


def parse_ecb(text):
    """ECB csvdata -> {series code: {date: value}}; the code is the second-last part of the KEY."""
    out = {}
    for row in csv.DictReader(io.StringIO(text.lstrip("﻿"))):
        parts = (row.get("KEY") or "").split(".")
        d = (row.get("TIME_PERIOD") or "").strip()
        if len(parts) < 2 or parts[-2] not in ECB_SERIES or len(d) != 10:
            continue
        out.setdefault(parts[-2], {})[d] = parse_float(row.get("OBS_VALUE"))
    return out


def build_ecb(by_code):
    if "DFR" not in by_code:
        raise ValueError("deposit facility rate missing")
    series = {ECB_SERIES[c][0]: series_entry(ECB_SERIES[c][1], by_code[c]) for c in ECB_SERIES if c in by_code}
    return {**META["ecb"], "series": series}


# ---------- BoE ----------
def parse_boe(text):
    """IADB CSV ('DATE,IUDBEDR' then '02 Jan 2015,0.5') -> {date: value}."""
    out = {}
    lines = [ln for ln in text.lstrip("﻿").splitlines() if ln.strip()]
    if not lines or "IUDBEDR" not in lines[0].upper():
        raise ValueError("unexpected IADB answer (no IUDBEDR header)")
    for row in csv.reader(lines[1:]):
        if len(row) < 2:
            continue
        try:
            d = datetime.strptime(row[0].strip(), "%d %b %Y").date().isoformat()
        except ValueError:
            continue
        out[d] = parse_float(row[1])
    return out


def build_boe(daily):
    return {**META["boe"], "series": {"bank_rate": series_entry("Bank Rate", daily)}}


def main():
    jobs = [
        ("fed", lambda: build_fed(fetch_fed())),
        ("ecb", lambda: build_ecb(parse_ecb(http_get(ECB_URL.format(start=START), timeout=120).decode("utf-8")))),
        ("boe", lambda: build_boe(parse_boe(http_get(BOE_URL, headers=BROWSER_UA).decode("utf-8", "replace")))),
    ]
    ok = 0
    for bank, job in jobs:
        try:
            doc = job()
            head = doc["series"][doc["headline"]]
            if not head["steps"]:
                raise ValueError("empty series")
            write_policy(doc)
            ok += 1
            print(f"[policy] {bank}: {len(head['steps'])} levels since {head['steps'][0][0]}, last {head['steps'][-1][1]} (obs {head['last_obs']})")
        except Exception as e:  # one failing bank does not block the others
            print(f"[policy] {bank} failed: {e}", file=sys.stderr)
    if ok == 0:
        sys.exit(1)


if __name__ == "__main__":
    main()
