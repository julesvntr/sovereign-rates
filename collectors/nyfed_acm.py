"""Daily collector for the Adrian, Crump and Moench (ACM) Treasury term premia (Federal Reserve Bank of New York).

Source: NY Fed, Treasury Term Premia, ACMTermPremium.xls (sheet "ACM Daily"). ACM fit a five-factor affine
term structure model on zero-coupon Treasury yields (Fed Board GSW curve) by linear regressions. For each
maturity of 1 to 10 years the file gives the fitted yield (ACMY), the risk-neutral yield (ACMRNY: the
average expected short rate over the life of the bond) and the term premium (ACMTP), with
ACMY = ACMRNY + ACMTP. Percent, zero-coupon basis.

Content from the New York Fed subject to the Terms of Use at newyorkfed.org (licence to use, copy and
distribute with that citation). Figures derived here are ours, not the New York Fed's.

The file is about 10 MB and is downloaded once per run. Kept from 1990 so that it can be compared with
Kim-Wright over the same window. Two files are written to docs/data/decomposition/: us_acm_tp and
us_acm_rny; the fitted yield is their sum and is not stored twice.
"""
import sys
from datetime import date, datetime

import xlrd

from common import DECOMP, build_curve, http_get, load_curve, merge_rows, rows_of, write_curve

URL = "https://www.newyorkfed.org/medialibrary/media/research/data_indicators/ACMTermPremium.xls"
SHEET = "ACM Daily"
HISTORY_START = "1990-01-01"
TENORS = [f"{n}Y" for n in range(1, 11)]
COMMON = {
    "issuer": "US Treasury",
    "source_url": "https://www.newyorkfed.org/research/data_indicators/term-premia-tabs",
    "license": "Content from the New York Fed subject to the Terms of Use at newyorkfed.org",
}
FILES = {
    "us_acm_tp": ("ACMTP", {"name": "US term premium (ACM)",
                            "source": "Federal Reserve Bank of New York, ACM term premia (ACMTP01 to ACMTP10)",
                            "basis": "Model term premium on a zero-coupon Treasury, %"}),
    "us_acm_rny": ("ACMRNY", {"name": "US risk-neutral yield (ACM)",
                              "source": "Federal Reserve Bank of New York, ACM risk-neutral yields (ACMRNY01 to ACMRNY10)",
                              "basis": "Average expected short rate over the maturity (model), zero-coupon, %"}),
}


def parse_date(cell, datemode):
    """'02-Jan-1990' text or an Excel serial date -> ISO date, or None."""
    if isinstance(cell, float):
        try:
            return xlrd.xldate.xldate_as_datetime(cell, datemode).date().isoformat()
        except Exception:
            return None
    text = str(cell).strip()
    for fmt in ("%d-%b-%Y", "%Y-%m-%d", "%m/%d/%Y"):
        try:
            return datetime.strptime(text, fmt).date().isoformat()
        except ValueError:
            pass
    return None


def num(cell):
    if isinstance(cell, (int, float)):
        return float(cell)
    try:
        return float(str(cell).strip())
    except ValueError:
        return None


def parse_rows(rows, datemode=0):
    """Rows of the ACM Daily sheet (header row with DATE first) -> ({file id: {date: values}}, max |Y - RNY - TP|)."""
    rows = iter(rows)
    header = None
    for row in rows:
        if row and str(row[0]).strip().upper() == "DATE":
            header = [str(c).strip().upper() for c in row]
            break
    if header is None:
        raise ValueError("no DATE header in the ACM sheet")
    col = {name: i for i, name in enumerate(header)}
    idx = {p: [col[f"{p}{n:02d}"] for n in range(1, 11)] for p in ("ACMY", "ACMTP", "ACMRNY")}
    out = {fid: {} for fid in FILES}
    worst = 0.0
    for row in rows:
        if not row:
            continue
        d = parse_date(row[0], datemode)
        if d is None or d < HISTORY_START:
            continue
        vals = {p: [num(row[i]) if i < len(row) else None for i in ix] for p, ix in idx.items()}
        for fid, (prefix, _) in FILES.items():
            out[fid][d] = vals[prefix]
        for y, rn, tp in zip(vals["ACMY"], vals["ACMRNY"], vals["ACMTP"]):
            if None not in (y, rn, tp):
                worst = max(worst, abs(y - rn - tp))
    return out, worst


def fetch():
    book = xlrd.open_workbook(file_contents=http_get(URL, timeout=180))
    sheet = book.sheet_by_name(SHEET)
    return parse_rows((sheet.row_values(r) for r in range(sheet.nrows)), book.datemode)


def collect(fetched, existing):
    out = {}
    for fid, (_, meta) in FILES.items():
        rows = merge_rows(rows_of(existing.get(fid)), fetched.get(fid, {}))
        out[fid] = build_curve({"id": fid, **meta, **COMMON}, TENORS, rows, decimals=3, start=HISTORY_START)
    return out


def main():
    try:
        fetched, worst = fetch()
    except Exception as e:
        print(f"[nyfed_acm] download or parse failed, files left unchanged: {e}", file=sys.stderr)
        sys.exit(1)
    print(f"[nyfed_acm] check: max |ACMY - ACMRNY - ACMTP| = {worst:.4f} pp")
    curves = collect(fetched, {fid: load_curve(fid, DECOMP) for fid in FILES})
    if not any(c["dates"] for c in curves.values()):
        print("[nyfed_acm] no data, files left unchanged", file=sys.stderr)
        sys.exit(1)
    for c in curves.values():
        write_curve(c, DECOMP)
        print(f"[nyfed_acm] {c['id']}: {len(c['dates'])} days, {c['dates'][0]} to {c['dates'][-1]}")
    lag = (date.today() - date.fromisoformat(curves["us_acm_tp"]["dates"][-1])).days
    if lag > 45:
        print(f"[nyfed_acm] warning: last observation is {lag} days old", file=sys.stderr)


if __name__ == "__main__":
    main()
