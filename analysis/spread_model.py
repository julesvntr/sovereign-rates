"""BTP-Bund spread model and its pre-registered out-of-sample backtest (research/btp-bund/PREREGISTRATION.md).

Inputs (all in docs/data/):
  spreads/irs_monthly.json                 10-year yields, ECB convergence data (monthly averages)
  spread_model/inputs/ameco_vintages.json  fiscal forecast vintages (European Commission, AMECO)
  spread_model/inputs/ecb_purchases.json   PSPP and PEPP net purchases by country (ECB)
  spread_model/inputs/gov_debt.json        quarterly government debt (Eurostat)
  spread_model/inputs/epu.json             Economic Policy Uncertainty indices (Baker, Bloom and Davis)
  spread_model/inputs/ciss.json            new CISS, euro area and US, monthly means (ECB)

Writes docs/data/spread_model/results.json (everything the page shows) and panel_it.csv (the monthly inputs as
used, real-time timing applied). The result is published as it comes out, whatever it is.

Real-time discipline: every regressor of month t is built from figures public at the end of month t (see
`build_panel`), and every forecast made at t uses coefficients estimated on data up to t only (`backtest`).
tests/test_spread_model.py checks that changing data after t leaves the forecast made at t unchanged.
"""
import csv
import json
import math
import sys
from datetime import UTC, datetime
from pathlib import Path

import numpy as np

import spread_econ as ec

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "docs" / "data"
INPUTS = DATA / "spread_model" / "inputs"
OUT = DATA / "spread_model"
PREREG = "research/btp-bund/PREREGISTRATION.md"
REPO = "https://github.com/julesvntr/sovereign-rates"

START = "1998-07"  # a few months before the first spread (1999-01) so that the lagged differences exist
CONT = ["D", "B", "EPU", "R", "QE"]
DUMMIES = ["SMP", "OMT", "TPI"]
AMECO_ISO = {"IT": "ITA", "DE": "DEU", "FR": "FRA", "ES": "ESP"}
SPLITS = {"A": "2010-12", "B": "2014-12"}  # month of the first forecast origin
HORIZONS = [1, 3, 6]
COST_BP = 2.0
FR_FREEZE = "2024-05"  # France variant: Italian coefficients known at the end of May 2024
FR_START = "2024-06"
BLOCKS = {"fiscal": ["D", "B"], "political": ["EPU"], "global_risk": ["R"], "ecb": ["QE", "SMP", "OMT", "TPI"]}


# ----------------------------------------------------------------------------------------------- months

def ym(s):
    y, m = s.split("-")[:2]
    return int(y), int(m)


def add_months(s, k):
    y, m = ym(s)
    n = y * 12 + (m - 1) + k
    return f"{n // 12:04d}-{n % 12 + 1:02d}"


def month_range(first, last):
    out, cur = [], first
    while cur <= last:
        out.append(cur)
        cur = add_months(cur, 1)
    return out


def quarter_end(q):
    """'2026-Q2' -> '2026-06'."""
    y, n = q.split("-Q")
    return f"{int(y):04d}-{int(n) * 3:02d}"


# ----------------------------------------------------------------------------------------------- panel

def load(name, folder=INPUTS):
    path = folder / name
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else None


def fiscal_value(vintages, iso, code, month, mode="realtime"):
    """Fiscal variable of one country for month `month` under the pre-registered timing rule.

    From the month after its release, a vintage gives its forecast for year (vintage year + 1). Before the first
    usable vintage, pseudo real-time: outcome of year Y-1 from the earliest vintage from April of year Y, Y-2 in
    January to March. mode="revised" keeps the same target year but reads it from the latest vintage.
    """
    usable = [v for v in vintages if v["use_from"] <= month]
    if usable:
        v = usable[-1]
        target = str(v["year"] + 1)
    else:
        v = vintages[0]
        y, m = ym(month)
        target = str(y - 1 if m >= 4 else y - 2)
    if mode == "revised":
        v = vintages[-1]
    return v["values"].get(iso, {}).get(code, {}).get(target)


