"""Euro Sovereign Stress Index (ESSI), monthly version. Method: docs/spreads.html#method.

For France, Italy and Spain, two indicators built from the monthly 10-year spread over Germany (ECB
convergence yields, the only free series with a clear licence that covers France):
  L10  the spread level, in bp;
  V3   the 3-month realised volatility of the spread: root mean square of its last three monthly changes, in bp
       (stands in for the 20-day volatility of the full method, which needs daily French yields). Until
       2026-12 this slot held D10, the absolute change from the previous month: as discriminating around the
       documented episodes, but twice as noisy month to month. D10 stays in the robustness table.
Each indicator becomes a recursive empirical percentile, pooled across the three countries: its rank among
every observation of the same indicator, all countries, dated up to the current month (no look-ahead).
The country index is the quadratic form (w*z)' C (w*z) with equal weights and C the EWMA correlation of the
two percentiles around 0.5 (lambda 0.93, as in the ECB CISS). It lies in [0, 1] and splits exactly into the
contributions of its components. The euro area index weights the three countries by nominal GDP of the
previous year (Eurostat).

The first five years (burn-in) are shown from full-sample ranks and flagged ex_post; they never feed the
recursive values that follow. A robustness table re-runs the
index with other choices and reports its correlation with the baseline. Writes docs/data/stress_index.json.
"""
import json
import math
import sys
from datetime import UTC, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "docs" / "data"
OUT = DATA / "stress_index.json"
COUNTRIES = ["FR", "IT", "ES"]
INDICATORS = ["L10", "V3"]
VOL_MONTHS = 3
LAMBDA = 0.93
BURN_IN_MONTHS = 60


def indicators(months, bp, vol="V3"):
    """{country: [spread bp or None]} -> {country: {"L10": [...], "V3": [...]}} aligned on months.

    vol="V3": root mean square of the last VOL_MONTHS monthly changes (None until all are available).
    vol="D10": absolute change from the previous month (the first monthly version, kept for robustness).
    The second indicator is always stored under the key "V3" so the rest of the pipeline is unchanged."""
    out = {}
    for c, vals in bp.items():
        ch = [None] + [None if a is None or b is None else a - b for a, b in zip(vals[1:], vals[:-1])]
        if vol == "D10":
            second = [None if x is None else abs(x) for x in ch]
        else:
            second = []
            for i in range(len(ch)):
                w = ch[max(0, i - VOL_MONTHS + 1): i + 1]
                ok = len(w) == VOL_MONTHS and all(x is not None for x in w)
                second.append(math.sqrt(sum(x * x for x in w) / VOL_MONTHS) if ok else None)
        out[c] = {"L10": list(vals), "V3": second}
    return out


def recursive_ranks(series_by_country, months, burn_in=BURN_IN_MONTHS, pooled=True, recursive=True):
    """Percentile ranks with no look-ahead.

    series_by_country: {country: [value or None]} for one indicator. With pooled=True the reference set at
    month t is every country's observations up to t; otherwise the country's own. Months before the end of
    the burn-in (counted from the first month with data) use full-sample ranks and are flagged ex post.
    Returns ({country: [z or None]}, [ex_post flag per month])."""
    n = len(months)
    first = min((i for vals in series_by_country.values() for i, v in enumerate(vals) if v is not None), default=0)
    ex_post = [recursive is False or i < first + burn_in for i in range(n)]
    full = {c: [v for v in vals if v is not None] for c, vals in series_by_country.items()}
    full_pool = [v for vals in full.values() for v in vals]
    out = {c: [None] * n for c in series_by_country}
    for i in range(n):
        for c, vals in series_by_country.items():
            x = vals[i]
            if x is None:
                continue
            if ex_post[i]:
                ref = full_pool if pooled else full[c]
            elif pooled:
                ref = [v for cc in series_by_country.values() for v in cc[: i + 1] if v is not None]
            else:
                ref = [v for v in vals[: i + 1] if v is not None]
            out[c][i] = sum(v <= x for v in ref) / len(ref)
    return out, ex_post


