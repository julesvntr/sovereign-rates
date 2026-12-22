"""Policy rates of the main central banks worldwide, from the BIS central bank policy rate dataset (WS_CBPOL).

The Bank for International Settlements compiles, with the central banks themselves, one daily policy-rate
series per economy (target rate, or the rate of the main operation where there is no target; definitions
per economy in https://www.bis.org/statistics/cbpol/cbpol_doc.pdf). The BIS allows unrestricted reuse of its
statistics provided the BIS is cited as the source and no charge is added (bis.org/terms_statistics.htm).

The BIS updates the dataset about once a week, so the latest decisions can appear with a few days' delay.
Fed, ECB and BoE come from the central banks directly (policy_rates.py); their BIS series are kept here too,
as a cross-check. Japan has no machine-readable target from the Bank of Japan itself, so docs/data/policy/boj.json
is written from the BIS series.

Writes docs/data/policy/world.json and boj.json. Keeps the previous files if the BIS cannot be reached.
"""
import csv
import io
import sys
import zipfile

from common import START, http_get, parse_float
from policy import compare_steps, level_on, load_policy, series_entry, to_steps, write_policy

URLS = [  # v1 answers from GitHub Actions; v2 and the bulk file are fallbacks
    "https://stats.bis.org/api/v1/data/WS_CBPOL/D./all?startPeriod={start}&format=csv",
    "https://stats.bis.org/api/v2/data/dataflow/BIS/WS_CBPOL/1.0/D.?startPeriod={start}&format=csv",
    "https://data.bis.org/static/bulk/WS_CBPOL_csv_flat.zip",
]
SOURCE = {
    "source": "Bank for International Settlements, central bank policy rates (dataset WS_CBPOL)",
    "source_url": "https://data.bis.org/topics/CBPOL",
    "doc_url": "https://www.bis.org/statistics/cbpol/cbpol_doc.pdf",
    "license": "BIS statistics: unrestricted reuse with the BIS cited as source, no added charge",
    "attribution": "Source: Bank for International Settlements (BIS), central bank policy rates",
}

# A stretch this long without a value means there was no policy rate (Japan, 4 April 2013 to 20 September 2016).
GAP_DAYS = 60

