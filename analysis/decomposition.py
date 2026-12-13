"""Derived series and headline figures for the rate decomposition page (module 3).

Reads docs/data/curves/us.json (nominal par) and docs/data/decomposition/*.json, then writes:
  - decomposition/us_breakeven.json (+ .csv): US breakeven inflation = nominal par yield minus TIPS real
    par yield at 5, 7, 10, 20 and 30 years, on days both curves are published. Both are Treasury par
    yields on the same bond-equivalent basis, so the difference is like for like.
  - decomposition/summary.json: latest value, changes and percentile of each headline measure, the 5y5y
    forward breakevens, and the two 10-year decompositions (nominal = real + breakeven; ACM fitted yield =
    expected short rates + term premium).

5y5y forward: 2 x 10Y - 5Y. Exact for continuously compounded zero rates (UK); for US par yields it is a
standard approximation. Both are compared with the Fed Board's zero-coupon breakevens (checks block).
"""
import bisect
import csv
import json
import sys
from datetime import UTC, date, datetime, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "docs" / "data"
CURVES = DATA / "curves"
DECOMP = DATA / "decomposition"
BE_TENORS = ["5Y", "7Y", "10Y", "20Y", "30Y"]
WINDOWS = {"1d": None, "1m": 30, "1y": 365}


def load(path):
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else None


def column(curve, tenor):
    """{date: value} for one tenor, skipping nulls."""
    if not curve or tenor not in curve["tenors"]:
        return {}
    k = curve["tenors"].index(tenor)
    return {d: row[k] for d, row in zip(curve["dates"], curve["values"]) if row[k] is not None}


def breakeven(nominal, real):
    """US breakeven curve from the nominal and real Treasury par curves (same dates only)."""
    nom = {t: column(nominal, t) for t in BE_TENORS}
    rea = {t: column(real, t) for t in BE_TENORS}
    dates = sorted(set(nominal["dates"]) & set(real["dates"]))
    rows = []
    for d in dates:
        row = [round(nom[t][d] - rea[t][d], 2) if d in nom[t] and d in rea[t] else None for t in BE_TENORS]
        if any(v is not None for v in row):
            rows.append((d, row))
    return {
        "id": "us_breakeven", "name": "United States, breakeven inflation", "issuer": "US Treasury",
        "source": "Computed here: Treasury nominal par yield minus Treasury real (TIPS) par yield, same maturity and day",
        "source_url": "https://home.treasury.gov/resource-center/data-chart-center/interest-rates/TextView?type=daily_treasury_real_yield_curve",
        "license": "Derived from public domain US Treasury data",
        "basis": "Inflation compensation, nominal minus real par yield, bond-equivalent, % (CPI-U, includes risk and liquidity premia)",
        "tenors": BE_TENORS, "years": [float(t[:-1]) for t in BE_TENORS],
        "dates": [d for d, _ in rows], "values": [r for _, r in rows],
        "updated_at": datetime.now(UTC).isoformat(timespec="seconds"),
    }


def forward_5y5y(curve):
    """{date: 2 x 10Y - 5Y} from a curve with 5Y and 10Y points."""
    five, ten = column(curve, "5Y"), column(curve, "10Y")
    return {d: round(2 * ten[d] - five[d], 4) for d in ten if d in five}


def stats(series, since=None):
    """Latest value, changes in bp over WINDOWS, percentile and range of a {date: value} series."""
    dates = sorted(d for d in series if since is None or d >= since)
    if not dates:
        return None
    last = dates[-1]
    v = series[last]
    changes = {}
    for w, days in WINDOWS.items():
        if days is None:
            j = len(dates) - 2
        else:
            j = bisect.bisect_right(dates, (date.fromisoformat(last) - timedelta(days=days)).isoformat()) - 1
        changes[w] = None if j < 0 else round((v - series[dates[j]]) * 100, 1)
    vals = [series[d] for d in dates]
    return {"date": last, "value": round(v, 3), "changes_bp": changes,
            "percentile": round(100 * sum(x <= v for x in vals) / len(vals), 1),
            "min": round(min(vals), 3), "max": round(max(vals), 3), "since": dates[0]}


def latest_common(*series):
    common = set(series[0])
    for s in series[1:]:
        common &= set(s)
    return max(common) if common else None


def compare(key, label, a, b):
    """Gap a minus b on common dates, in bp: mean, mean absolute, largest absolute, and the latest."""
    dates = sorted(set(a) & set(b))
    if not dates:
        return None
    gaps = [(a[d] - b[d]) * 100 for d in dates]
    worst = max(range(len(gaps)), key=lambda i: abs(gaps[i]))
    recent = [abs(g) for d, g in zip(dates, gaps) if d >= "2011-01-01"]
    return {"key": key, "label": label, "since": dates[0], "date": dates[-1], "days": len(dates),
            "mean_bp": round(sum(gaps) / len(gaps), 1), "mean_abs_bp": round(sum(map(abs, gaps)) / len(gaps), 1),
            "mean_abs_bp_since_2011": round(sum(recent) / len(recent), 1) if recent else None,
            "max_abs_bp": round(gaps[worst], 1), "max_abs_date": dates[worst], "latest_bp": round(gaps[-1], 1)}


