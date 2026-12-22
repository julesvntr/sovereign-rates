"""Daily collector for Spanish government bond yields from the Banco de España, no key.

Source: Banco de España, statistics, dataset "Daily interest rates" (file ead002.csv, one column per series).
Kept: secondary market yields on non-stripped State bonds and obligations at 3, 5, 10 and 15 years and on
Letras del Tesoro (1 to 3 months, and 1 year), "conjunto del mercado", simple spot transactions. They are
averages over the day's outright transactions in each maturity bucket computed by the Banco de España,
not a fitted curve: a thin day can be missing or noisy. The bank's description of the
bill series reads "tipo medio" (average rate); its 1 to 3 month bucket covers bills of 34 to 94 days.

Reuse: free, with the mention "Source: Banco de España" and without altering the data.
The file is small enough (about 4 MB) to read whole on every run. Writes docs/data/curves/es.json.
"""
import csv
import io
import sys
from datetime import date

from common import build_curve, http_get, load_curve, merge_rows, parse_float, rows_of, write_curve

URL = "https://www.bde.es/webbe/es/estadisticas/compartido/datos/csv/ead002.csv"
# Series code (first header row) -> tenor. Codes are stable; aliases in the third row are not.
SERIES = {"D_DTES00B7": "3M", "D_DTES00U7": "1Y", "D_G0B1F0ZN": "3Y", "D_G0B1F0ZO": "5Y", "D_G0B1F0ZP": "10Y", "D_G0B1F0ZQ": "15Y"}
TENORS = list(SERIES.values())
MONTHS = {"ENE": 1, "FEB": 2, "MAR": 3, "ABR": 4, "MAY": 5, "JUN": 6, "JUL": 7, "AGO": 8, "SEP": 9, "OCT": 10, "NOV": 11, "DIC": 12}
META = {
    "id": "es", "name": "Spain", "issuer": "Kingdom of Spain",
    "source": "Banco de España, daily interest rates (ead002): secondary market yields on State debt",
    "source_url": "https://www.bde.es/webbe/en/estadisticas/temas/tipos-interes.html",
    "license": "Free reuse without alteration, with source acknowledgement (Source: Banco de España)",
    "basis": "Average yield of the day's outright transactions per maturity bucket, %",
}


def parse_date(text):
    """'02 ENE 1979' -> '1979-01-02', or None."""
    parts = text.strip().upper().split()
    if len(parts) != 3 or parts[1] not in MONTHS:
        return None
    try:
        return date(int(parts[2]), MONTHS[parts[1]], int(parts[0])).isoformat()
    except ValueError:
        return None


def parse_csv(text):
    rows = list(csv.reader(io.StringIO(text.lstrip("﻿"))))
    if not rows:
        return {}
    col = {SERIES[c.strip()]: i for i, c in enumerate(rows[0]) if c.strip() in SERIES}
    missing = [t for t in TENORS if t not in col]
    if missing:
        raise ValueError(f"series not found in ead002.csv: {missing}")
    out = {}
    for r in rows:
        d = parse_date(r[0]) if r else None
        if not d:
            continue
        vals = [parse_float(r[col[t]]) if col[t] < len(r) else None for t in TENORS]
        if any(v is not None for v in vals):
            out[d] = vals
    return out


def fetch():
    return parse_csv(http_get(URL, timeout=120).decode("latin-1"))


def collect(fetcher=fetch, existing=None):
    return build_curve(META, TENORS, merge_rows(rows_of(existing), fetcher()), decimals=3)


def main():
    curve = collect(existing=load_curve("es"))
    if not curve["dates"]:
        print("[banco_espana] no data, file left unchanged", file=sys.stderr)
        sys.exit(1)
    write_curve(curve)
    print(f"[banco_espana] es: {len(curve['dates'])} days, {curve['dates'][0]} to {curve['dates'][-1]}")


if __name__ == "__main__":
    main()
