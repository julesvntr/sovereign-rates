"""Headline figures for the site, recomputed after every collection.

Reads docs/data/curves/*.json and writes docs/data/summary.json:
  - per curve: latest date and curve, changes in basis points over 1 day, 1 week, 1 month, 1 year and
    year to date at each tenor, and slopes (3M-10Y, 2Y-10Y, 5Y-30Y) with their changes;
  - where the 10-year yield sits in its own range since the start of the series (percentile);
  - cross-curve spreads at 10 years, flagged when the two curves are not on the same basis.

Changes compare with the last observation on or before the target date, so holidays and missing
days never shift a window forward (no look-ahead).
"""
import bisect
import json
import sys
from datetime import UTC, date, datetime, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CURVES = ROOT / "docs" / "data" / "curves"
OUT = ROOT / "docs" / "data" / "summary.json"
ORDER = ["us", "de", "uk", "jp", "it", "es", "ea_aaa", "ea_all"]
WINDOWS = {"1d": None, "1w": 7, "1m": 30, "1y": 365}
SLOPES = [("3M", "10Y"), ("2Y", "10Y"), ("5Y", "30Y")]
CROSS = [("us", "de", "10Y"), ("uk", "de", "10Y"), ("it", "de", "10Y"), ("es", "de", "10Y"), ("ea_all", "ea_aaa", "10Y")]


def load(curve_id):
    path = CURVES / f"{curve_id}.json"
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else None


def value(curve, i, tenor):
    if tenor not in curve["tenors"]:
        return None
    return curve["values"][i][curve["tenors"].index(tenor)]


def index_on_or_before(dates, target):
    """Index of the last date <= target (ISO strings), or None."""
    i = bisect.bisect_right(dates, target) - 1
    return i if i >= 0 else None


def window_index(dates, i_last, window):
    if window == "ytd":
        last = date.fromisoformat(dates[i_last])
        return index_on_or_before(dates, date(last.year - 1, 12, 31).isoformat())
    days = WINDOWS[window]
    if days is None:
        return i_last - 1 if i_last > 0 else None
    return index_on_or_before(dates, (date.fromisoformat(dates[i_last]) - timedelta(days=days)).isoformat())


def bp(a, b):
    return None if a is None or b is None else round((a - b) * 100, 1)


def slope(curve, i, short, long):
    return bp(value(curve, i, long), value(curve, i, short))


def percentile(values, x):
    vals = [v for v in values if v is not None]
    if x is None or not vals:
        return None
    return round(100 * sum(v <= x for v in vals) / len(vals), 1)


def summarize(curve):
    dates = curve["dates"]
    i = len(dates) - 1
    windows = list(WINDOWS) + ["ytd"]
    refs = {w: window_index(dates, i, w) for w in windows}
    changes = {w: [None if j is None else bp(curve["values"][i][k], curve["values"][j][k]) for k in range(len(curve["tenors"]))]
               for w, j in refs.items()}
    slopes = {}
    for short, long in SLOPES:
        now = slope(curve, i, short, long)
        if now is None:
            continue
        then = {w: None if j is None else slope(curve, j, short, long) for w, j in refs.items()}
        slopes[f"{short}-{long}"] = {"bp": now, "change": {w: None if t is None else round(now - t, 1) for w, t in then.items()}}
    k10 = curve["tenors"].index("10Y")
    tenyr = [row[k10] for row in curve["values"]]
    return {
        "id": curve["id"], "name": curve["name"], "basis": curve["basis"], "date": dates[i],
        "tenors": curve["tenors"], "years": curve["years"], "latest": curve["values"][i],
        "ref_dates": {w: None if j is None else dates[j] for w, j in refs.items()},
        "changes_bp": changes, "slopes": slopes,
        "ten_year": {"value": tenyr[i], "percentile_since_start": percentile(tenyr, tenyr[i]),
                     "min": min(v for v in tenyr if v is not None), "max": max(v for v in tenyr if v is not None)},
    }


def cross_spread(a, b, tenor):
    """Spread a minus b at tenor on the latest date both curves share."""
    common = sorted(set(a["dates"]) & set(b["dates"]))
    if not common:
        return None
    d = common[-1]
    ia, ib = a["dates"].index(d), b["dates"].index(d)
    return {"a": a["id"], "b": b["id"], "tenor": tenor, "date": d,
            "bp": bp(value(a, ia, tenor), value(b, ib, tenor)), "same_basis": a["basis"] == b["basis"]}


def build(curves):
    present = {c["id"]: c for c in curves if c and c.get("dates")}
    return {
        "generated_at": datetime.now(UTC).isoformat(timespec="seconds"),
        "curves": [summarize(present[c]) for c in ORDER if c in present],
        "cross": [s for a, b, t in CROSS if a in present and b in present and (s := cross_spread(present[a], present[b], t))],
    }


def main():
    out = build([load(c) for c in ORDER])
    if not out["curves"]:
        print("[summary] no curve available", file=sys.stderr)
        sys.exit(1)
    OUT.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"[summary] {len(out['curves'])} curves, latest " + ", ".join(f"{c['id']} {c['date']}" for c in out["curves"]))


if __name__ == "__main__":
    main()