def build(c):
    """c: {id: curve or None} with us, us_real, us_breakeven, us_acm_tp, us_acm_rny, us_kw_tp, uk_*."""
    measures = []

    def add(key, label, series, note, since=None):
        s = stats(series, since)
        if s:
            measures.append({"key": key, "label": label, "note": note, **s})

    add("us_real_10y", "US 10Y real yield (TIPS)", column(c.get("us_real"), "10Y"), "Treasury real par yield")
    add("us_be_10y", "US 10Y breakeven", column(c.get("us_breakeven"), "10Y"), "Nominal minus TIPS, CPI-U")
    if c.get("us_breakeven"):
        add("us_be_5y5y", "US 5y5y forward breakeven", forward_5y5y(c["us_breakeven"]), "2 x 10Y minus 5Y, par approximation")
    add("us_be_5y5y_fed", "US 5y5y breakeven (Fed Board)", column(c.get("us_gsw_be5f5"), "10Y"), "Zero-coupon curve, exact forward")
    add("us_acm_tp_10y", "US 10Y term premium (ACM)", column(c.get("us_acm_tp"), "10Y"), "NY Fed model, since 1990")
    add("us_kw_tp_10y", "US 10Y term premium (Kim-Wright)", column(c.get("us_kw_tp"), "10Y"), "Fed Board model, since 1990")
    add("uk_real_10y", "UK 10Y real yield", column(c.get("uk_real_zc"), "10Y"), "Index-linked gilts, zero-coupon")
    add("uk_ii_10y", "UK 10Y implied inflation", column(c.get("uk_implied_inflation"), "10Y"), "RPI, not CPI")
    if c.get("uk_implied_inflation"):
        add("uk_ii_5y5y", "UK 5y5y implied RPI inflation", forward_5y5y(c["uk_implied_inflation"]), "2 x 10Y minus 5Y, zero-coupon")

    splits = []
    nom, rea, be = column(c.get("us"), "10Y"), column(c.get("us_real"), "10Y"), column(c.get("us_breakeven"), "10Y")
    d = latest_common(nom, rea, be) if nom and rea and be else None
    if d:
        splits.append({"key": "us_10y_inflation", "date": d, "total": ["US 10Y nominal par yield", nom[d]],
                       "parts": [["Real yield (TIPS)", rea[d]], ["Breakeven inflation", be[d]]]})
    tp, rny = column(c.get("us_acm_tp"), "10Y"), column(c.get("us_acm_rny"), "10Y")
    d = latest_common(tp, rny) if tp and rny else None
    if d:
        splits.append({"key": "us_10y_acm", "date": d, "total": ["US 10Y fitted zero-coupon yield (ACM)", round(tp[d] + rny[d], 3)],
                       "parts": [["Expected short rates (risk-neutral yield)", rny[d]], ["Term premium", tp[d]]]})
    kw = column(c.get("us_kw_tp"), "10Y")
    d = latest_common(tp, kw) if tp and kw else None
    gap = {"date": d, "acm": tp[d], "kw": kw[d], "bp": round((tp[d] - kw[d]) * 100, 1)} if d else None
    checks = [ch for ch in (
        compare("us_be_10y_vs_fed", "10Y breakeven: Treasury par (here) minus Fed Board zero-coupon", be, column(c.get("us_gsw_breakeven"), "10Y")),
        compare("us_be_5y5y_vs_fed", "5y5y breakeven: par approximation (here) minus Fed Board exact forward",
                forward_5y5y(c["us_breakeven"]) if c.get("us_breakeven") else {}, column(c.get("us_gsw_be5f5"), "10Y")),
    ) if ch]
    return {"generated_at": datetime.now(UTC).isoformat(timespec="seconds"), "measures": measures,
            "splits": splits, "tp_models_gap_10y": gap, "checks": checks,
            "latest": {k: v["dates"][-1] for k, v in c.items() if v and v.get("dates")}}


def write(curve):
    DECOMP.mkdir(parents=True, exist_ok=True)
    (DECOMP / f"{curve['id']}.json").write_text(json.dumps(curve, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    with (DECOMP / f"{curve['id']}.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["date", *curve["tenors"]])
        for d, vals in zip(curve["dates"], curve["values"]):
            w.writerow([d, *("" if v is None else v for v in vals)])


def main():
    ids = ["us_real", "us_gsw_breakeven", "us_gsw_be5f5", "us_acm_tp", "us_acm_rny", "us_kw_tp", "uk_nominal_zc", "uk_real_zc", "uk_implied_inflation"]
    c = {i: load(DECOMP / f"{i}.json") for i in ids}
    c["us"] = load(CURVES / "us.json")
    if c["us"] and c["us_real"]:
        c["us_breakeven"] = breakeven(c["us"], c["us_real"])
        write(c["us_breakeven"])
        print(f"[decomposition] us_breakeven: {len(c['us_breakeven']['dates'])} days")
    out = build(c)
    if not out["measures"]:
        print("[decomposition] no input available", file=sys.stderr)
        sys.exit(1)
    DECOMP.mkdir(parents=True, exist_ok=True)
    (DECOMP / "summary.json").write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print("[decomposition] " + ", ".join(f"{m['key']} {m['value']:.2f} ({m['date']})" for m in out["measures"]))


if __name__ == "__main__":
    main()
