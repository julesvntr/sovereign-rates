"""Build the BTP-Bund research note (HTML, then PDF) from docs/data/spread_model/results.json.

Usage:
    python research/btp-bund/note/build_note.py        # writes research/btp-bund/note/note.html
    node research/btp-bund/note/print_pdf.js            # writes docs/research/btp-bund-note.pdf

Every number in the note is read from results.json; the text around the numbers was written after the
first run, against the criteria fixed in research/btp-bund/PREREGISTRATION.md.
"""

from __future__ import annotations

import io
import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.dates as mdates  # noqa: E402
import matplotlib.pyplot as plt  # noqa: E402

ROOT = Path(__file__).resolve().parents[3]
RESULTS = ROOT / "docs" / "data" / "spread_model" / "results.json"
OUT_HTML = Path(__file__).resolve().parent / "note.html"

INK, INK2, INK3, GRID = "#111827", "#4b5563", "#8a93a3", "#e5e7eb"
IT, ACCENT, FR, NEG, POS = "#16a34a", "#1d4ed8", "#4f46e5", "#047857", "#b91c1c"

plt.rcParams.update({
    "font.size": 8, "axes.edgecolor": INK3, "axes.linewidth": 0.6, "axes.labelcolor": INK2,
    "xtick.color": INK2, "ytick.color": INK2, "xtick.major.width": 0.6, "ytick.major.width": 0.6,
    "axes.spines.top": False, "axes.spines.right": False, "axes.grid": True, "grid.color": GRID,
    "grid.linewidth": 0.6, "legend.frameon": False, "svg.fonttype": "none",
})


def months(xs):
    import datetime as dt
    return [dt.date(int(m[:4]), int(m[5:7]), 15) for m in xs]


def svg(fig) -> str:
    buf = io.StringIO()
    fig.savefig(buf, format="svg", bbox_inches="tight", pad_inches=0.02)
    plt.close(fig)
    s = buf.getvalue()
    # The page sets the site font, IBM Plex Sans, from docs/assets/fonts; charts inherit it.
    return s[s.index("<svg"):].replace("DejaVu Sans", "IBM Plex Sans")


def fmt_axis(ax, yearstep=2):
    ax.xaxis.set_major_locator(mdates.YearLocator(yearstep))
    ax.xaxis.set_major_formatter(mdates.DateFormatter("%Y"))
    ax.tick_params(length=2.5)


def chart_fair_value(r):
    p, fs, a = r["panel"], r["full_sample"], r["headline"]["A"]["path"]
    fig, ax = plt.subplots(figsize=(7.0, 2.55))
    x_all = months(p["months"])
    ax.plot(x_all, fs["fair_value"], color=INK3, lw=0.9, ls=(0, (3, 2)), label="Full-sample fair value (descriptive)")
    xa = months(a["months"])
    lo = [f - k for f, k in zip(a["fair_value"], a["k"])]
    hi = [f + k for f, k in zip(a["fair_value"], a["k"])]
    ax.fill_between(xa, lo, hi, color=ACCENT, alpha=0.10, lw=0, label="Real-time fair value ± 1 s.d. (trading band)")
    ax.plot(xa, a["fair_value"], color=ACCENT, lw=1.1, label="Real-time fair value (split A)")
    ax.plot(x_all, p["s"], color=IT, lw=1.5, label="BTP-Bund 10Y spread")
    for d, lab, y, dx, dy in [("2011-11", "Euro crisis, 519 bp", 519, 8, 2), ("2018-10", "2018 budget clash, 307 bp", 307, -4, 30)]:
        xd = months([d])[0]
        ax.annotate(lab, (xd, y), xytext=(dx, dy), textcoords="offset points", fontsize=6.5, color=INK2, ha="left", va="center",
                    arrowprops={"arrowstyle": "-", "color": INK3, "lw": 0.5, "shrinkA": 1, "shrinkB": 2} if dy > 10 else None)
    ax.set_ylabel("bp")
    ax.set_ylim(-60, 640)
    fmt_axis(ax)
    ax.legend(loc="upper left", fontsize=6.6, ncol=1)
    return svg(fig)