def qe_share(purchases, debt, country, month):
    """Cumulative PSPP + PEPP net purchases to the end of month t-1 over the latest debt figure whose quarter ended
    at least 5 months before t, in %. Zero before March 2015."""
    prev = add_months(month, -1)
    if prev < "2015-03":
        return 0.0
    cum = sum(v for prog in ("pspp", "pepp") for m, v in (purchases or {}).get(prog, {}).get(country, {}).items() if m <= prev)
    limit = add_months(month, -5)
    quarters = [q for q in (debt or {}).get(country, {}) if quarter_end(q) <= limit]
    if not quarters:
        return None
    return 100 * cum / debt[country][max(quarters)]


def build_panel(inputs, country="IT", balance="UBLGIE", ciss_area="U2", fiscal_mode="realtime"):
    """Monthly arrays for the spread of `country` over Germany and its regressors, from START to the last month
    of the spread. Missing values are NaN."""
    irs = inputs["irs"]
    months_irs = irs["months"]
    last = max(m for m, a, b in zip(months_irs, irs["values"][country], irs["values"]["DE"]) if a is not None and b is not None)
    months = month_range(START, last)
    yields = {c: dict(zip(months_irs, irs["values"][c])) for c in (country, "DE")}
    vint = sorted(inputs["ameco"]["vintages"], key=lambda v: v["use_from"])
    epu = inputs["epu"]["values"].get(country, {})
    ciss = inputs["ciss"]["values"].get(ciss_area, {})
    pur = {"pspp": inputs["purchases"]["pspp"], "pepp": inputs["purchases"]["pepp"]}
    debt = inputs["debt"]["values"]
    nan = float("nan")
    iso, de = AMECO_ISO[country], AMECO_ISO["DE"]

    def fdiff(code, m):
        a, b = fiscal_value(vint, iso, code, m, fiscal_mode), fiscal_value(vint, de, code, m, fiscal_mode)
        return a - b if a is not None and b is not None else nan

    cols = {k: [] for k in ["s", *CONT, *DUMMIES]}
    for m in months:
        a, b = yields[country].get(m), yields["DE"].get(m)
        cols["s"].append(100 * (a - b) if a is not None and b is not None else nan)
        cols["D"].append(fdiff("UDGG", m))
        cols["B"].append(fdiff(balance, m))
        e = epu.get(add_months(m, -1))
        cols["EPU"].append(math.log(e) if e else nan)
        r = ciss.get(m)
        cols["R"].append(r if r is not None else nan)
        q = qe_share(pur, debt, country, m)
        cols["QE"].append(q if q is not None else nan)
        cols["SMP"].append(1.0 if "2010-05" <= m <= "2012-08" else 0.0)
        cols["OMT"].append(1.0 if m >= "2012-09" else 0.0)
        cols["TPI"].append(1.0 if m >= "2022-07" else 0.0)
    # yield of the long leg, decimal: converts carry from basis points of price to basis points of yield
    y = np.array([yields[country].get(m) if yields[country].get(m) is not None else nan for m in months], float) / 100
    return {"months": months, "y": y, **{k: np.array(v, float) for k, v in cols.items()}}


def design(panel, interaction=False):
    names = list(CONT)
    Xc = np.column_stack([panel[k] for k in CONT])
    if interaction:
        Xc = np.column_stack([Xc, panel["R"] * panel["D"]])
        names.append("RxD")
    Xd = np.column_stack([panel[k] for k in DUMMIES])
    return Xc, Xd, names, names + DUMMIES


# ----------------------------------------------------------------------------------------------- backtest

def ar1_forecast(s, t, h, first=None):
    """AR(1) in levels estimated on pairs (s_τ, s_τ+1) with τ+1 <= t, iterated h steps from s_t; returns the change."""
    idx = np.arange(len(s))
    ok = np.isfinite(s[:-1]) & np.isfinite(s[1:]) & (idx[:-1] + 1 <= t)
    if first is not None:
        ok &= idx[:-1] >= first
    x, y = s[:-1][ok], s[1:][ok]
    X = np.column_stack([np.ones(len(x)), x])
    c, rho = np.linalg.lstsq(X, y, rcond=None)[0]
    level = s[t]
    for _ in range(h):
        level = c + rho * level
    return level - s[t]


