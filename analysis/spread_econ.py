"""Econometric building blocks of the spread model, kept free of any data loading so that they can be tested alone.

OLS with Newey-West standard errors, dynamic OLS (Stock and Watson 1993), Bai-Perron break dates by dynamic
programming, forecast comparison tests (Clark and West 2007, Diebold and Mariano 1995) and strategy statistics.
Unit-root and cointegration tests come from statsmodels. Arrays are numpy float arrays, NaN for missing values.
"""
import math

import numpy as np


def nw_lag(n):
    """Newey-West automatic lag, floor(4 (T/100)^(2/9))."""
    return int(math.floor(4 * (n / 100) ** (2 / 9)))


def drop_constant_columns(X, names, keep=0):
    """Remove columns with no variation (a dummy that is always 0 in the window), except the first `keep` columns."""
    cols = [i for i in range(X.shape[1]) if i < keep or np.ptp(X[:, i]) > 1e-12]
    return X[:, cols], [names[i] for i in cols]


def ols(y, X, hac_lags=None):
    """OLS of y on X (X already holds a constant if one is wanted). Returns a dict with coefficients, Newey-West
    standard errors (Bartlett kernel, `hac_lags` lags, automatic if None), residuals, R² and number of observations."""
    n, k = X.shape
    beta, *_ = np.linalg.lstsq(X, y, rcond=None)
    resid = y - X @ beta
    lags = nw_lag(n) if hac_lags is None else hac_lags
    xinv = np.linalg.pinv(X.T @ X)
    xu = X * resid[:, None]
    S = xu.T @ xu
    for lag in range(1, lags + 1):
        w = 1 - lag / (lags + 1)
        G = xu[lag:].T @ xu[:-lag]
        S += w * (G + G.T)
    cov = xinv @ S @ xinv
    se = np.sqrt(np.clip(np.diag(cov), 0, None))
    tss = float(((y - y.mean()) ** 2).sum())
    r2 = 1 - float((resid ** 2).sum()) / tss if tss > 0 else float("nan")
    return {"beta": beta, "se": se, "resid": resid, "r2": r2, "n": n, "lags": lags}


def diff(x):
    out = np.full_like(x, np.nan)
    out[1:] = x[1:] - x[:-1]
    return out


def shift(x, k):
    """Value at t+k placed at t (k > 0 is a lead, k < 0 a lag)."""
    out = np.full_like(x, np.nan)
    if k > 0:
        out[:-k] = x[k:]
    elif k < 0:
        out[-k:] = x[:k]
    else:
        out[:] = x
    return out


def dols_design(Xc, leads=2, lags=2):
    """Leads and lags of the first differences of the continuous regressors, one column per (variable, offset)."""
    cols = []
    for j in range(Xc.shape[1]):
        d = diff(Xc[:, j])
        for k in range(-lags, leads + 1):
            cols.append(shift(d, k))
    return np.column_stack(cols) if cols else np.empty((Xc.shape[0], 0))


def dols(y, Xc, Xd, names, last=None, first=None, leads=2, lags=2, hac_lags=None):
    """Dynamic OLS of y on a constant, the continuous regressors Xc, the dummies Xd and leads and lags of ΔXc.

    Only rows first..last (inclusive indexes) where every term is finite are used. Returns the long-run
    coefficients by name (constant under "const"; regressors with no variation in the window get 0) and the
    full OLS output. The fair value of any row is const + Σ coef x regressor (lead and lag terms excluded).
    """
    T = len(y)
    dd = dols_design(Xc, leads, lags)
    X = np.column_stack([np.ones(T), Xc, Xd, dd])
    all_names = ["const", *names, *[f"d{j}" for j in range(dd.shape[1])]]
    mask = np.isfinite(y) & np.isfinite(X).all(axis=1)
    idx = np.arange(T)
    if last is not None:
        mask &= idx <= last
    if first is not None:
        mask &= idx >= first
    Xw, kept = drop_constant_columns(X[mask], all_names, keep=1)
    fit = ols(y[mask], Xw, hac_lags)
    coef = {n: 0.0 for n in ["const", *names]}
    se = {n: None for n in ["const", *names]}
    for n, b, s in zip(kept, fit["beta"], fit["se"]):
        if n in coef:
            coef[n], se[n] = float(b), float(s)
    return {"coef": coef, "se": se, "fit": fit, "rows": idx[mask]}


def fair_value(coef, X, names):
    """const + Σ coef[name] x X[:, name]; NaN where a regressor is missing."""
    out = np.full(X.shape[0], coef["const"])
    for j, n in enumerate(names):
        out = out + coef[n] * X[:, j]
    return out


def segment_ssr_tables(y, X):
    """Cumulative cross-products so that the SSR of any segment [i, j] costs one small solve."""
    n, k = X.shape
    cxx = np.zeros((n + 1, k, k)); cxy = np.zeros((n + 1, k)); cyy = np.zeros(n + 1)
    cxx[1:] = np.cumsum(X[:, :, None] * X[:, None, :], axis=0)
    cxy[1:] = np.cumsum(X * y[:, None], axis=0)
    cyy[1:] = np.cumsum(y * y)

    cache = {}

    def ssr(i, j):  # rows i..j inclusive
        if (i, j) not in cache:
            A = cxx[j + 1] - cxx[i]; b = cxy[j + 1] - cxy[i]
            beta = np.linalg.pinv(A) @ b
            cache[(i, j)] = float(cyy[j + 1] - cyy[i] - beta @ b)
        return cache[(i, j)]

    return ssr


