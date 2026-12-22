"""Daily collector for Italian government bond yields from the Banca d'Italia (Infostat), no key.

Source: Banca d'Italia, Infostat, table BMK0200: yields of benchmark BTPs at 3, 5, 10 and 30 years on the
MTS wholesale market, daily. The Banca d'Italia publishes this table with a lag of about six weeks: the
site shows the date of the last observation next to every Italian figure. They are gross yields to maturity
(methods note of the Financial Market report, tables BMK0100, BMK0200 and QMOT0100). Annual compounding is
checked, not quoted: the bank's auction yields (table TDEE0123) equal the annually compounded yield of the
allotment price, and the benchmark yields of the auction days sit closer to it than to the semi-annual one.

Reuse: Banca d'Italia statistics are released under CC BY 4.0. Mention: "Source: Banca d'Italia",
and that the data were reshaped (one column per maturity).
The export is a zip holding one wide CSV (one column per series). Writes docs/data/curves/it.json.
"""
import csv
import io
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
    "basis": "Gross yield to maturity of the benchmark BTP (annual compounding), %",
}
# Series of table BMK0200 (wide CSV, one column per series, ';' separated, dates YYYY/MM/DD):
# MFN_BMK.D.020.922.0.EUR.2nn is the benchmark BTP yield at nn years (the monthly means of the four series
# equal the 3, 5, 10 and 30-year columns of table BMK0100 as printed in the Financial Market report).
SERIES = {"MFN_BMK.D.020.922.0.EUR.203": "3Y", "MFN_BMK.D.020.922.0.EUR.205": "5Y",
          "MFN_BMK.D.020.922.0.EUR.210": "10Y", "MFN_BMK.D.020.922.0.EUR.230": "30Y"}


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


def parse_wide(text):
    """BMK0200 CSV -> {ISO date: [values in TENORS order]}. Fails loudly if a BTP series is missing."""
    reader = csv.reader(io.StringIO(text), delimiter=";")
    header = [h.strip() for h in next(reader, [])]
    if not header or header[0] != "DATA_OSS":
        raise ValueError(f"unexpected header: {header[:3]}")
    col = {SERIES[h]: i for i, h in enumerate(header) if h in SERIES}
    missing = [t for t in TENORS if t not in col]
    if missing:
        raise ValueError(f"BTP series not found for {missing}; header: {header}")
    out = {}
    for row in reader:
        try:
            d = datetime.strptime(row[0].strip(), "%Y/%m/%d").date().isoformat()
        except (ValueError, IndexError):
            continue
        vals = [parse_float(row[col[t]]) if col[t] < len(row) else None for t in TENORS]
        if any(v is not None for v in vals):
            out[d] = vals
    return out


def fetch():
    members = read_zip(http_get(URL, timeout=180))
    rows = {}
    for _, text in members:
        rows = merge_rows(rows, parse_wide(text))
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