def ewma_corr(rows, lam=LAMBDA):
    """rows: list of percentile vectors (no None). Returns one correlation matrix (list of lists) per row."""
    k = len(rows[0])
    d0 = [x - 0.5 for x in rows[0]]
    cov = [[d0[i] * d0[j] + (1e-6 if i == j else 0.0) for j in range(k)] for i in range(k)]
    out = []
    for row in rows:
        d = [x - 0.5 for x in row]
        cov = [[lam * cov[i][j] + (1 - lam) * d[i] * d[j] for j in range(k)] for i in range(k)]
        sd = [math.sqrt(cov[i][i]) for i in range(k)]
        out.append([[cov[i][j] / (sd[i] * sd[j]) for j in range(k)] for i in range(k)])
    return out


def country_index(z_rows, weights=None, lam=LAMBDA):
    """z_rows: list of percentile vectors. Returns (index values, contribution vectors)."""
    k = len(z_rows[0])
    w = weights or [1 / k] * k
    essi, contrib = [], []
    for z, c in zip(z_rows, ewma_corr(z_rows, lam)):
        v = [wi * zi for wi, zi in zip(w, z)]
        cv = [sum(c[i][j] * v[j] for j in range(k)) for i in range(k)]
        parts = [v[i] * cv[i] for i in range(k)]
        essi.append(sum(parts))
        contrib.append(parts)
    return essi, contrib


def gdp_weights(gdp, month, countries):
    """Shares of nominal GDP of the previous calendar year (latest earlier year if missing; equal if none)."""
    year = int(month[:4]) - 1
    vals = {}
    for c in countries:
        series = (gdp or {}).get(c, {})
        years = [int(y) for y in series if int(y) <= year]
        if years:
            vals[c] = series[str(max(years))]
    if len(vals) != len(countries):
        return {c: 1 / len(countries) for c in countries}
    total = sum(vals.values())
    return {c: v / total for c, v in vals.items()}


def _country_series(months, bp, ind, countries, lam, pooled, recursive):
    """Index per country with ranks computed one way throughout (recursive or full sample)."""
    z = {}
    for name in INDICATORS:
        ranks, _ = recursive_ranks({c: ind[c][name] for c in countries}, months, 0, pooled, recursive)
        for c in countries:
            z.setdefault(c, {})[name] = ranks[c]
    series = {}
    for c in countries:
        idx = [i for i in range(len(months)) if all(z[c][n][i] is not None for n in INDICATORS)]
        if not idx:
            continue
        rows = [[z[c][n][i] for n in INDICATORS] for i in idx]
        essi, contrib = country_index(rows, lam=lam)
        series[c] = {months[i]: {"month": months[i], "essi": round(e, 4), "ex_post": not recursive, "spread_bp": bp[c][i],
                                 "z": {n: round(r[j], 4) for j, n in enumerate(INDICATORS)},
                                 "contrib": {n: round(p[j], 4) for j, n in enumerate(INDICATORS)}}
                     for i, e, r, p in zip(idx, essi, rows, contrib)}
    return series


def compute(months, bp, gdp=None, lam=LAMBDA, pooled=True, recursive=True, burn_in=BURN_IN_MONTHS, vol="V3"):
    """Country and euro area indices. Values after the burn-in come from a fully recursive pass (ranks and
    correlations use only past data, from the first month on); burn-in months are shown from a full-sample
    pass and flagged ex_post, without feeding anything into the recursive values."""
    ind = indicators(months, bp, vol)
    countries = [c for c in COUNTRIES if c in ind]
    rec = _country_series(months, bp, ind, countries, lam, pooled, recursive)
    full = _country_series(months, bp, ind, countries, lam, pooled, False) if recursive else rec
    first = min((i for c in countries for i, v in enumerate(bp[c]) if v is not None), default=0)
    cutoff = months[min(first + burn_in, len(months) - 1)] if recursive else months[-1] + "~"
    series = {}
    for c in rec:
        pts = []
        for m in months:
            src = full if m < cutoff else rec
            p = src.get(c, {}).get(m)
            if p:
                pts.append({**p, "ex_post": m < cutoff})
        series[c] = pts
    common = sorted(set.intersection(*(set(p["month"] for p in s) for s in series.values()))) if series else []
    by = {c: {p["month"]: p for p in s} for c, s in series.items()}
    ea = []
    for m in common:
        w = gdp_weights(gdp, m, list(series))
        ea.append({"month": m, "essi": round(sum(w[c] * by[c][m]["essi"] for c in series), 4),
                   "ex_post": any(by[c][m]["ex_post"] for c in series),
                   "by_country": {c: round(w[c] * by[c][m]["essi"], 4) for c in series},
                   "weights": {c: round(w[c], 4) for c in series}})
    if ea:
        series["EA"] = ea
    return series