def bai_perron(y, X, max_breaks=5, trim=0.15):
    """Global SSR minimisation over all partitions with at most `max_breaks` breaks (Bai and Perron 2003), each
    segment at least floor(trim x T) long, all coefficients allowed to change. The number of breaks is chosen by
    BIC. Returns {"breaks": [last index of each regime but the last], "bic": [...], "ssr": [...], "h": h}."""
    T, q = X.shape
    h = max(int(math.floor(trim * T)), q + 1)
    ssr = segment_ssr_tables(y, X)
    m_max = min(max_breaks, T // h - 1)
    # cost[m][j]: best SSR of rows 0..j with m breaks; arg[m][j]: last break position
    cost = [dict() for _ in range(m_max + 1)]
    arg = [dict() for _ in range(m_max + 1)]
    for j in range(h - 1, T):
        cost[0][j] = ssr(0, j)
    for m in range(1, m_max + 1):
        for j in range((m + 1) * h - 1, T):
            best, best_b = math.inf, None
            for b in range(m * h - 1, j - h + 1):
                if b in cost[m - 1]:
                    c = cost[m - 1][b] + ssr(b + 1, j)
                    if c < best:
                        best, best_b = c, b
            if best_b is not None:
                cost[m][j], arg[m][j] = best, best_b
    out_ssr, bic, dates = [], [], []
    for m in range(m_max + 1):
        total = cost[m].get(T - 1)
        if total is None:
            break
        p = (m + 1) * q + m
        out_ssr.append(total)
        bic.append(T * math.log(total / T) + p * math.log(T))
        bks, j = [], T - 1
        for mm in range(m, 0, -1):
            j = arg[mm][j]
            bks.append(j)
        dates.append(sorted(bks))
    best = int(np.argmin(bic))
    return {"breaks": dates[best], "all_breaks": dates, "bic": bic, "ssr": out_ssr, "h": h, "chosen": best}


def mean_test(d, lags):
    """t-statistic of the mean of d with a Newey-West standard error."""
    d = np.asarray(d, float)
    n = len(d)
    if n < 3:
        return float("nan"), float("nan")
    fit = ols(d, np.ones((n, 1)), hac_lags=lags)
    se = fit["se"][0]
    return float(fit["beta"][0]), float(fit["beta"][0] / se) if se > 0 else float("nan")


def norm_cdf(x):
    return 0.5 * (1 + math.erf(x / math.sqrt(2)))


def forecast_stats(actual, model, ar, h):
    """Out-of-sample comparison of a forecast of the change in the spread against the random walk (forecast 0)
    and an AR(1) benchmark. Returns R² against the random walk, the Clark-West statistic and one-sided p-value,
    and the Diebold-Mariano statistic against the AR(1) with its two-sided p-value (negative = model better)."""
    a, f, g = (np.asarray(v, float) for v in (actual, model, ar))
    ok = np.isfinite(a) & np.isfinite(f) & np.isfinite(g)
    a, f, g = a[ok], f[ok], g[ok]
    e_m, e_rw, e_ar = a - f, a, a - g
    r2 = 1 - float((e_m ** 2).sum() / (e_rw ** 2).sum()) if (e_rw ** 2).sum() > 0 else float("nan")
    lags = max(h - 1, 0)
    _, cw_t = mean_test(e_rw ** 2 - (e_m ** 2 - f ** 2), lags)
    dm_mean, dm_t = mean_test(e_m ** 2 - e_ar ** 2, lags)
    r2_ar = 1 - float((e_ar ** 2).sum() / (e_rw ** 2).sum()) if (e_rw ** 2).sum() > 0 else float("nan")
    return {"n": int(ok.sum()), "oos_r2": r2, "oos_r2_ar1": r2_ar,
            "rmse_model": float(np.sqrt((e_m ** 2).mean())), "rmse_rw": float(np.sqrt((e_rw ** 2).mean())),
            "rmse_ar1": float(np.sqrt((e_ar ** 2).mean())),
            "cw_stat": cw_t, "cw_p": 1 - norm_cdf(cw_t) if math.isfinite(cw_t) else float("nan"),
            "dm_stat": dm_t, "dm_p": 2 * (1 - norm_cdf(abs(dm_t))) if math.isfinite(dm_t) else float("nan")}


def strategy_stats(pnl, positions):
    """Monthly P&L in bp -> annualised mean, volatility, Sharpe, max drawdown, hit ratio (months in position) and
    time in market."""
    p = np.asarray(pnl, float)
    pos = np.asarray(positions, float)
    if len(p) < 2:
        return None
    cum = np.cumsum(p)
    peak = np.maximum.accumulate(np.concatenate([[0.0], cum]))[1:]
    sd = float(p.std(ddof=1))
    active = pos != 0
    return {"months": len(p), "ann_mean_bp": float(p.mean() * 12), "ann_vol_bp": float(sd * math.sqrt(12)),
            "sharpe": float(p.mean() / sd * math.sqrt(12)) if sd > 0 else float("nan"),
            "max_drawdown_bp": float((peak - cum).max()), "total_bp": float(cum[-1]),
            "hit_ratio": float((p[active] > 0).mean()) if active.any() else float("nan"),
            "time_in_market": float(active.mean())}
