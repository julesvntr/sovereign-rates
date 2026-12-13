"""Daily collector for the euro area government yield curves of the ECB (data-api.ecb.europa.eu), no key.

Source: European Central Bank, Data Portal, dataset YC. The ECB fits a Svensson model every TARGET2
business day on euro area central government bonds, from 3 months to 30 years, and publishes two curves:
  - AAA: bonds of issuers rated triple A (changing composition: today mainly Germany, the Netherlands,
    Luxembourg and a few others), key YC/B.U2.EUR.4F.G_N_A.SV_C_YM.SR_<tenor>
  - All: bonds of all euro area central governments, key YC/B.U2.EUR.4F.G_N_C.SV_C_YM.SR_<tenor>
The series kept here are spot (zero-coupon) rates, continuously compounded, in percent. They differ by
construction from the US par yields: see docs/methodology.html.

Reuse: the ECB allows reuse of its statistics, free of charge, provided the source is acknowledged.
Writes docs/data/curves/ea_aaa.json and ea_all.json. A failed curve keeps its previous file.
"""
import csv
import io
import sys
from datetime import date, timedelta

from common import START, build_curve, http_get, load_curve, merge_rows, parse_float, rows_of, write_curve

URL = "https://data-api.ecb.europa.eu/service/data/YC/B.U2.EUR.4F.{curve}.SV_C_YM.{tenors}?startPeriod={start}&format=csvdata"
TENORS = ["3M", "6M", "1Y", "2Y", "3Y", "5Y", "7Y", "10Y", "15Y", "20Y", "30Y"]
BASE = {
    "source": "European Central Bank, Data Portal, euro area yield curves (dataset YC)",
    "license": "ECB statistics, free reuse with source acknowledgement",
    "basis": "Spot (zero-coupon) rate, Svensson model, continuous compounding, %",
}
CURVES = [
    {"id": "ea_aaa", "key": "G_N_A", "name": "Euro area AAA", "issuer": "Euro area AAA-rated governments",
     "source_url": "https://data.ecb.europa.eu/data/datasets/YC/YC.B.U2.EUR.4F.G_N_A.SV_C_YM.SR_10Y"},
    {"id": "ea_all", "key": "G_N_C", "name": "Euro area (all issuers)", "issuer": "All euro area central governments",
     "source_url": "https://data.ecb.europa.eu/data/datasets/YC/YC.B.U2.EUR.4F.G_N_C.SV_C_YM.SR_10Y"},
]
OVERLAP_DAYS = 10  # refetch a few days back: the ECB can revise the latest observations


def parse_csv(text):
    """ECB csvdata -> {ISO date: [values in TENORS order]}; the tenor is the last part of the series KEY."""
    idx = {t: i for i, t in enumerate(TENORS)}
    out = {}
    for row in csv.DictReader(io.StringIO(text.lstrip("﻿"))):
        tenor = (row.get("KEY") or "").rsplit(".", 1)[-1].removeprefix("SR_")
        d = (row.get("TIME_PERIOD") or "").strip()
        if tenor not in idx or len(d) != 10:
            continue
        out.setdefault(d, [None] * len(TENORS))[idx[tenor]] = parse_float(row.get("OBS_VALUE"))
    return out


def fetch(curve_key, start):
    tenors = "+".join(f"SR_{t}" for t in TENORS)
    return parse_csv(http_get(URL.format(curve=curve_key, tenors=tenors, start=start), timeout=120).decode("utf-8"))


def start_for(existing):
    if not existing or not existing.get("dates") or existing["dates"][0] > "2015-01-10":
        return START
    return (date.fromisoformat(existing["dates"][-1]) - timedelta(days=OVERLAP_DAYS)).isoformat()


def collect(spec, fetcher=fetch, existing=None):
    rows = merge_rows(rows_of(existing), fetcher(spec["key"], start_for(existing)))
    meta = {**BASE, **{k: v for k, v in spec.items() if k != "key"}}
    return build_curve(meta, TENORS, rows, decimals=3)


def main():
    ok = 0
    for spec in CURVES:
        try:
            curve = collect(spec, existing=load_curve(spec["id"]))
            if not curve["dates"]:
                raise ValueError("empty curve")
            write_curve(curve)
            ok += 1
            print(f"[ecb] {spec['id']}: {len(curve['dates'])} days, {curve['dates'][0]} to {curve['dates'][-1]}")
        except Exception as e:  # one failing curve does not block the other
            print(f"[ecb] {spec['id']} failed: {e}", file=sys.stderr)
    if ok == 0:
        sys.exit(1)


if __name__ == "__main__":
    main()