def forecast_at(panel, t, h, interaction=False, window=None):
    """Everything decided at the end of month t (index): DOLS on rows up to t-2, real-time gap g_t, forecast of
    s_t+h - s_t from the gap regression on pairs with τ+h <= t, threshold k. Uses no data after t."""
    s = panel["s"].copy()
    s[t + 1:] = np.nan  # nothing after t can enter, by construction
    Xc, Xd, cnames, names = design(panel, interaction)
    Xc = Xc.copy(); Xd = Xd.copy()
    Xc[t + 1:] = np.nan; Xd[t + 1:] = np.nan
    first = None if window is None else t - 2 - window + 1
    est = ec.dols(s, Xc, Xd, cnames + DUMMIES, last=t - 2, first=first)
    X = np.column_stack([Xc, Xd])
    fv = ec.fair_value(est["coef"], X, names)
    g = s - fv
    u_in = g[est["rows"]]
    k = float(np.nanstd(u_in, ddof=1))
    idx = np.arange(len(s))
    pairs = np.isfinite(g) & (idx + h <= t)
    if window is not None:
        pairs &= idx >= t - window + 1 - h
    gx = g[pairs]
    dy = s[idx[pairs] + h] - s[pairs]
    ok = np.isfinite(dy)
    A = np.column_stack([np.ones(ok.sum()), gx[ok]])
    alpha, beta = np.linalg.lstsq(A, dy[ok], rcond=None)[0]
    return {"fair_value": float(fv[t]), "gap": float(g[t]), "k": k, "alpha": float(alpha), "beta": float(beta),
            "forecast": float(alpha + beta * g[t]), "coef": est["coef"]}


def backtest(panel, origin_month, interaction=False, window=None, horizons=HORIZONS):
    """Recursive out-of-sample exercise from the first origin to the last month of data."""
    months, s = panel["months"], panel["s"]
    T = len(months)
    t0 = months.index(origin_month)
    last = max(i for i in range(T) if np.isfinite(s[i]))
    rows, out = [], {}
    for t in range(t0, last + 1):
        row = {"month": months[t], "s": float(s[t]), "y": float(panel["y"][t])}
        for h in horizons:
            r = forecast_at(panel, t, h, interaction, window)
            row[f"f{h}"] = r["forecast"]
            row[f"ar{h}"] = float(ar1_forecast(s, t, h))
            row[f"y{h}"] = float(s[t + h] - s[t]) if t + h <= last else None
            if h == horizons[0]:
                row.update(fair_value=r["fair_value"], gap=r["gap"], k=r["k"], coef=r["coef"])
            row[f"beta{h}"] = r["beta"]
        rows.append(row)
    for h in horizons:
        valid = [r for r in rows if r[f"y{h}"] is not None]
        out[str(h)] = ec.forecast_stats([r[f"y{h}"] for r in valid], [r[f"f{h}"] for r in valid],
                                        [r[f"ar{h}"] for r in valid], h)
        out[str(h)]["beta_last"] = rows[-1][f"beta{h}"]
    return {"origin": origin_month, "stats": out, "strategy": strategy(rows),
            "strategy_registered": strategy(rows, carry=registered_carry), "rows": rows}


def par_duration(y, n=10):
    """Modified duration of an n-year annual bond priced at par, y in decimals."""
    return n if abs(y) < 1e-9 else (1 - (1 + y) ** -n) / y


def carry_bp(row):
    """One month of carry of a DV01-neutral long BTP / short Bund position, in bp of spread: the yield pick-up
    s/12 is earned in bp of price, so it is divided by the duration that turns price into yield."""
    return row["s"] / 12 / par_duration(row["y"])


def registered_carry(row):
    """Carry as pre-registered (section 5), in bp of price: about eight times too large once added to a change in
    spread. Kept for the record, see amendment 1 of the pre-registration."""
    return row["s"] / 12