# BIS code -> (economy, central bank, rate as defined by the BIS, region, note). Order = display order.
ECONOMIES = [
    ("US", "United States", "Federal Reserve", "Fed funds target range, midpoint", "Americas", "Also collected from the New York Fed."),
    ("XM", "Euro area", "European Central Bank", "Deposit facility rate (MRO rate before 18 Sep 2024)", "Europe",
     "One rate for the 21 euro countries, Germany, France, Italy and Spain included. Also collected from the ECB."),
    ("GB", "United Kingdom", "Bank of England", "Bank Rate", "Europe", "Also collected from the Bank of England."),
    ("JP", "Japan", "Bank of Japan", "Uncollateralised overnight call rate target (-0.1% policy-rate balance rate 2016-2024)", "Asia-Pacific",
     "No policy rate from April 2013 to September 2016 in the BIS series. From March to July 2024 the target was a 0 to 0.1% range. The Bank of Japan sets its target in statements, not as a data series."),
    ("CN", "China", "People's Bank of China", "1-year Loan Prime Rate", "Asia-Pacific",
     "The BIS tracks the 1-year LPR, quoted by banks. Since mid-2024 the PBoC calls the 7-day reverse repo rate its main policy rate."),
    ("IN", "India", "Reserve Bank of India", "Policy repo rate", "Asia-Pacific", ""),
    ("CA", "Canada", "Bank of Canada", "Target for the overnight rate", "Americas", ""),
    ("AU", "Australia", "Reserve Bank of Australia", "Cash rate target", "Asia-Pacific", ""),
    ("KR", "South Korea", "Bank of Korea", "Base rate (7-day repo)", "Asia-Pacific", ""),
    ("BR", "Brazil", "Banco Central do Brasil", "Selic target", "Americas", ""),
    ("MX", "Mexico", "Banco de México", "Target for the overnight interbank rate", "Americas", ""),
    ("RU", "Russia", "Bank of Russia", "Key rate", "Europe", "Official key rate; Russia is cut off from Western markets since 2022."),
    ("CH", "Switzerland", "Swiss National Bank", "SNB policy rate", "Europe", ""),
    ("SE", "Sweden", "Sveriges Riksbank", "Policy rate (fixed repo rate)", "Europe", ""),
    ("NO", "Norway", "Norges Bank", "Policy rate (sight deposit rate)", "Europe", ""),
    ("DK", "Denmark", "Danmarks Nationalbank", "Current account / certificates of deposit rate", "Europe", "Peg to the euro: moves with the ECB."),
    ("PL", "Poland", "Narodowy Bank Polski", "Reference rate (7-day NBP bill)", "Europe", ""),
    ("CZ", "Czechia", "Czech National Bank", "2-week repo rate", "Europe", ""),
    ("HU", "Hungary", "Magyar Nemzeti Bank", "Base rate", "Europe", ""),
    ("TR", "Türkiye", "Central Bank of the Republic of Türkiye", "1-week repo rate", "Europe", ""),
    ("ID", "Indonesia", "Bank Indonesia", "BI rate (7-day reverse repo)", "Asia-Pacific", ""),
    ("SA", "Saudi Arabia", "Saudi Central Bank", "Official repo rate", "Middle East and Africa", "Peg to the US dollar: follows the Fed."),
    ("ZA", "South Africa", "South African Reserve Bank", "Repo rate", "Middle East and Africa", ""),
    ("NZ", "New Zealand", "Reserve Bank of New Zealand", "Official cash rate", "Asia-Pacific", ""),
    ("IL", "Israel", "Bank of Israel", "Bank of Israel rate", "Middle East and Africa", ""),
    ("HK", "Hong Kong SAR", "Hong Kong Monetary Authority", "Base rate", "Asia-Pacific", "Currency board: the base rate follows the Fed."),
    ("TH", "Thailand", "Bank of Thailand", "1-day repo rate", "Asia-Pacific", ""),
    ("MY", "Malaysia", "Bank Negara Malaysia", "Overnight policy rate", "Asia-Pacific", ""),
    ("PH", "Philippines", "Bangko Sentral ng Pilipinas", "Target reverse repurchase rate", "Asia-Pacific", ""),
    ("CL", "Chile", "Banco Central de Chile", "Monetary policy rate", "Americas", ""),
    ("CO", "Colombia", "Banco de la República", "Policy rate", "Americas", ""),
    ("PE", "Peru", "Banco Central de Reserva del Perú", "Reference rate", "Americas", ""),
    ("AR", "Argentina", "Banco Central de la República Argentina", "No policy rate since 10 Jul 2025", "Americas",
     "The BCRA stopped setting a policy rate in July 2025 (money-supply targeting): the series ends there."),
    ("RO", "Romania", "National Bank of Romania", "Monetary policy rate", "Europe", ""),
    ("IS", "Iceland", "Central Bank of Iceland", "Key rate (7-day term deposit)", "Europe", ""),
    ("RS", "Serbia", "National Bank of Serbia", "Key policy rate", "Europe", ""),
    ("MK", "North Macedonia", "National Bank of North Macedonia", "Policy rate", "Europe", ""),
    ("MA", "Morocco", "Bank Al-Maghrib", "Key rate", "Middle East and Africa", ""),
    ("KW", "Kuwait", "Central Bank of Kuwait", "Discount rate", "Middle East and Africa", ""),
]


def _col(fieldnames, key):
    """Column whose name is key or starts with 'key:' (the flat bulk file labels columns 'REF_AREA:Reference area')."""
    for f in fieldnames or []:
        if f == key or f.split(":", 1)[0].strip() == key:
            return f
    return None


def parse_csv(text, start=START):
    """BIS CSV (API or flat bulk file) -> {economy code: {date: value}}, daily series only, from start."""
    reader = csv.DictReader(io.StringIO(text.lstrip("﻿")))
    freq, area, period, value = (_col(reader.fieldnames, k) for k in ("FREQ", "REF_AREA", "TIME_PERIOD", "OBS_VALUE"))
    if not (area and period and value):
        raise ValueError(f"unexpected BIS columns: {reader.fieldnames}")
    out = {}
    for row in reader:
        code = row[area].split(":", 1)[0].strip()
        d = row[period].strip()
        if freq and row[freq].split(":", 1)[0].strip() != "D":
            continue
        if len(d) != 10 or d < start:
            continue
        out.setdefault(code, {})[d] = parse_float(row[value])
    return out


