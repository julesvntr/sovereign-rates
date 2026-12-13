"""Monthly inputs of the BTP-Bund spread model, other than the fiscal vintages (see ameco_vintages.py).

  - ECB asset purchases: monthly net purchases of public sector securities by country under the PSPP (from
    March 2015) and the PEPP (from March 2020), EUR million. Two wide CSV files published by the ECB; numbers
    may carry thousands separators inside quotes. Reuse: ECB statistics, free with acknowledgement.
  - Eurostat gov_10q_ggdebt: quarterly general government consolidated gross debt, EUR million (CC BY 4.0).
  - Economic Policy Uncertainty, newspaper-based monthly indices for Italy, France, Germany and Spain
    (Baker, Bloom and Davis, www.PolicyUncertainty.com, free use with attribution). Taken from the authors'
    workbook, not from FRED, whose terms forbid storing its content.
  - New CISS, euro area and United States, daily, averaged by month (ECB Data Portal, dataset CISS).

Each block is written to its own file in docs/data/spread_model/inputs/; a failed source keeps its previous
file. The run fails only if every source fails.
"""
import csv
import io
import json
import sys
from datetime import UTC, datetime

from common import DATA, http_get, parse_float

OUT = DATA / "spread_model" / "inputs"
PSPP_URL = "https://www.ecb.europa.eu/mopo/pdf/PSPP_breakdown_history.csv"
PEPP_URL = "https://www.ecb.europa.eu/mopo/pdf/PEPP_public_sector_securities_breakdown_history.csv"
DEBT_URL = ("https://ec.europa.eu/eurostat/api/dissemination/statistics/1.0/data/gov_10q_ggdebt?format=JSON&lang=EN"
            "&unit=MIO_EUR&sector=S13&na_item=GD&geo=IT&geo=FR&geo=DE&geo=ES&sinceTimePeriod=2010-Q1")
EPU_URL = "https://www.policyuncertainty.com/media/Europe_Policy_Uncertainty_Data.xlsx"
CISS_URL = "https://data-api.ecb.europa.eu/service/data/CISS/D.U2+US.Z0Z.4F.EC.SS_CIN.IDX?startPeriod=1998-01-01&format=csvdata"
COUNTRY_NAMES = {"Italy": "IT", "France": "FR", "Germany": "DE", "Spain": "ES"}
MONTHS = {m: i + 1 for i, m in enumerate(["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"])}
STAMP = lambda: datetime.now(UTC).isoformat(timespec="seconds")


def number(cell):
    return parse_float((cell or "").replace(",", "").replace(" ", ""))


def month_label(cell):
    """'31/03/2015' or 'Mar-20' -> '2015-03' / '2020-03'; None otherwise."""
    cell = (cell or "").strip()
    parts = cell.split("/")
    if len(parts) == 3 and parts[2].isdigit():
        return f"{int(parts[2]):04d}-{int(parts[1]):02d}"
    parts = cell.split("-")
    if len(parts) == 2 and parts[0][:3] in MONTHS and parts[1].isdigit():
        y = int(parts[1])
        return f"{y + 2000 if y < 100 else y:04d}-{MONTHS[parts[0][:3]]:02d}"
    return None


def parse_purchases(text):
    """ECB breakdown CSV -> {country code: {YYYY-MM: net purchases}} from the first table (monthly net purchases)."""
    rows = list(csv.reader(io.StringIO(text.lstrip("﻿"))))
    out, months = {}, None
    for row in rows:
        if months is None:
            labels = [month_label(c) for c in row[1:]]
            if sum(x is not None for x in labels) >= 2:
                months = labels
            continue
        name = (row[0] if row else "").strip().removeprefix("the ").strip()
        if not name:
            if out:
                break
            continue
        code = COUNTRY_NAMES.get(name)
        if code:
            out[code] = {m: number(c) for m, c in zip(months, row[1:]) if m and number(c) is not None}
        elif name.lower().startswith("total"):
            break
    if months is None or "IT" not in out:
        raise ValueError("purchase table not found")
    return out


def parse_jsonstat_quarterly(doc):
    """Eurostat JSON-stat with geo and time varying -> {geo: {YYYY-Qn: value}}."""
    dims, sizes = doc["id"], doc["size"]
    inv = {d: {v: k for k, v in doc["dimension"][d]["category"]["index"].items()} for d in dims}
    out = {}
    for flat, value in doc.get("value", {}).items():
        flat, pos = int(flat), {}
        for d, n in zip(reversed(dims), reversed(sizes)):
            pos[d] = flat % n
            flat //= n
        out.setdefault(inv["geo"][pos["geo"]], {})[inv["time"][pos["time"]]] = value
    return {g: dict(sorted(v.items())) for g, v in out.items()}