def strategy(rows, carry=carry_bp):
    """Signal position decided at t, P&L over t+1: pos x (-(s_t+1 - s_t) + carry_t) minus 2 bp per unit of turnover.
    Benchmark: always long the spread."""
    out = {}
    for name, rule in [("signal", lambda r: 1.0 if r["gap"] > r["k"] else (-1.0 if r["gap"] < -r["k"] else 0.0)),
                       ("always_long", lambda r: 1.0)]:
        pnl, pos, months, prev = [], [], [], 0.0
        for a, b in zip(rows[:-1], rows[1:]):
            p = rule(a)
            pnl.append(p * (-(b["s"] - a["s"]) + carry(a)) - COST_BP * abs(p - prev))
            pos.append(p); months.append(b["month"]); prev = p
        keep = [i for i, m in enumerate(months) if not ("2011-01" <= m <= "2012-12")]
        out[name] = {"all": ec.strategy_stats(pnl, pos),
                     "ex_2011_2012": ec.strategy_stats([pnl[i] for i in keep], [pos[i] for i in keep]),
                     "months": months, "pnl": [round(x, 3) for x in pnl], "positions": pos}
    return out


def verdict(results):
    """Pre-registered criteria, h = 3: OOS R² > 0, Clark-West p < 0.10 and Sharpe above the always-long benchmark,
    in at least one split. The Sharpe criterion is read with the registered carry and with the corrected one; it is
    met only if both agree, so that the correction cannot turn a failure into a success."""
    per_split = {}
    beats = lambda sg: sg["signal"]["all"]["sharpe"] > sg["always_long"]["all"]["sharpe"]
    for split, res in results.items():
        st = res["stats"]["3"]
        c1 = st["oos_r2"] > 0
        c2 = st["cw_p"] < 0.10
        c3 = beats(res["strategy"]) and beats(res["strategy_registered"])
        per_split[split] = {"oos_r2_positive": bool(c1), "clark_west_10pct": bool(c2), "sharpe_beats_carry": bool(c3),
                            "all_met": bool(c1 and c2 and c3)}
    success = any(v["all_met"] for v in per_split.values())
    return {"predictive_value": success, "per_split": per_split,
            "label": "Predictive value (pre-registered criteria met)" if success else
                     "Null result: the gap to fair value gives no timing signal"}


# ----------------------------------------------------------------------------------------------- full sample

