"""Annual nominal GDP of France, Italy and Spain from Eurostat, used to weight the euro area stress index.

Source: Eurostat, dataset nama_10_gdp (GDP and main components), B1GQ at current prices, million euro.
Reuse: Commission reuse decision, CC BY 4.0, "Source: Eurostat". Writes docs/data/macro/gdp.json.
"""
import json
import sys
from datetime import UTC, datetime

from common import DATA, http_get

COUNTRIES = ["FR", "IT", "ES", "DE"]
URL = ("https://ec.europa.eu/eurostat/api/dissemination/statistics/1.0/data/nama_10_gdp?format=JSON&lang=EN"
       "&na_item=B1GQ&unit=CP_MEUR&sinceTimePeriod=1999&" + "&".join(f"geo={c}" for c in COUNTRIES))
OUT = DATA / "macro" / "gdp.json"


def parse_jsonstat(doc):
    """Eurostat JSON-stat 2.0 -> {country: {year: value}} for a query with one na_item and one unit."""
    dims = doc["id"]
    sizes = doc["size"]
    index = {d: doc["dimension"][d]["category"]["index"] for d in dims}
    inv = {d: {v: k for k, v in index[d].items()} for d in dims}
    out = {}
    for flat, value in doc.get("value", {}).items():
        flat = int(flat)
        pos = {}
        for d, n in zip(reversed(dims), reversed(sizes)):
            pos[d] = flat % n
            flat //= n
        out.setdefault(inv["geo"][pos["geo"]], {})[inv["time"][pos["time"]]] = value
    return out


def main():
    data = parse_jsonstat(json.loads(http_get(URL, timeout=120)))
    if not data:
        print("[eurostat] empty response, file left unchanged", file=sys.stderr)
        sys.exit(1)
    OUT.parent.mkdir(parents=True, exist_ok=True)
    out = {"generated_at": datetime.now(UTC).isoformat(timespec="seconds"),
           "source": "Eurostat, nama_10_gdp, GDP at current prices (B1GQ, CP_MEUR)", "license": "CC BY 4.0 (Source: Eurostat)",
           "unit": "million EUR", "values": {c: dict(sorted(v.items())) for c, v in sorted(data.items())}}
    OUT.write_text(json.dumps(out, indent=1), encoding="utf-8")
    print(f"[eurostat] GDP for {', '.join(out['values'])}, last year {max(max(v) for v in out['values'].values())}")


if __name__ == "__main__":
    main()
