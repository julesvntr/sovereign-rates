"""Daily collector for Italian government bond yields from the Banca d'Italia (Infostat), no key.

Source: Banca d'Italia, Infostat, table BMK0200: yields of benchmark BTPs at 3, 5, 10 and 30 years on the
MTS wholesale market, daily. The Banca d'Italia publishes this table with a lag of about six weeks: the
site shows the date of the last observation next to every Italian figure.

Reuse: Banca d'Italia statistics are released under CC BY 4.0. Mention: "Source: Banca d'Italia",
and that the data were reshaped (one column per maturity).
The export is a zip holding one CSV. Writes docs/data/curves/it.json.
"""
import csv
import io
import re
import sys
import zipfile
from datetime import datetime

from common import build_curve, http_get, load_curve, merge_rows, parse_float, rows_of, write_curve

URL = "https://a2a.bancaditalia.it/infostat/dataservices/export/EN/CSV/DATA/CUBE/BANKITALIA/DIFF/BMK0200"
TENORS = ["3Y", "5Y", "10Y", "30Y"]
META = {
    "id": "it", "name": "Italy", "issuer": "Republic of Italy (BTP)",
    "source": "Banca d'Italia, Infostat, table BMK0200: benchmark BTP yields on the MTS market",
    "source_url": "https://infostat.bancaditalia.it/inquiry/home?spyglass/taxo:CUBESET=/PUBBL_00/PUBBL_00_03/PUBBL_00_03_04",
    "license": "CC BY 4.0 (Source: Banca d'Italia; reshaped into one column per maturity)",
    "basis": "Yield of the benchmark BTP (gross, annual compounding), %",
}
DATE_COLS = ("TIME_PERIOD", "DATA_OSS", "DATE", "OBS_DATE", "DATA")
VALUE_COLS = ("OBS_VALUE", "VALORE", "VALUE", "OBS")


def read_zip(blob):
    """Zip export -> list of (name, text) for every CSV member."""
    out = []
    with zipfile.ZipFile(io.BytesIO(blob)) as z:
        for name in z.namelist():
            if name.lower().endswith(".csv"):
                raw = z.read(name)
                try:
                    out.append((name, raw.decode("utf-8-sig")))
                except UnicodeDecodeError:
                    out.append((name, raw.decode("latin-1")))
    return out


def parse_date(text):
    text = text.strip()
    for fmt in ("%Y-%m-%d", "%d/%m/%Y", "%Y%m%d", "%d-%m-%Y"):
        try:
            return datetime.strptime(text, fmt).date().isoformat()
        except ValueError:
            continue
    return None


def tenor_of(text):
    """Find the BTP maturity in a series key or description: '10 years', '10 anni', '10Y', 'BTP10', ..."""
    t = text.upper()
    for n in ("30", "10", "5", "3"):
        if re.search(rf"(?<!\d){n}\s*(YEARS?|ANNI|Y\b|YR)", t) or re.search(rf"BTP\D{{0,3}}{n}(?!\d)", t):
            return f"{n}Y"
    return None


def parse_long(text):
    """Long CSV (one observation per row) -> {ISO date: [values]}; maturity read from the other columns."""
    sample = text[:4096]
    delim = ";" if sample.count(";") > sample.count(",") else ","
    reader = csv.DictReader(io.StringIO(text), delimiter=delim)
    fields = [f.strip() for f in (reader.fieldnames or [])]
    up = {f.upper(): f for f in fields}
    dcol = next((up[c] for c in DATE_COLS if c in up), None)
    vcol = next((up[c] for c in VALUE_COLS if c in up), None)
    if not dcol or not vcol:
        raise ValueError(f"unrecognised columns: {fields}")
    out = {}
    for row in reader:
        row = {(k or "").strip(): (v or "") for k, v in row.items()}
        d = parse_date(row.get(dcol, ""))
        if not d:
            continue
        tenor = tenor_of(" ".join(v for k, v in row.items() if k not in (dcol, vcol)))
        if tenor not in TENORS:
            continue
        out.setdefault(d, [None] * len(TENORS))[TENORS.index(tenor)] = parse_float(row.get(vcol))
    return out


def fetch():
    members = read_zip(http_get(URL, timeout=180))
    rows = {}
    for name, text in members:
        lines = text.splitlines()
        print(f"[bancaditalia] {name}: {len(lines)} lines; header: {lines[0][:300] if lines else ''}")
        for line in lines[1:3]:
            print(f"[bancaditalia]   {line[:300]}")
        try:
            rows = merge_rows(rows, parse_long(text))
        except ValueError as e:
            print(f"[bancaditalia] {name}: {e}", file=sys.stderr)
    return rows


def collect(fetcher=fetch, existing=None):
    return build_curve(META, TENORS, merge_rows(rows_of(existing), fetcher()), decimals=3)


def main():
    curve = collect(existing=load_curve("it"))
    if not curve["dates"]:
        print("[bancaditalia] no data, file left unchanged", file=sys.stderr)
        sys.exit(1)
    write_curve(curve)
    print(f"[bancaditalia] it: {len(curve['dates'])} days, {curve['dates'][0]} to {curve['dates'][-1]}")


if __name__ == "__main__":
    main()