def pearson(a, b):
    n = len(a)
    if n < 3:
        return None
    ma, mb = sum(a) / n, sum(b) / n
    sa = math.sqrt(sum((x - ma) ** 2 for x in a))
    sb = math.sqrt(sum((y - mb) ** 2 for y in b))
    return None if sa == 0 or sb == 0 else sum((x - ma) * (y - mb) for x, y in zip(a, b)) / (sa * sb)


def robustness(months, bp, gdp, base):
    variants = {"One-month absolute change instead of 3-month volatility": {"vol": "D10"},
                "Country-relative ranks": {"pooled": False}, "Lambda 0.89": {"lam": 0.89}, "Lambda 0.97": {"lam": 0.97},
                "Full-sample ranks (look-ahead)": {"recursive": False}}
    ref = {p["month"]: p["essi"] for p in base.get("EA", []) if not p["ex_post"]}
    out = []
    for label, kw in variants.items():
        alt = compute(months, bp, gdp, **kw).get("EA", [])
        pairs = [(ref[p["month"]], p["essi"]) for p in alt if p["month"] in ref]
        r = pearson([a for a, _ in pairs], [b for _, b in pairs]) if pairs else None
        out.append({"variant": label, "corr_with_baseline": None if r is None else round(r, 3), "months": len(pairs)})
    return out


def episode_check(series, episodes):
    """For each landmark episode (importance 3), the index that month, its max within one month either side,
    and the percentile of that max in the series' own history since the end of the burn-in."""
    out = []
    for e in episodes:
        if e.get("importance") != 3:
            continue
        m = e["date"][:7]
        # One series per episode: the euro area index for area-wide events, otherwise the first country listed,
        # which is the one the episode is about (other countries are listed for chart annotation only).
        countries = e.get("countries", [])
        if "EA" in countries or not countries:
            targets = ["EA"] if "EA" in series else []
        else:
            targets = [countries[0]] if countries[0] in series else []
        for c in targets:
            pts = series[c]
            months = [p["month"] for p in pts]
            if m not in months:
                continue
            i = months.index(m)
            window = pts[max(0, i - 1): i + 2]
            peak = max(p["essi"] for p in window)
            hist = [p["essi"] for p in pts if not p["ex_post"]] or [p["essi"] for p in pts]
            out.append({"id": e["id"], "title": e["title"], "month": m, "series": c, "essi": pts[i]["essi"], "peak_pm1": peak,
                        "percentile": round(100 * sum(v <= peak for v in hist) / len(hist), 1), "ex_post": pts[i]["ex_post"]})
    return out


def main():
    spreads = json.loads((DATA / "spreads.json").read_text(encoding="utf-8")) if (DATA / "spreads.json").exists() else None
    if not spreads or not spreads.get("monthly"):
        print("[stress] monthly spreads not available", file=sys.stderr)
        sys.exit(1)
    months, bp = spreads["monthly"]["months"], spreads["monthly"]["bp"]
    gdp_file = DATA / "macro" / "gdp.json"
    gdp = json.loads(gdp_file.read_text(encoding="utf-8"))["values"] if gdp_file.exists() else None
    episodes_file = DATA / "episodes.json"
    episodes = json.loads(episodes_file.read_text(encoding="utf-8"))["episodes"] if episodes_file.exists() else []
    series = compute(months, bp, gdp)
    out = {"meta": {"version": "1.1-monthly", "frequency": "monthly", "indicators": INDICATORS, "lambda": LAMBDA,
                    "burn_in_months": BURN_IN_MONTHS, "weights_within_country": "equal", "country_weights": "previous-year nominal GDP (Eurostat)" if gdp else "equal (GDP file missing)",
                    "generated": datetime.now(UTC).date().isoformat()},
           "series": series, "episodes": episode_check(series, episodes), "robustness": robustness(months, bp, gdp, series)}
    OUT.write_text(json.dumps(out, separators=(",", ":")), encoding="utf-8")
    ea = series.get("EA", [])
    print(f"[stress] {len(ea)} months, latest EA {ea[-1]['essi'] if ea else 'n/a'} ({ea[-1]['month'] if ea else ''})")


if __name__ == "__main__":
    main()