def fetch():
    errors = []
    for url in URLS:
        try:
            body = http_get(url.format(start=START), timeout=180, headers={"Accept": "text/csv, application/zip, */*"})
            if url.endswith(".zip"):
                with zipfile.ZipFile(io.BytesIO(body)) as z:
                    name = next(n for n in z.namelist() if n.lower().endswith(".csv"))
                    body = z.read(name)
            data = parse_csv(body.decode("utf-8", "replace"))
            if data:
                return data, url.format(start=START)
            errors.append(f"{url}: no daily series")
        except Exception as e:
            errors.append(f"{url}: {e}")
    raise RuntimeError("; ".join(errors))


def build_world(by_code, url):
    economies, missing = [], []
    for code, name, bank, rate, region, note in ECONOMIES:
        daily = by_code.get(code)
        steps = to_steps(daily, gap_days=GAP_DAYS) if daily else []
        if not steps:
            missing.append(code)
            continue
        last = max(d for d, v in daily.items() if v is not None)
        economies.append({"code": code, "economy": name, "bank": bank, "rate": rate, "region": region, "note": note,
                          "steps": steps, "last_obs": last, "latest": steps[-1][1], "last_change": steps[-1][0] if len(steps) > 1 else None})
    return {"id": "world", **SOURCE, "fetched_from": url, "economies": economies, "missing": missing}


def cross_check(by_code, origin=None):
    """BIS series against the central banks' own files, day by day since 2015, on the BIS observation days.

    Fed: midpoint of the target range. Euro area: MRO fixed rate until 17 Sep 2024, deposit facility rate after,
    as in the BIS definition. UK: Bank Rate.
    """
    origin = origin if origin is not None else {k: load_policy(k) for k in ("fed", "ecb", "boe")}
    checks = []
    for code, bank in (("US", "fed"), ("XM", "ecb"), ("GB", "boe")):
        doc, daily = origin.get(bank), by_code.get(code)
        if not doc or not daily:
            continue
        s = doc["series"]
        if bank == "fed":
            ds = sorted({d for d, _ in s["lower"]["steps"]} | {d for d, _ in s["upper"]["steps"]})
            ref = to_steps({d: (level_on(s["lower"]["steps"], d) + level_on(s["upper"]["steps"], d)) / 2 for d in ds})
            label = "Fed funds target range midpoint (New York Fed)"
        elif bank == "ecb":
            mro, dfr = s.get("mro", {}).get("steps", []), s["dfr"]["steps"]
            ds = sorted({d for d, _ in mro} | {d for d, _ in dfr} | {"2024-09-18"})
            ref = to_steps({d: (level_on(mro, d) if d < "2024-09-18" else level_on(dfr, d)) for d in ds})
            label = "MRO rate to 17 Sep 2024, deposit facility rate after (ECB)"
        else:
            ref, label = s["bank_rate"]["steps"], "Bank Rate (Bank of England)"
        dates = sorted(d for d, v in daily.items() if v is not None and d >= "2015-01-01")
        res = compare_steps(ref, to_steps(daily), dates)
        checks.append({"code": code, "bank": bank, "reference": label, **res})
    return checks


def build_boj(daily):
    return {"id": "boj", "name": "Bank of Japan", "bank": "Bank of Japan (Policy Board)", "country": "Japan",
            "source": SOURCE["source"] + ", series for Japan, compiled from Bank of Japan decisions",
            "source_url": "https://data.bis.org/topics/CBPOL/BIS,WS_CBPOL,1.0/D.JP",
            "license": SOURCE["license"], "attribution": SOURCE["attribution"],
            "headline": "policy_rate", "headline_label": "Short-term policy rate",
            "series": {"policy_rate": series_entry("Short-term policy rate (BIS definition)", daily, gap_days=GAP_DAYS)}}


def main():
    try:
        by_code, url = fetch()
    except Exception as e:
        print(f"[bis] failed, previous files kept: {e}", file=sys.stderr)
        sys.exit(1)
    world = build_world(by_code, url)
    world["checks"] = cross_check(by_code)
    write_policy(world)
    for c in world["checks"]:
        flag = "OK" if c["differ"] == 0 else "CHECK"
        print(f"[bis] cross-check {c['code']} vs {c['bank']}: {c['agree']}/{c['days']} days agree, {c['timing']} timing, {c['differ']} differ {flag} {c['examples']}")
    print(f"[bis] {len(world['economies'])} economies from {url}; missing: {', '.join(world['missing']) or 'none'}")
    if by_code.get("JP"):
        write_policy(build_boj(by_code["JP"]))
        print(f"[bis] boj: last {world['economies'][[e['code'] for e in world['economies']].index('JP')]['latest']}")


if __name__ == "__main__":
    main()