def full_sample(panel, months):
    import warnings

    from statsmodels.tsa.adfvalues import mackinnonp
    from statsmodels.tsa.stattools import adfuller, kpss

    s = panel["s"]
    Xc, Xd, cnames, names = design(panel)
    est = ec.dols(s, Xc, Xd, names)
    X = np.column_stack([Xc, Xd])
    fv = ec.fair_value(est["coef"], X, names)
    u = s - fv
    rows = est["rows"]
    out = {"sample": [months[rows[0]], months[rows[-1]]], "n": int(len(rows)), "r2": est["fit"]["r2"],
           "hac_lags": est["fit"]["lags"],
           "coef": {n: {"b": est["coef"][n], "se": est["se"][n]} for n in ["const", *names]}}

    unit = {}
    for k in ["s", *CONT]:
        x = panel[k][rows[0]:rows[-1] + 1]
        x = x[np.isfinite(x)]
        res = {}
        try:
            with warnings.catch_warnings():
                warnings.simplefilter("ignore")
                a = adfuller(x, regression="c", maxlag=12, autolag="AIC")
            res["adf_stat"], res["adf_p"] = float(a[0]), float(a[1])
        except Exception as e:  # e.g. a series with too little variation
            res["adf_error"] = str(e)
        try:
            with warnings.catch_warnings():
                warnings.simplefilter("ignore")
                kp = kpss(x, regression="c", nlags="auto")
            res["kpss_stat"], res["kpss_p"] = float(kp[0]), float(kp[1])
        except Exception as e:
            res["kpss_error"] = str(e)
        unit[k] = res
    out["unit_root"] = unit
    ur = u[rows]
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        eg = adfuller(ur, regression="n", maxlag=12, autolag="AIC")
    out["engle_granger"] = {"stat": float(eg[0]), "p": float(mackinnonp(eg[0], regression="c", N=1 + len(CONT))),
                            "lags": int(eg[2])}

    # error correction: Δs_t = a u_{t-1} + c'ΔX_t + φ Δs_{t-1}
    ds, du = ec.diff(s), ec.shift(u, -1)
    dX = np.column_stack([ec.diff(panel[k]) for k in CONT])
    Z = np.column_stack([du, dX, ec.shift(ds, -1)])
    ok = np.isfinite(ds) & np.isfinite(Z).all(axis=1)
    ecm = ec.ols(ds[ok], Z[ok])
    a = float(ecm["beta"][0])
    out["ecm"] = {"a": a, "a_se": float(ecm["se"][0]), "n": ecm["n"], "r2": ecm["r2"],
                  "half_life_months": math.log(0.5) / math.log(1 + a) if -1 < a < 0 else None,
                  "phi": float(ecm["beta"][-1]),
                  "c": {k: float(b) for k, b in zip(CONT, ecm["beta"][1:-1])}}

    # Bai-Perron on the static regression
    Xs = np.column_stack([np.ones(len(rows)), Xc[rows]])
    bp = ec.bai_perron(s[rows], Xs)
    out["bai_perron"] = {"breaks": [months[rows[i]] for i in bp["breaks"]], "chosen": bp["chosen"],
                         "bic": bp["bic"], "min_segment": bp["h"],
                         "all": [[months[rows[i]] for i in b] for b in bp["all_breaks"]]}

    # variance inflation factors
    vif = {}
    C = Xc[rows]
    for j, n in enumerate(cnames):
        others = np.column_stack([np.ones(len(rows)), np.delete(C, j, axis=1)])
        r2 = ec.ols(C[:, j], others, hac_lags=0)["r2"]
        vif[n] = 1 / (1 - r2) if r2 < 1 else None
    out["vif"] = vif

    # blocks of the fair value
    blocks = {b: [None if not np.isfinite(v) else round(float(v), 2)
                  for v in sum((est["coef"][n] * panel[n] for n in ns), np.zeros(len(months)))]
              for b, ns in BLOCKS.items()}
    out["blocks"] = {"const": est["coef"]["const"], **blocks}
    out["fair_value"] = [None if not np.isfinite(v) else round(float(v), 2) for v in fv]
    return out


def rolling(panel, months, window=60):
    """Descriptive: static OLS of s on a constant and the continuous regressors over 60-month windows."""
    s = panel["s"]
    Xc = np.column_stack([panel[k] for k in CONT])
    ok = np.isfinite(s) & np.isfinite(Xc).all(axis=1)
    idx = np.where(ok)[0]
    out = {"months": [], **{k: [] for k in CONT}}
    for end in range(window - 1, len(idx)):
        w = idx[end - window + 1:end + 1]
        if w[-1] - w[0] != window - 1:
            continue
        X, names = ec.drop_constant_columns(np.column_stack([np.ones(window), Xc[w]]), ["const", *CONT], keep=1)
        b = np.linalg.lstsq(X, s[w], rcond=None)[0]
        coef = dict(zip(names, b))
        out["months"].append(months[w[-1]])
        for k in CONT:
            out[k].append(round(float(coef[k]), 3) if k in coef else None)
    return out


# ----------------------------------------------------------------------------------------------- France

