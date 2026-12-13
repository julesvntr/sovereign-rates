"""Euro area sovereign spreads against Germany, recomputed after every collection.

Two layers, kept apart because they are not on the same basis:
  - daily 10-year spreads of Italy and Spain over the Bundesbank Svensson 10-year rate, since 2008, from the
    country curves in docs/data/curves/ (Italy is published with a lag of about six weeks);
  - monthly 10-year spreads of France, Italy and Spain over Germany since 1999, from the ECB convergence
    yields in docs/data/spreads/irs_monthly.json. France has no free daily series with a republication licence,
    so OAT-Bund is monthly only.

Writes docs/data/spreads.json. Spreads are in basis points, rounded to 0.1.
"""
import bisect
import json
import sys
from datetime import UTC, date, datetime, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "docs" / "data"
OUT = DATA / "spreads.json"
DAILY = {"IT": "it", "ES": "es"}
MONTHLY = ["FR", "IT", "ES"]
WINDOWS = {"1w": 7, "1m": 30, "1y": 365}


def load(path):
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else None


def tenor_series(curve, tenor="10Y"):
    """Curve dict -> {date: value} at one tenor, nulls dropped."""
    if not curve or tenor not in curve["tenors"]:
        return {}
    k = curve["tenors"].index(tenor)
    return {d: row[k] for d, row in zip(curve["dates"], curve["values"]) if row[k] is not None}


def spread_series(country, bund):
    """Dates both legs share -> [(date, bp)]."""
    return [(d, round((v - bund[d]) * 100, 1)) for d, v in sorted(country.items()) if d in bund]


def change(points, window_days):
    """Change in bp from the last point on or before (last date - window) to the last point."""
    if len(points) < 2:
        return None
    dates = [d for d, _ in points]
    target = (date.fromisoformat(dates[-1]) - timedelta(days=window_days)).isoformat()
    i = bisect.bisect_right(dates, target) - 1
    return None if i < 0 else round(points[-1][1] - points[i][1], 1)


def stats(points):
    vals = [v for _, v in points]
    last = points[-1]
    return {"date": last[0], "bp": last[1], "changes": {w: change(points, n) for w, n in WINDOWS.items()},
            "max": list(max(points, key=lambda p: p[1])), "min": list(min(points, key=lambda p: p[1])),
            "percentile": round(100 * sum(v <= last[1] for v in vals) / len(vals), 1)}


def monthly_spreads(irs):
    if not irs or "DE" not in irs["values"]:
        return None
    de = irs["values"]["DE"]
    bp = {}
    for c in MONTHLY:
        if c not in irs["values"]:
            continue
        bp[c] = [None if a is None or b is None else round((a - b) * 100, 1) for a, b in zip(irs["values"][c], de)]
    return {"months": irs["months"], "bp": bp, "source": irs["source"], "basis": irs["basis"]}


def build(curves, irs):
    bund = tenor_series(curves.get("de"))
    daily = {}
    for c, cid in DAILY.items():
        pts = spread_series(tenor_series(curves.get(cid)), bund)
        if pts:
            daily[c] = {"dates": [d for d, _ in pts], "bp": [v for _, v in pts], "stats": stats(pts),
                        "source": curves[cid]["source"], "basis": curves[cid]["basis"]}
    monthly = monthly_spreads(irs)
    mstats = {}
    if monthly:
        for c, vals in monthly["bp"].items():
            pts = [(m, v) for m, v in zip(monthly["months"], vals) if v is not None]
            if pts:
                s = stats([(m + "-15", v) for m, v in pts])  # mid-month date so 1m and 1y windows land on a month
                s["date"] = pts[-1][0]
                s["max"][0], s["min"][0] = s["max"][0][:7], s["min"][0][:7]
                mstats[c] = s
        monthly["stats"] = mstats
    return {
        "generated_at": datetime.now(UTC).isoformat(timespec="seconds"),
        "benchmark": {"daily": "Germany, Bundesbank Svensson 10-year zero-coupon rate", "monthly": "Germany, ECB convergence 10-year yield"},
        "daily": daily, "monthly": monthly,
    }


def main():
    curves = {cid: load(DATA / "curves" / f"{cid}.json") for cid in ["de", *DAILY.values()]}
    out = build({k: v for k, v in curves.items() if v}, load(DATA / "spreads" / "irs_monthly.json"))
    if not out["daily"] and not out["monthly"]:
        print("[spreads] no input available", file=sys.stderr)
        sys.exit(1)
    OUT.write_text(json.dumps(out, separators=(",", ":")), encoding="utf-8")
    msg = [f"{c} daily {v['stats']['bp']} bp on {v['stats']['date']}" for c, v in out["daily"].items()]
    if out["monthly"]:
        msg += [f"{c} monthly {s['bp']} bp in {s['date']}" for c, s in out["monthly"]["stats"].items()]
    print("[spreads] " + "; ".join(msg))


if __name__ == "__main__":
    main()