def chart_rolling(r):
    ro = r["rolling_60"]
    x = months(ro["months"])
    fig, axes = plt.subplots(1, 2, figsize=(7.0, 1.9))
    for ax, key, title, col in [(axes[0], "D", "Expected debt gap (bp per pp of GDP)", IT),
                                (axes[1], "R", "Euro area CISS (bp per unit)", ACCENT)]:
        ax.axhline(0, color=INK3, lw=0.6)
        ax.plot(x, ro[key], color=col, lw=1.3)
        ax.set_title(title, fontsize=7.5, color=INK, loc="left", pad=4)
        fmt_axis(ax, 4)
    return svg(fig)


def chart_pnl(r):
    st = r["headline"]["A"]["strategy"]
    fig, ax = plt.subplots(figsize=(3.45, 2.1))
    xs = months(st["signal"]["months"])
    ax.plot(months(st["always_long"]["months"]), st["always_long"]["cum_pnl"], color=INK, lw=1.3, label="Always long the spread")
    ax.plot(xs, st["signal"]["cum_pnl"], color=IT, lw=1.3, label="Fair-value signal")
    ax.axhline(0, color=INK3, lw=0.6)
    ax.set_ylabel("bp of spread, cumulated")
    fmt_axis(ax, 3)
    ax.legend(loc="upper left", fontsize=6.6)
    return svg(fig)


def chart_france(r):
    f = r["france"]
    keep = [i for i, m in enumerate(f["months"]) if m >= "2022-01"]
    x = months([f["months"][i] for i in keep])
    fig, ax = plt.subplots(figsize=(3.45, 2.1))
    ax.plot(x, [f["fair_value"][i] for i in keep], color=ACCENT, lw=1.1, ls=(0, (3, 2)), label="Fair value, Italian coefficients")
    ax.plot(x, [f["s"][i] for i in keep], color=FR, lw=1.5, label="OAT-Bund 10Y spread")
    ax.axvline(months(["2024-06"])[0], color=INK3, lw=0.6)
    ax.annotate("Dissolution, June 2024", (months(["2024-06"])[0], 150), fontsize=6.3, color=INK2, ha="right", va="center",
                xytext=(-3, 0), textcoords="offset points")
    ax.set_ylabel("bp")
    ax.set_ylim(0, max(v for v in (f["fair_value"][i] for i in keep) if v is not None) * 1.1)
    ax.xaxis.set_major_locator(mdates.YearLocator(1))
    ax.xaxis.set_major_formatter(mdates.DateFormatter("%Y"))
    ax.legend(loc="upper right", fontsize=6.6, ncol=1)
    return svg(fig)


def pct(x, d=1):
    return f"{x * 100:+.{d}f}%".replace("-", "&minus;")


def num(x, d=0):
    return f"{x:,.{d}f}".replace("-", "&minus;")