def france_variant(inputs, it_panel):
    """Italian coefficients known at the end of May 2024, applied unchanged to French inputs from June 2024."""
    fr = build_panel(inputs, country="FR")
    t = it_panel["months"].index(FR_FREEZE)
    Xc, Xd, cnames, names = design(it_panel)
    s = it_panel["s"].copy(); s[t + 1:] = np.nan
    Xc = Xc.copy(); Xd = Xd.copy(); Xc[t + 1:] = np.nan; Xd[t + 1:] = np.nan
    coef = ec.dols(s, Xc, Xd, names, last=t - 2)["coef"]
    Xf = np.column_stack([*(fr[k] for k in CONT), *(fr[k] for k in DUMMIES)])
    fv = ec.fair_value(coef, Xf, names)
    g = fr["s"] - fv
    months = fr["months"]
    last = max(i for i in range(len(months)) if np.isfinite(fr["s"][i]))
    start = months.index(FR_START)
    stats = {}
    idx = np.arange(len(months))
    for h in (1, 3):
        act, fc, ar = [], [], []
        for tt in range(start, last - h + 1):
            pairs = np.isfinite(g) & np.isfinite(fr["s"]) & (idx + h <= tt)
            dy = fr["s"][idx[pairs] + h] - fr["s"][pairs]
            ok = np.isfinite(dy)
            A = np.column_stack([np.ones(ok.sum()), g[pairs][ok]])
            al, be = np.linalg.lstsq(A, dy[ok], rcond=None)[0]
            fc.append(al + be * g[tt]); act.append(fr["s"][tt + h] - fr["s"][tt]); ar.append(ar1_forecast(fr["s"], tt, h))
        stats[str(h)] = ec.forecast_stats(act, fc, ar, h) if len(act) >= 3 else None
    r = lambda a: [None if not np.isfinite(v) else round(float(v), 2) for v in a]
    return {"coef_from": FR_FREEZE, "coef": coef, "months": months, "s": r(fr["s"]), "fair_value": r(fv), "gap": r(g),
            "evaluation_start": FR_START, "stats": stats}


# ----------------------------------------------------------------------------------------------- output

def clean(x):
    """JSON-safe: NaN and inf become None, numpy scalars become floats."""
    if isinstance(x, dict):
        return {k: clean(v) for k, v in x.items()}
    if isinstance(x, list | tuple):
        return [clean(v) for v in x]
    if isinstance(x, np.integer):
        return int(x)
    if isinstance(x, float | np.floating):
        return None if not math.isfinite(float(x)) else round(float(x), 5)
    return x


def summarise_backtest(bt):
    """Keep the statistics and a compact path (real-time fair value, gap, threshold, 3-month forecast)."""
    rows = bt["rows"]
    return {"origin": bt["origin"], "stats": bt["stats"],
            "strategy": {k: {"all": v["all"], "ex_2011_2012": v["ex_2011_2012"], "months": v["months"],
                             "cum_pnl": list(np.round(np.cumsum(v["pnl"]), 2)), "positions": v["positions"]}
                         for k, v in bt["strategy"].items()},
            "strategy_registered": {k: {"all": v["all"], "ex_2011_2012": v["ex_2011_2012"]}
                                    for k, v in bt["strategy_registered"].items()},
            "path": {"months": [r["month"] for r in rows], "s": [r["s"] for r in rows],
                     "fair_value": [r["fair_value"] for r in rows], "gap": [r["gap"] for r in rows],
                     "k": [r["k"] for r in rows], "f3": [r["f3"] for r in rows]}}


def missing_vintages(vintages):
    """Spring and autumn keys between the first and the last stored vintage that are absent. A gap would make the
    step function hold an older forecast for too long, so the model refuses to run."""
    keys = {v["key"] for v in vintages}
    first, last = min(keys, key=order), max(keys, key=order)
    out = []
    for y in range(int(first[:4]), int(last[:4]) + 1):
        for k in (f"{y}-S", f"{y}-A"):
            if (k in keys) or not (order(first) <= order(k) <= order(last)):
                continue
            out.append(k)
    return out


def order(key):
    """'2011-S' -> 4022, '2011-A' -> 4023: chronological order of vintage keys."""
    return int(key[:4]) * 2 + (0 if key.endswith("S") else 1)