def parse_epu(raw):
    """EPU workbook bytes -> {country code: {YYYY-MM: index}} from the sheet whose header has Year, Month and the indices."""
    import openpyxl

    wb = openpyxl.load_workbook(io.BytesIO(raw), read_only=True, data_only=True)
    for ws in wb.worksheets:
        header, out = None, {}
        for row in ws.iter_rows(values_only=True):
            cells = ["" if c is None else str(c).strip() for c in row]
            if header is None:
                if "Year" in cells and "Month" in cells and any(c.endswith("_News_Index") for c in cells):
                    header = cells
                continue
            try:
                y, m = int(float(cells[header.index("Year")])), int(float(cells[header.index("Month")]))
            except (ValueError, IndexError):
                continue
            for name, code in COUNTRY_NAMES.items():
                col = f"{name}_News_Index"
                if col in header:
                    v = parse_float(cells[header.index(col)])
                    if v is not None:
                        out.setdefault(code, {})[f"{y:04d}-{m:02d}"] = round(v, 4)
        if out.get("IT"):
            return out
    raise ValueError("EPU sheet not found")


def parse_ciss(text):
    """ECB csvdata (daily) -> {area: {YYYY-MM: monthly mean}} with the number of days behind each mean."""
    acc = {}
    for row in csv.DictReader(io.StringIO(text.lstrip("﻿"))):
        area, d, v = (row.get("REF_AREA") or "").strip(), (row.get("TIME_PERIOD") or "").strip(), parse_float(row.get("OBS_VALUE"))
        if area and len(d) == 10 and v is not None:
            acc.setdefault(area, {}).setdefault(d[:7], []).append(v)
    return {a: {m: round(sum(v) / len(v), 5) for m, v in sorted(ms.items())} for a, ms in acc.items()}


def write(name, payload):
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / f"{name}.json").write_text(json.dumps({"generated_at": STAMP(), **payload}, separators=(",", ":")), encoding="utf-8")


def purchases():
    pspp = parse_purchases(http_get(PSPP_URL, timeout=120).decode("utf-8", "replace"))
    pepp = parse_purchases(http_get(PEPP_URL, timeout=120).decode("utf-8", "replace"))
    write("ecb_purchases", {"source": "European Central Bank, PSPP and PEPP breakdowns of public sector securities by country",
                            "source_url": "https://www.ecb.europa.eu/mopo/implement/app/html/index.en.html",
                            "license": "ECB statistics, free reuse with source acknowledgement",
                            "unit": "EUR million, monthly net purchases", "pspp": pspp, "pepp": pepp})
    return f"PSPP to {max(pspp['IT'])}, PEPP to {max(pepp['IT'])}"


def debt():
    data = parse_jsonstat_quarterly(json.loads(http_get(DEBT_URL, timeout=120)))
    if "IT" not in data:
        raise ValueError("no Italian debt")
    write("gov_debt", {"source": "Eurostat, gov_10q_ggdebt, general government consolidated gross debt (S13, GD)",
                       "source_url": "https://doi.org/10.2908/GOV_10Q_GGDEBT", "license": "CC BY 4.0, Source: Eurostat",
                       "unit": "EUR million", "values": data})
    return f"debt to {max(data['IT'])}"


def epu():
    data = parse_epu(http_get(EPU_URL, timeout=120))
    write("epu", {"source": "Baker, Bloom and Davis, Measuring Economic Policy Uncertainty, www.PolicyUncertainty.com",
                  "source_url": "https://www.policyuncertainty.com/europe_monthly.html",
                  "license": "Free use with attribution to the authors, the paper and the website",
                  "unit": "index, newspaper-based", "values": data})
    return f"EPU to {max(data['IT'])}"


def ciss():
    data = parse_ciss(http_get(CISS_URL, timeout=180).decode("utf-8"))
    if "U2" not in data:
        raise ValueError("no euro area CISS")
    write("ciss", {"source": "European Central Bank, new Composite Indicator of Systemic Stress (CISS), daily, monthly average",
                   "source_url": "https://data.ecb.europa.eu/data/datasets/CISS", "license": "ECB statistics, free reuse with source acknowledgement",
                   "unit": "index, monthly mean of daily values", "values": data})
    return f"CISS to {max(data['U2'])}"


def main():
    ok = 0
    for name, job in [("purchases", purchases), ("debt", debt), ("epu", epu), ("ciss", ciss)]:
        try:
            print(f"[spread_inputs] {name}: {job()}")
            ok += 1
        except Exception as e:
            print(f"[spread_inputs] {name} failed, previous file kept: {e}", file=sys.stderr)
    if not ok:
        sys.exit(1)


if __name__ == "__main__":
    main()