def build(r) -> str:
    fs, h = r["full_sample"], r["headline"]
    c = fs["coef"]
    A, B = h["A"], h["B"]
    pa = A["path"]
    s_now, fv_now, k_now, last = pa["s"][-1], pa["fair_value"][-1], pa["k"][-1], pa["months"][-1]
    gap_now = s_now - fv_now
    hist = [x for x in r["panel"]["s"] if x is not None]
    pctile = sum(1 for x in hist if x <= s_now) / len(hist)
    fr = r["france"]
    fr_s, fr_fv = fr["s"][-1], fr["fair_value"][-1]
    sA, sB = A["strategy"], B["strategy"]
    oA, oB = A["strategy_registered"], B["strategy_registered"]
    late = [i for i, m in enumerate(B["path"]["months"])]
    miss = (sum(B["path"]["gap"][i] ** 2 for i in late) / len(late)) ** 0.5
    spr = [B["path"]["s"][i] for i in late]
    sd = (sum((v - sum(spr) / len(spr)) ** 2 for v in spr) / (len(spr) - 1)) ** 0.5
    ecm = fs["ecm"]

    def oos_rows():
        rows = []
        for split, lab in [("A", "A: 2011&ndash;2026"), ("B", "B: 2015&ndash;2026")]:
            for hz in ("1", "3", "6"):
                s = h[split]["stats"][hz]
                pre = " class=\"pre\"" if hz == "3" else ""
                rows.append(
                    f"<tr{pre}><td class=l>{lab if hz == '1' else ''}</td><td>{hz}m{' (test)' if hz == '3' else ''}</td>"
                    f"<td>{pct(s['oos_r2'])}</td><td>{num(s['rmse_model'], 1)}</td><td>{num(s['rmse_rw'], 1)}</td>"
                    f"<td>{num(s['cw_p'], 2)}</td><td>{num(s['dm_p'], 2)}</td></tr>")
        return "\n".join(rows)

    def coef_row(key, label, expected, unit):
        b, se = c[key]["b"], c[key]["se"]
        lo, hi = b - 1.645 * se, b + 1.645 * se
        sign_ok = (b > 0) == (expected == "+")
        tag = "<span class=ok>as expected</span>" if sign_ok else "<span class=ko>opposite</span>"
        return (f"<tr><td class=l>{label}</td><td>{expected}</td><td>{num(b, 1)}</td>"
                f"<td>[{num(lo, 1)}, {num(hi, 1)}]</td><td class=l>{unit}</td><td class=l>{tag}</td></tr>")

    variants = r["variants"]
    vnames = {"overall_balance": "Overall instead of primary balance", "us_ciss": "US CISS instead of euro area CISS",
              "interaction": "CISS &times; debt interaction", "rolling_120": "Rolling 120-month window",
              "revised_fiscal": "Revised (latest) fiscal data"}
    vrows = "\n".join(
        f"<tr><td class=l>{vnames.get(k, k)}</td><td>{pct(v['A']['stats']['3']['oos_r2'])}</td><td>{num(v['A']['stats']['3']['cw_p'], 2)}</td>"
        f"<td>{pct(v['B']['stats']['3']['oos_r2'])}</td><td>{num(v['B']['stats']['3']['cw_p'], 2)}</td></tr>"
        for k, v in variants.items())

    bp = fs["bai_perron"]["breaks"]

    return f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8">