def load_inputs():
    names = {"irs": DATA / "spreads" / "irs_monthly.json", "ameco": INPUTS / "ameco_vintages.json",
             "purchases": INPUTS / "ecb_purchases.json", "debt": INPUTS / "gov_debt.json",
             "epu": INPUTS / "epu.json", "ciss": INPUTS / "ciss.json"}
    out = {}
    for k, p in names.items():
        if not p.exists():
            raise FileNotFoundError(f"missing input {p.relative_to(ROOT)}")
        out[k] = json.loads(p.read_text(encoding="utf-8"))
    gaps = missing_vintages(out["ameco"]["vintages"])
    if gaps or "2011-S" not in {v["key"] for v in out["ameco"]["vintages"]}:
        raise FileNotFoundError(f"incomplete AMECO vintages (missing {', '.join(gaps) or 'spring 2011'})")
    return out


def write_panel_csv(panel, path):
    with path.open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["month", "spread_bp", "debt_diff_pp", "primary_balance_diff_pp", "log_epu_lag1", "ciss_ea", "qe_share_pct", *DUMMIES])
        for i, m in enumerate(panel["months"]):
            vals = [panel[k][i] for k in ["s", *CONT, *DUMMIES]]
            w.writerow([m, *("" if not np.isfinite(v) else round(float(v), 4) for v in vals)])


def run(inputs):
    base = build_panel(inputs)
    months = base["months"]
    headline = {sp: backtest(base, origin) for sp, origin in SPLITS.items()}
    variants = {}
    specs = {
        "overall_balance": dict(panel=build_panel(inputs, balance="UBLGE")),
        "us_ciss": dict(panel=build_panel(inputs, ciss_area="US")),
        "interaction": dict(panel=base, interaction=True),
        "rolling_120": dict(panel=base, window=120),
        "revised_fiscal": dict(panel=build_panel(inputs, fiscal_mode="revised")),
    }
    for name, sp in specs.items():
        variants[name] = {}
        for split, origin in SPLITS.items():
            bt = backtest(sp["panel"], origin, interaction=sp.get("interaction", False), window=sp.get("window"))
            variants[name][split] = {"stats": bt["stats"],
                                     "strategy": {k: {"all": v["all"], "ex_2011_2012": v["ex_2011_2012"]}
                                                  for k, v in bt["strategy"].items()},
                                     "strategy_registered": {k: {"all": v["all"]} for k, v in bt["strategy_registered"].items()}}
    r = lambda a: [None if not np.isfinite(v) else round(float(v), 3) for v in a]
    result = {
        "generated_at": datetime.now(UTC).isoformat(timespec="seconds"),
        "preregistration": {"path": PREREG, "url": f"{REPO}/blob/main/{PREREG}"},
        "verdict": verdict(headline),
        "full_sample": full_sample(base, months),
        "rolling_60": rolling(base, months),
        "headline": {sp: summarise_backtest(bt) for sp, bt in headline.items()},
        "variants": variants,
        "france": france_variant(inputs, base),
        "panel": {"months": months, **{k: r(base[k]) for k in ["s", *CONT]}},
        "exploratory_runs": [],
        "sources": [
            "ECB statistics: IRS (10-year convergence yields), CISS, PSPP and PEPP breakdowns",
            "European Commission, AMECO forecast vintages (CC BY 4.0); differentials computed by this site",
            "Eurostat, gov_10q_ggdebt (CC BY 4.0)",
            "Baker, Bloom and Davis, Measuring Economic Policy Uncertainty, www.PolicyUncertainty.com",
        ],
        "vintages": [v["key"] for v in inputs["ameco"]["vintages"]],
    }
    return base, clean(result)


def main():
    try:
        inputs = load_inputs()
    except FileNotFoundError as e:
        print(f"[spread_model] {e}", file=sys.stderr)
        sys.exit(1)
    panel, result = run(inputs)
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "results.json").write_text(json.dumps(result, separators=(",", ":")), encoding="utf-8")
    write_panel_csv(panel, OUT / "panel_it.csv")
    v = result["verdict"]
    st = {sp: result["headline"][sp]["stats"]["3"] for sp in SPLITS}
    print(f"[spread_model] {v['label']}; h=3 OOS R2 A={st['A']['oos_r2']} B={st['B']['oos_r2']}, "
          f"CW p A={st['A']['cw_p']} B={st['B']['cw_p']}")


if __name__ == "__main__":
    main()
