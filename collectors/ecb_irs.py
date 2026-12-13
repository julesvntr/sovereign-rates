"""Monthly collector for the ECB long-term interest rates for convergence purposes (10-year government bonds).

Source: European Central Bank, Data Portal, dataset IRS ("Maastricht" convergence yields), key
IRS/M.<country>.L.L40.CI.0000.EUR.N.Z: monthly average secondary market yield of 10-year central government
bonds, harmonised across EU countries, in percent. It is the only free series with a clear licence that
covers France, and it reaches back before 2000, so it carries the long history of the euro spreads
(2011-2012 included) on one homogeneous basis.

Reuse: ECB statistics, free reuse with source acknowledgement. Writes docs/data/spreads/irs_monthly.json.
"""
import csv
import io
import json
import sys
from datetime import UTC, datetime

from common import DATA, http_get, parse_float

COUNTRIES = ["DE", "FR", "IT", "ES"]
URL = "https://data-api.ecb.europa.eu/service/data/IRS/M.{c}.L.L40.CI.0000.EUR.N.Z?startPeriod=1999-01&format=csvdata"
OUT = DATA / "spreads" / "irs_monthly.json"


def parse_csv(text):
    """ECB csvdata -> {country: {YYYY-MM: value}}."""
    out = {}
    for row in csv.DictReader(io.StringIO(text.lstrip("﻿"))):
        c, m, v = (row.get("REF_AREA") or "").strip(), (row.get("TIME_PERIOD") or "").strip(), parse_float(row.get("OBS_VALUE"))
        if c and len(m) == 7 and v is not None:
            out.setdefault(c, {})[m] = v
    return out


def fetch():
    return parse_csv(http_get(URL.format(c="+".join(COUNTRIES)), timeout=120).decode("utf-8"))


def build(series):
    months = sorted({m for s in series.values() for m in s})
    return {
        "generated_at": datetime.now(UTC).isoformat(timespec="seconds"),
        "source": "European Central Bank, long-term interest rates for convergence purposes (dataset IRS)",
        "source_url": "https://data.ecb.europa.eu/data/datasets/IRS",
        "license": "ECB statistics, free reuse with source acknowledgement",
        "basis": "Monthly average secondary market yield of 10-year central government bonds, %",
        "countries": [c for c in COUNTRIES if c in series],
        "months": months,
        "values": {c: [series[c].get(m) for m in months] for c in COUNTRIES if c in series},
    }


def main():
    series = fetch()
    if not series.get("DE"):
        print("[ecb_irs] no German series, file left unchanged", file=sys.stderr)
        sys.exit(1)
    OUT.parent.mkdir(parents=True, exist_ok=True)
    out = build(series)
    OUT.write_text(json.dumps(out, separators=(",", ":")), encoding="utf-8")
    print(f"[ecb_irs] {', '.join(out['countries'])}: {out['months'][0]} to {out['months'][-1]}")


if __name__ == "__main__":
    main()