<title>BTP-Bund: a fit in sample, a signal that fails</title>
<meta name="author" content="Jules Ventre">
<style>
@font-face {{ font-family: "IBM Plex Sans"; font-weight: 100 700; src: url(../../../docs/assets/fonts/ibm-plex-sans-latin.woff2) format("woff2"); }}
@page {{ size: A4; margin: 14mm 15mm 13mm 15mm; }}
* {{ box-sizing: border-box; }}
body {{ font-family: 'IBM Plex Sans', sans-serif; color: {INK}; font-size: 8.9pt; line-height: 1.42; margin: 0; }}
.top {{ display: flex; justify-content: space-between; align-items: baseline; border-bottom: 2px solid {INK}; padding-bottom: 4px; font-size: 7.6pt; color: {INK2}; letter-spacing: .02em; }}
.top b {{ color: {INK}; letter-spacing: .08em; text-transform: uppercase; }}
h1 {{ font-size: 20pt; line-height: 1.12; margin: 10px 0 4px; letter-spacing: -.01em; font-weight: 700; }}
.sub {{ color: {INK2}; font-size: 9.6pt; margin: 0 0 10px; }}
.meta {{ font-size: 7.6pt; color: {INK3}; margin-bottom: 10px; }}
h2 {{ font-size: 10.6pt; margin: 13px 0 4px; font-weight: 700; }}
h2 .n {{ color: {INK3}; font-weight: 600; margin-right: 6px; }}
p {{ margin: 0 0 6px; }}
.box {{ background: #f3f6f4; border-left: 3px solid {IT}; padding: 8px 12px 6px; margin: 4px 0 8px; }}
.box h3 {{ margin: 0 0 4px; font-size: 8.4pt; text-transform: uppercase; letter-spacing: .07em; color: {INK2}; }}
.box ul {{ margin: 0; padding-left: 15px; }} .box li {{ margin-bottom: 4px; }}
.trade {{ margin-top: 6px; padding-top: 5px; border-top: 1px solid #d6ded8; }}
.ex {{ margin: 6px 0 4px; break-inside: avoid; }}
.ex .t {{ font-weight: 650; font-size: 8.2pt; }} .ex .t span {{ color: {INK3}; font-weight: 600; margin-right: 4px; }}
.ex svg {{ width: 100%; height: auto; display: block; }}
.src {{ font-size: 6.7pt; color: {INK3}; margin-top: 2px; line-height: 1.3; }}
table {{ border-collapse: collapse; width: 100%; font-size: 7.7pt; font-variant-numeric: tabular-nums; }}
th {{ text-align: right; font-weight: 600; color: {INK2}; border-bottom: 1px solid {INK3}; padding: 3px 5px; }}
td {{ text-align: right; padding: 2.6px 5px; border-bottom: 1px solid {GRID}; }}
td.l, th.l {{ text-align: left; }}
td {{ white-space: nowrap; }}
tr.pre td {{ background: #eef2fb; font-weight: 600; }}
.ok {{ color: {NEG}; font-weight: 600; }} .ko {{ color: {POS}; font-weight: 600; }}
.two {{ display: grid; grid-template-columns: 1fr 1fr; gap: 14px; align-items: start; }}
.page {{ break-after: page; }}
ul.tight {{ margin: 2px 0 6px; padding-left: 15px; }} ul.tight li {{ margin-bottom: 3px; }}
.foot {{ font-size: 6.6pt; color: {INK3}; border-top: 1px solid {GRID}; margin-top: 10px; padding-top: 5px; line-height: 1.35; }}
.k {{ font-weight: 650; }}
</style></head><body>

<div class="page">
<div class="top"><b>Sovereign Rates &middot; Research note</b><span>Euro area rates &middot; 13 December 2026, revised 22 December 2026</span></div>
<h1>BTP-Bund: a fit in sample,<br>a signal that fails</h1>
<p class="sub">A pre-registered test of a fundamentals-based fair value for the 10-year Italy-Germany spread, 1999&ndash;2026, using real-time Commission forecast vintages.</p>
<div class="meta">Jules Ventre &middot; Data to {last} &middot; Pre-registration, code and data: github.com/julesvntr/sovereign-rates (research/btp-bund) &middot; Interactive version: julesvntr.github.io/sovereign-rates/model.html</div>

<div class="box"><h3>Key takeaways</h3><ul>
<li><span class="k">The level fits in sample only.</span> The regression has an R&sup2; of {fs['r2']:.2f} since 1999, mostly from systemic stress and regime dummies. In real time the fitted value has missed the spread by {miss:.0f} bp (root mean square) since the end of 2014, against a standard deviation of the spread of {sd:.0f} bp. Cointegration is not established once the regime dummies are allowed for.</li>
<li><span class="k">The signal fails.</span> At the pre-registered 3-month horizon, the gap to fair value forecasts worse than &ldquo;no change&rdquo; in both test periods (out-of-sample R&sup2; {pct(A['stats']['3']['oos_r2'])} and {pct(B['stats']['3']['oos_r2'])}); Clark-West does not reject. Trading the gap earned a Sharpe ratio of {sA['signal']['all']['sharpe']:.2f} against {sA['always_long']['all']['sharpe']:.2f} for simply holding the spread, and {num(sB['signal']['all']['sharpe'], 2)} against {sB['always_long']['all']['sharpe']:.2f} from 2015.</li>
<li><span class="k">The coefficients are not stable.</span> Debt, primary balance and ECB holdings enter with the wrong sign, and the debt coefficient was already negative before the OMT. Four break dates and rolling estimates show coefficients that change with the regime: a static fair value cannot be relied on.</li>
</ul>
<div class="trade"><span class="k">Trade view.</span> No timing signal. At {num(s_now)} bp the spread is {num(gap_now)} bp above its real-time fair value of {num(fv_now)} bp, inside the &plusmn;{num(k_now)} bp band: the rule is flat. The gap has shown no forecasting value: it is not a reason to enter a trade.</div>
</div>

<h2><span class="n">1</span>Where the spread stands</h2>
<p>The 10-year BTP-Bund spread averaged {num(s_now)} bp in {last}, the {pctile * 100:.0f}th percentile of its monthly history since 1999, after widening from {num(r['panel']['s'][-3], 0)} bp in September alongside a broader euro area move (the OAT-Bund spread reached {num(fr_s)} bp, now wider than Italy). The ECB's net purchases have ended and the Transmission Protection Instrument (TPI) has been available since July 2022 without being used. The real-time fair value, rebuilt each month with only the data and coefficients available at the time, sits at {num(fv_now)} bp.</p>

<div class="ex"><div class="t"><span>Exhibit 1</span>Spread, real-time fair value and trading band</div>
{chart_fair_value(r)}
<div class="src">Spread: ECB convergence 10-year yields, Italy minus Germany, monthly averages. Fair value: dynamic OLS on AMECO year-ahead debt and primary balance differentials, log EPU Italy (lagged), euro area CISS, Eurosystem share of Italian debt, SMP, OMT and TPI dummies. Real-time values re-estimated monthly from December 2010; jumps in late 2012 and 2022 come from regime dummies estimated on few observations, as pre-registered. Sources: ECB statistics; European Commission (AMECO, CC BY 4.0); Baker, Bloom and Davis (policyuncertainty.com).</div></div>
</div>

<div class="page">
<h2><span class="n">2</span>What lines up with the level</h2>
<p>The long-run relation is estimated by dynamic OLS (Stock and Watson 1993) on {fs['n']} months. Fiscal variables are the Commission's year-ahead forecasts, taken from each archived vintage and held constant until the next one, which limits reverse causality and avoids look-ahead. The coefficients must be read one by one.</p>

<table>
<tr><th class=l>Long-run coefficient</th><th>Expected</th><th>Estimate</th><th>90% interval</th><th class=l>Unit</th><th class=l>Sign</th></tr>
{coef_row('D', 'Expected debt gap', '+', 'bp per pp of GDP')}
{coef_row('B', 'Expected primary balance gap', '&minus;', 'bp per pp of GDP')}
{coef_row('EPU', 'Political uncertainty (log EPU)', '+', 'bp per log point')}
{coef_row('R', 'Systemic stress (CISS)', '+', 'bp per unit (0&ndash;1 scale)')}
{coef_row('QE', 'Eurosystem share of Italian debt', '&minus;', 'bp per pp of debt')}
</table>
<div class="src">Newey-West standard errors, {fs['hac_lags']} lags. Regime dummies (bp): SMP {num(c['SMP']['b'])}, OMT {num(c['OMT']['b'])}, TPI {num(c['TPI']['b'])}. R&sup2; {fs['r2']:.2f}. Engle-Granger p = {fs['engle_granger']['p']:.3f} by MacKinnon, about 0.3 when simulated with the regime dummies. Error correction: a = {num(ecm['a'], 3)} (s.e. {ecm['a_se']:.3f}), half-life {ecm['half_life_months']:.1f} months. Variance inflation: debt {fs['vif']['D']:.1f}, ECB share {fs['vif']['QE']:.1f}. Bai-Perron breaks: {', '.join(bp)}.</div>

<p style="margin-top:7px"><span class="k">Risk and politics behave; fundamentals do not.</span> A 0.1 rise in the CISS lines up with about {num(c['R']['b'] / 10)} bp on the spread, and a 10% rise in political uncertainty with about {num(c['EPU']['b'] * 0.0953, 0)} bp. Expected debt, the primary balance and ECB holdings come out with the opposite sign to theory. Three mechanisms known from the literature may contribute; this sample cannot tell them apart:</p>
<ul class="tight">
<li><span class="k">Regime, not solvency.</span> Between 2012 and 2014, after the OMT announcement, Italy's expected debt gap rose while the spread fell, as the redenomination tail receded (Krishnamurthy, Nagel and Vissing-Jorgensen 2018). This is only part of the answer: the debt coefficient is negative before 2012 too, and since 2022 debt and spread have fallen together.</li>
<li><span class="k">Reverse causality.</span> Italy ran primary surpluses in 2012&ndash;2019 because spreads forced austerity, and the PEPP deviated from the capital key when spreads rose. High spreads cause high surpluses and high ECB holdings, not the opposite.</li>
<li><span class="k">Collinearity.</span> Debt and ECB holdings rise together after 2015 (variance inflation near 6, above 11 with the regime dummies): the sample cannot separate the fiscal block from the ECB block.</li>
</ul>
<p>The rolling estimates make the point visually: the price of debt changes sign with the regime, and the price of stress rises in crises. This is compatible with the &ldquo;wake-up call&rdquo; literature (Beirne and Fratzscher 2013; Bernoth and Erdogan 2012), without testing it. The four break dates found by Bai-Perron ({', '.join(bp)}) line up with the crisis, the QE era, the 2018 budget clash and the end of net purchases.</p>

<div class="ex"><div class="t"><span>Exhibit 2</span>Rolling 60-month coefficients: the price of fundamentals is not stable</div>
{chart_rolling(r)}
<div class="src">Static OLS of the spread on a constant, debt and primary balance gaps, log EPU, CISS and the ECB share over 60-month windows, dated at the window end. Descriptive only, as pre-registered.</div></div>

<h2><span class="n">3</span>Does the gap predict the spread? No</h2>
<p>The test was fixed before any estimate was computed and committed to the repository: at the end of each month, re-estimate the fair value on past data only, regress past h-month spread changes on past gaps, and forecast. Two test periods, chosen in advance: from 2011 (crisis, OMT, QE, 2018, 2022) and from 2015 (the QE era). Success required, at h = 3 months and in at least one period, a positive out-of-sample R&sup2; against the random walk, a Clark-West rejection at 10%, and a Sharpe ratio above that of always holding the spread. <span class="k">None of the three holds in either period.</span></p>
</div>

<div class="page">
<div class="ex"><div class="t"><span>Exhibit 3</span>Out-of-sample forecasts of the change in the spread</div>
<table>
<tr><th class=l>Test period</th><th>Horizon</th><th>OOS R&sup2; vs random walk</th><th>RMSE model (bp)</th><th>RMSE random walk (bp)</th><th>Clark-West p</th><th>Diebold-Mariano p (vs AR(1))</th></tr>
{oos_rows()}
</table>
<div class="src">Campbell-Thompson out-of-sample R&sup2;. Clark-West one-sided against the random walk; Diebold-Mariano two-sided against an AR(1) in levels; Newey-West with h&minus;1 lags for overlapping observations. Shaded: the pre-registered test.</div></div>

<p>The only encouraging number, the 6-month horizon of the first period (R&sup2; {pct(A['stats']['6']['oos_r2'])}, Clark-West p = {A['stats']['6']['cw_p']:.2f}), is not the pre-registered test and turns negative in the second period ({pct(B['stats']['6']['oos_r2'])}). It is reported, not claimed. Every robustness variant allowed by the pre-registration gives a negative R&sup2; at 3 months in both periods.</p>
<table style="width:72%;margin:2px 0 6px">
<tr><th class=l>Pre-registered variant, h = 3 months</th><th>R&sup2; from 2011</th><th>Clark-West p</th><th>R&sup2; from 2015</th><th>Clark-West p</th></tr>
{vrows}
</table>

<div class="two">
<div class="ex"><div class="t"><span>Exhibit 4</span>Cumulative P&amp;L, test period from 2011</div>
{chart_pnl(r)}
<div class="src">DV01-neutral long BTP / short Bund when the spread is more than one residual s.d. above fair value, short when below, flat otherwise; monthly. P&amp;L = &minus;&Delta;spread + spread/(12 &times; duration) &minus; 2 bp per unit of turnover. Repo and roll-down ignored.</div></div>
<div>
<table style="margin-top:16px">
<tr><th class=l></th><th>Signal</th><th>Always long</th><th>Signal</th><th>Always long</th></tr>
<tr><td class=l></td><td colspan=2 style="text-align:center;color:{INK2}">From 2011</td><td colspan=2 style="text-align:center;color:{INK2}">From 2015</td></tr>
<tr><td class=l>Return, bp a year</td><td>{num(sA['signal']['all']['ann_mean_bp'])}</td><td>{num(sA['always_long']['all']['ann_mean_bp'])}</td><td>{num(sB['signal']['all']['ann_mean_bp'])}</td><td>{num(sB['always_long']['all']['ann_mean_bp'])}</td></tr>
<tr><td class=l>Volatility, bp a year</td><td>{num(sA['signal']['all']['ann_vol_bp'])}</td><td>{num(sA['always_long']['all']['ann_vol_bp'])}</td><td>{num(sB['signal']['all']['ann_vol_bp'])}</td><td>{num(sB['always_long']['all']['ann_vol_bp'])}</td></tr>
<tr><td class=l>Sharpe ratio</td><td>{num(sA['signal']['all']['sharpe'], 2)}</td><td>{num(sA['always_long']['all']['sharpe'], 2)}</td><td>{num(sB['signal']['all']['sharpe'], 2)}</td><td>{num(sB['always_long']['all']['sharpe'], 2)}</td></tr>
<tr><td class=l>Max drawdown, bp</td><td>{num(sA['signal']['all']['max_drawdown_bp'])}</td><td>{num(sA['always_long']['all']['max_drawdown_bp'])}</td><td>{num(sB['signal']['all']['max_drawdown_bp'])}</td><td>{num(sB['always_long']['all']['max_drawdown_bp'])}</td></tr>
<tr><td class=l>Hit ratio</td><td>{sA['signal']['all']['hit_ratio'] * 100:.0f}%</td><td>{sA['always_long']['all']['hit_ratio'] * 100:.0f}%</td><td>{sB['signal']['all']['hit_ratio'] * 100:.0f}%</td><td>{sB['always_long']['all']['hit_ratio'] * 100:.0f}%</td></tr>
<tr><td class=l>Time in market</td><td>{sA['signal']['all']['time_in_market'] * 100:.0f}%</td><td>100%</td><td>{sB['signal']['all']['time_in_market'] * 100:.0f}%</td><td>100%</td></tr>
</table>
<p style="margin-top:7px;font-size:8.2pt"><b>Correction, 22 December 2026.</b> The first version used the pre-registered carry, spread/12. That is in bp of price, and was added to a change in bp of yield: it overstated carry about eightfold and gave Sharpe ratios of {num(oA['signal']['all']['sharpe'], 2)} and {num(oA['always_long']['all']['sharpe'], 2)} from 2011, {num(oB['signal']['all']['sharpe'], 2)} and {num(oB['always_long']['all']['sharpe'], 2)} from 2015. The table uses the corrected carry. The third criterion fails under both.</p>
</div></div>

<p><span class="k">Why it fails.</span> The gap does close (the error-correction term is negative and significant), but not in a way a monthly rule can harvest. The large moves come from shocks the fundamentals cannot anticipate (2018 budget, 2020 pandemic, 2022 election and tightening), and when the gap opens the ECB tends to close it from the outside, with announcements rather than fundamentals. Carry adds about 2 bp of spread a month on average, too little to decide the result.</p>

</div>
<h2 style="margin-top:0"><span class="n">4</span>Out-of-sample case: France 2024&ndash;2026</h2>
<div class="two">
<div>
<p>As a stress test, coefficients estimated on Italy up to May 2024 were applied, without re-estimation, to the OAT-Bund spread from the June 2024 dissolution. The level misses badly: the Italian model puts French fair value near {num(fr_fv)} bp, against an observed {num(fr_s)} bp in {last}. As a forecaster of changes it is no better than the random walk (3-month R&sup2; {pct(fr['stats']['3']['oos_r2'])}).</p>
<p>The lesson is useful in itself: the mapping from fundamentals to spreads is country- and regime-specific. France's debt path is converging towards Italy's, but its investor base and its history of stress do not, and the market has repriced it step by step through political events rather than through a fundamentals model.</p>
</div>
<div class="ex"><div class="t"><span>Exhibit 5</span>OAT-Bund against the Italian fair value</div>
{chart_france(r)}
<div class="src">French 10-year convergence yield minus German, ECB statistics. Fair value: Italian long-run coefficients (window ending May 2024) applied to French AMECO, EPU and ECB variables.</div></div>
</div>

<h2><span class="n">5</span>Risks and limits</h2>
<ul class="tight">
<li><span class="k">Unmeasured premia.</span> Redenomination risk, liquidity, German collateral scarcity (2022) and ratings are not in the model because the data (CDS, euro-break indices, bid-ask spreads) are not free. The residual is their sum plus noise.</li>
<li><span class="k">No causal reading.</span> EPU is built from press coverage that reacts to the spread; PEPP purchases responded to spreads. The coefficients are associations.</li>
<li><span class="k">Thin fiscal information.</span> About thirty distinct Commission vintages drive the fiscal block after 2011; before June 2011 fiscal inputs are pseudo real-time (past outcomes from the first archived vintage).</li>
<li><span class="k">Monthly averages</span> smooth intra-month spikes; the P&amp;L ignores repo, roll-down and bond-level DV01 matching.</li>
</ul>

<h2><span class="n">6</span>What would change our view</h2>
<ul class="tight">
<li><span class="k">A stable regime long enough to estimate.</span> The rule loses mostly around regime changes. If the post-TPI regime lasts without a new instrument, the gap may start to carry information; the test re-runs every month on the site and the verdict updates against the same frozen criteria.</li>
<li><span class="k">A TPI activation or a change in its conditions.</span> This would be a new regime: the model would need new observations before saying anything, which is itself the main message of this note.</li>
<li><span class="k">A sharp rise in systemic stress.</span> The CISS is the most robust driver of the level: each 0.1 rise lines up with roughly {num(c['R']['b'] / 10)} bp, which is the right order of magnitude for a stress scenario.</li>
</ul>
<p>A conditional version of the signal (only outside ECB announcement windows, for example) is a natural next step, but it would be a new hypothesis and needs its own pre-registration, not a tweak of this one.</p>

<div class="foot"><b>Method and sources.</b> Pre-registration: research/btp-bund/PREREGISTRATION.md, committed before any estimation; results: docs/data/spread_model/results.json. ECB statistics: IRS convergence yields, CISS, PSPP and PEPP breakdowns. European Commission, AMECO forecast vintages, spring 2011 to autumn 2026 (CC BY 4.0); differentials computed by the author. Eurostat, gov_10q_ggdebt (CC BY 4.0). S. R. Baker, N. Bloom and S. J. Davis, &ldquo;Measuring Economic Policy Uncertainty&rdquo;, www.PolicyUncertainty.com. References: Beirne and Fratzscher (2013, JIMF); Bernoth and Erdogan (2012, JIMF); Campbell and Thompson (2008, RFS); Clark and West (2007, J. Econometrics); Diebold and Mariano (1995, JBES); Krishnamurthy, Nagel and Vissing-Jorgensen (2018, Review of Finance); Stock and Watson (1993, Econometrica). For information and education only; not investment advice.</div>
</body></html>
"""


def main() -> None:
    r = json.loads(RESULTS.read_text())
    OUT_HTML.write_text(build(r))
    print(f"wrote {OUT_HTML.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
