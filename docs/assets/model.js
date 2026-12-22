/* Spread model page: fair value of the BTP-Bund spread and the pre-registered backtest.
   Reads docs/data/spread_model/results.json. Drawing helpers: plot.js. Every number comes from the file. */
(function () {
  "use strict";

  const { INK, MID, CTX, SIG, esc, mobile, T, fmtMonth, timeTicks, extent, plot, hover, reader, seg: tabs, width, onResize } = SR;
  const $ = (s) => document.querySelector(s);
  const f = (v, d = 2) => (v == null || !isFinite(v) ? "n/a" : (+v < 0 ? "−" : "") + Math.abs(v).toFixed(d));
  const sgn = (v, d = 2) => (v == null || !isFinite(v) ? "n/a" : (v > 0 ? "+" : v < 0 ? "−" : "") + Math.abs(v).toFixed(d));
  const pct = (v, d = 0) => (v == null || !isFinite(v) ? "n/a" : (100 * v).toFixed(d) + "%");
  const NAMES = { D: "Debt differential (pp of GDP)", B: "Primary balance differential (pp)", EPU: "log EPU Italy (t−1)", R: "CISS euro area",
    QE: "Eurosystem share of debt (%)", SMP: "SMP period", OMT: "OMT regime", TPI: "TPI regime", RxD: "CISS × debt", const: "Constant" };
  const SIGN = { D: "+", B: "−", EPU: "+", R: "+", QE: "−" };
  const VARIANTS = { overall_balance: "Overall balance instead of primary", us_ciss: "US CISS instead of euro area", interaction: "CISS × debt interaction added",
    rolling_120: "Rolling 120-month window", revised_fiscal: "Revised fiscal data (latest vintage)" };

  const BAND = "#dfe2e6";

  let R = null;
  const state = { split: "A", roll: "D" };

  /* Line chart: every series named with its latest value on the scale. series: [{label, short, color, pts:[[month, v]], width, dash}],
     band: [[month, low, high]] drawn under the lines. */
  function chart(box, { series, band = [], label, h = 330, d = 0, unit = " bp" }) {
    const L = series.filter((s) => s.pts.length).map((s) => ({ label: s.label, short: s.short || "", col: s.color, sw: s.width || 1.8, dash: s.dash || "", pts: s.pts.map(([m, v]) => [T(m), v]) }));
    if (!L.length) { box.innerHTML = '<p class="loading">No data.</p>'; return; }
    const w = width(box), r = Math.max(56, 40 + 7 * Math.max(...L.map((s) => s.short.length))), x0 = Math.min(...L.map((s) => s.pts[0][0])), x1 = Math.max(...L.map((s) => s.pts[s.pts.length - 1][0]));
    const B = band.map(([m, a, b]) => [T(m), a, b]), lines = L.map((s) => ({ ...s, tag: `${f(s.pts[s.pts.length - 1][1], d)} ${s.short}`.trim(), fill: s.col === SIG }));
    const edge = (X, Y, rows, k) => rows.map((b) => `${X(b[0]).toFixed(1)},${Y(b[k]).toFixed(1)}`).join("L");
    const p = plot({ w, h: mobile() ? Math.min(h, 250) : h, x0, x1, y: extent([...L.map((s) => s.pts), B.map((b) => [b[0], b[1]]), B.map((b) => [b[0], b[2]])], 0.05), xt: timeTicks(x0, x1, w - r), r, gap: 45, lines, label,
      under: (X, Y) => (B.length ? `<path d="M${edge(X, Y, B, 2)}L${edge(X, Y, B.slice().reverse(), 1)}Z" fill="${BAND}"/>` : "") });
    box.innerHTML = p.svg;
    hover(box, p, reader(L, (v) => f(v, d) + unit, fmtMonth, { maxLag: 5 }));
  }
  const legend = (el, items) => { el.innerHTML = items.map((s) => `<span><i ${s.dash ? 'class="dash"' : ""} style="--c:${s.color}${s.thick ? ";border-top-width:10px" : ""}"></i>${esc(s.label)}</span>`).join(""); };
  const zip = (months, vals) => months.map((m, i) => [m, vals[i]]).filter((p) => p[1] != null);

  function header() {
    const v = R.verdict, h = R.headline;
    const p = R.panel.months, last = p[p.length - 1];
    const gen = new Date(R.generated_at);
    $("#asof").innerHTML = `Spread data to <b>${fmtMonth(last)}</b>, fiscal vintages ${esc(R.vintages[0])} to ${esc(R.vintages[R.vintages.length - 1])}. Model run ${gen.toISOString().slice(0, 10)}.`;
    $("#verdict").innerHTML = `<p class="verdict"><b>${esc(v.label)}.</b> Pre-registered test, 3-month horizon, two test periods. ${
      Object.entries(v.per_split).map(([k, c]) => `Split ${k}: ${c.all_met ? "all three criteria met" : [c.oos_r2_positive ? null : "R² not positive", c.clark_west_10pct ? null : "Clark-West not significant", c.sharpe_beats_carry ? null : "Sharpe below always long"].filter(Boolean).join(", ")}`).join(". ")}.</p>`;
    const tiles = [];
    for (const k of ["A", "B"]) {
      const s = h[k].stats["3"], st = h[k].strategy;
      tiles.push(`<div class="tile"><div class="lbl">Out-of-sample R², split ${k}</div><div class="val">${sgn(100 * s.oos_r2, 1)}<small>%</small></div><div class="note">h = 3 months, vs random walk, ${s.n} forecasts from ${fmtMonth(h[k].origin)}</div></div>`);
      tiles.push(`<div class="tile"><div class="lbl">Sharpe, split ${k}</div><div class="val">${f(st.signal.all.sharpe)}</div><div class="note">signal, against ${f(st.always_long.all.sharpe)} for always long</div></div>`);
    }
    const g = h.A.path, n = g.months.length - 1;
    tiles.push(`<div class="tile"><div class="lbl">Gap to fitted value</div><div class="val">${sgn(g.gap[n], 0)}<small>bp</small></div><div class="note">${fmtMonth(g.months[n])}: spread ${f(g.s[n], 0)} bp, fitted ${f(g.fair_value[n], 0)} bp. No forecasting value, see the test</div></div>`);
    $("#tiles").innerHTML = tiles.join("");
    const pr = R.preregistration; if (pr && pr.url) $("#prereg-link").href = pr.url;
  }

  function fvChart() {
    const p = R.headline[state.split].path, fs = R.full_sample, P = R.panel;
    const band = p.months.map((m, i) => [m, p.fair_value[i] - p.k[i], p.fair_value[i] + p.k[i]]).filter((b) => isFinite(b[1]));
    const series = [
      { label: "BTP-Bund spread", short: "BTP-Bund", color: SIG, pts: zip(P.months, P.s), width: 2 },
      { label: "Fair value, full sample (descriptive)", short: "Full sample", color: MID, pts: zip(P.months, fs.fair_value), width: 1.4, dash: "4 3" },
      { label: "Fair value, real time", short: "Real time", color: INK, pts: zip(p.months, p.fair_value), width: 1.8 },
    ];
    const from = P.months.find((m, i) => P.s[i] != null);
    series.forEach((se) => { se.pts = se.pts.filter((q) => q[0] >= from); });
    chart($("#fv-chart"), { series, band, label: "BTP-Bund spread and fair value" });
    legend($("#fv-legend"), [...series, { label: "±1 residual s.d. (trading threshold)", color: BAND, thick: true }]);
  }

  function statsTable() {
    const rows = [];
    for (const k of ["A", "B"]) for (const hz of ["1", "3", "6"]) {
      const s = R.headline[k].stats[hz];
      const star = hz === "3" ? " <b>(test)</b>" : "";
      rows.push(`<tr><td>Split ${k}, from ${fmtMonth(R.headline[k].origin)}</td><td>${hz}m${star}</td><td>${s.n}</td><td>${sgn(100 * s.oos_r2, 1)}%</td><td>${f(s.cw_stat)} (${f(s.cw_p, 3)})</td><td>${f(s.dm_stat)} (${f(s.dm_p, 3)})</td><td>${f(s.rmse_model, 1)} / ${f(s.rmse_rw, 1)} / ${f(s.rmse_ar1, 1)}</td><td>${f(s.beta_last, 3)}</td></tr>`);
    }
    $("#bt-table").innerHTML = `<table class="data"><thead><tr><th>Test period</th><th>Horizon</th><th>Forecasts</th><th>OOS R² vs RW</th><th>Clark-West (p)</th><th>DM vs AR(1) (p)</th><th>RMSE model / RW / AR(1), bp</th><th>Latest β</th></tr></thead><tbody>${rows.join("")}</tbody></table>`;
  }

  function strategyTable() {
    const rows = [];
    for (const k of ["A", "B"]) for (const [name, lab] of [["signal", "Fair-value signal"], ["always_long", "Always long"]]) {
      const s = R.headline[k].strategy[name], old = R.headline[k].strategy_registered[name];
      const line = (x, tag, reg) => (x ? `<tr><td>Split ${k}${tag}</td><td class="l">${lab}</td><td>${sgn(x.ann_mean_bp, 0)}</td><td>${f(x.ann_vol_bp, 0)}</td><td>${f(x.sharpe)}</td><td>${f(x.max_drawdown_bp, 0)}</td><td>${pct(x.hit_ratio)}</td><td>${pct(x.time_in_market)}</td><td class="muted">${f(reg.sharpe)}</td></tr>` : "");
      rows.push(line(s.all, "", old.all));
      if (k === "A") rows.push(line(s.ex_2011_2012, ", ex 2011-12", old.ex_2011_2012));
    }
    $("#st-table").innerHTML = `<table class="data"><thead><tr><th>Period</th><th class="l">Rule</th><th>bp/yr</th><th>Vol bp/yr</th><th>Sharpe</th><th>Max DD bp</th><th>Hit</th><th>In market</th><th>Sharpe as registered</th></tr></thead><tbody>${rows.join("")}</tbody></table>`;
  }

  function pnlChart() {
    const st = R.headline[state.split].strategy;
    const series = [
      { label: "Fair-value signal", short: "Signal", color: SIG, pts: zip(st.signal.months, st.signal.cum_pnl) },
      { label: "Always long", short: "Always long", color: INK, pts: zip(st.always_long.months, st.always_long.cum_pnl) },
    ];
    chart($("#pnl-chart"), { series, label: "Cumulative P&L", h: 300 });
    legend($("#pnl-legend"), series);
  }

  function criteria() {
    const yes = (b) => (b ? '<span class="ok">yes</span>' : '<span class="ko">no</span>');
    const rows = Object.entries(R.verdict.per_split).map(([k, c]) => {
      const s = R.headline[k].stats["3"], st = R.headline[k].strategy;
      return `<tr><td>Split ${k}</td><td>${yes(c.oos_r2_positive)} (${sgn(100 * s.oos_r2, 1)}%)</td><td>${yes(c.clark_west_10pct)} (p = ${f(s.cw_p, 3)})</td><td>${yes(c.sharpe_beats_carry)} (${f(st.signal.all.sharpe)} vs ${f(st.always_long.all.sharpe)}; as registered ${f(R.headline[k].strategy_registered.signal.all.sharpe)} vs ${f(R.headline[k].strategy_registered.always_long.all.sharpe)})</td><td>${yes(c.all_met)}</td></tr>`;
    });
    $("#criteria").innerHTML = `<table class="data"><thead><tr><th>Test period</th><th>OOS R² &gt; 0</th><th>Clark-West p &lt; 0.10</th><th>Sharpe &gt; always long</th><th>All met</th></tr></thead><tbody>${rows.join("")}</tbody></table>`;
  }

  function coefTable() {
    const fs = R.full_sample;
    const rows = Object.entries(fs.coef).filter(([k]) => k !== "const").map(([k, c]) => {
      const lo = c.se != null ? c.b - 1.96 * c.se : null, hi = c.se != null ? c.b + 1.96 * c.se : null;
      const exp = SIGN[k] || "";
      const okSign = exp && c.se != null ? ((exp === "+" ? lo > 0 : hi < 0) ? '<span class="ok">as expected</span>' : (exp === "+" ? hi < 0 : lo > 0) ? '<span class="ko">opposite</span>' : '<span class="muted">not significant</span>') : "";
      return `<tr><td class="l">${esc(NAMES[k] || k)}</td><td>${exp}</td><td>${f(c.b)}</td><td>${f(c.se)}</td><td>[${f(lo)}, ${f(hi)}]</td><td>${okSign}</td></tr>`;
    });
    $("#coef-table").innerHTML = `<table class="data"><thead><tr><th class="l">Regressor</th><th>Expected</th><th>Coef. (bp per unit)</th><th>HAC s.e.</th><th>95% interval</th><th></th></tr></thead><tbody>${rows.join("")}</tbody></table>`;
    const vif = Object.entries(fs.vif || {}).map(([k, v]) => `${k} ${f(v, 1)}`).join(", ");
    $("#coef-foot").textContent = `${fs.n} months, ${fmtMonth(fs.sample[0])} to ${fmtMonth(fs.sample[1])}, R² ${f(fs.r2)} (in sample, inflated by persistence). Newey-West lag ${fs.hac_lags}. Variance inflation factors: ${vif}.`;
  }

  function diagTable() {
    const fs = R.full_sample, u = fs.unit_root, lab = { s: "Spread", D: "Debt diff.", B: "Primary bal. diff.", EPU: "log EPU", R: "CISS", QE: "ECB share" };
    const rows = Object.entries(u).map(([k, r]) => `<tr><td class="l">${lab[k] || k}</td><td>${f(r.adf_stat)} (${f(r.adf_p, 3)})</td><td>${f(r.kpss_stat)} (${f(r.kpss_p, 3)})</td></tr>`);
    const eg = fs.engle_granger, ecm = fs.ecm, bp = fs.bai_perron;
    rows.push(`<tr><td class="l">Engle-Granger on residual</td><td colspan="2">${f(eg.stat)} (p = ${f(eg.p, 3)})</td></tr>`);
    rows.push(`<tr><td class="l">Error correction speed a</td><td colspan="2">${f(ecm.a, 3)} (s.e. ${f(ecm.a_se, 3)})${ecm.half_life_months ? `, half-life ${f(ecm.half_life_months, 1)} months` : ""}</td></tr>`);
    rows.push(`<tr><td class="l">Bai-Perron breaks (BIC)</td><td colspan="2">${bp.breaks.length ? bp.breaks.map(fmtMonth).join(", ") : "none"}</td></tr>`);
    $("#diag-table").innerHTML = `<table class="data"><thead><tr><th class="l">Series or test</th><th>ADF (p)</th><th>KPSS (p)</th></tr></thead><tbody>${rows.join("")}</tbody></table>`;
  }

  function blocksChart() {
    const P = R.panel, b = R.full_sample.blocks;
    const cols = { fiscal: INK, political: CTX, global_risk: MID, ecb: SIG }, dash = { global_risk: "5 3" };
    const lab = { fiscal: "Fiscal", political: "Political (EPU)", global_risk: "Systemic stress (CISS)", ecb: "ECB" };
    const ok = P.months.map((m, i) => R.full_sample.fair_value[i] != null);
    const series = Object.keys(cols).map((k) => {
      const vals = b[k].map((v, i) => (ok[i] ? v : null)), xs = vals.filter((v) => v != null), mean = xs.reduce((a, c) => a + c, 0) / (xs.length || 1);
      return { label: lab[k], short: { fiscal: "Fiscal", political: "Political", global_risk: "Stress", ecb: "ECB" }[k], color: cols[k], dash: dash[k], pts: zip(P.months, vals.map((v) => (v == null ? null : v - mean))) };
    });
    chart($("#blocks-chart"), { series, label: "Fair value by block", h: 300 });
    legend($("#blocks-legend"), series);
  }

  function rollChart() {
    const r = R.rolling_60, k = state.roll;
    chart($("#roll-chart"), { series: [{ label: NAMES[k], color: SIG, pts: zip(r.months, r[k]) }], label: `Rolling coefficient: ${NAMES[k]}`, h: 260, d: 2, unit: "" });
  }

  function robTable() {
    const rows = [];
    const add = (name, res) => {
      for (const k of ["A", "B"]) {
        const s = res[k].stats["3"], st = res[k].strategy;
        rows.push(`<tr><td class="l">${esc(name)}</td><td>${k}</td><td>${sgn(100 * s.oos_r2, 1)}%</td><td>${f(s.cw_p, 3)}</td><td>${f(s.dm_stat)}</td><td>${f(st.signal.all.sharpe)} / ${f(st.always_long.all.sharpe)}</td></tr>`);
      }
    };
    add("Headline", R.headline);
    Object.entries(R.variants).forEach(([k, v]) => add(VARIANTS[k] || k, v));
    $("#rob-table").innerHTML = `<table class="data"><thead><tr><th class="l">Specification</th><th>Split</th><th>OOS R² (h=3)</th><th>Clark-West p</th><th>DM vs AR(1)</th><th>Sharpe signal / always long</th></tr></thead><tbody>${rows.join("")}</tbody></table>`
      + (R.exploratory_runs && R.exploratory_runs.length ? `<p class="chart-foot">Exploratory runs, not results: ${R.exploratory_runs.map(esc).join("; ")}.</p>` : "");
  }

  function franceChart() {
    const fr = R.france, from = "2019-01";
    const series = [
      { label: "OAT-Bund spread", short: "OAT-Bund", color: SIG, pts: zip(fr.months, fr.s).filter((p) => p[0] >= from), width: 2 },
      { label: "Fair value with Italian coefficients (frozen May 2024)", short: "Italian FV", color: MID, pts: zip(fr.months, fr.fair_value).filter((p) => p[0] >= from), dash: "4 3" },
    ];
    chart($("#fr-chart"), { series, label: "France with Italian coefficients", h: 280 });
    legend($("#fr-legend"), series);
    const s1 = fr.stats["1"], s3 = fr.stats["3"];
    $("#fr-foot").textContent = `Coefficients estimated on Italy with data to ${fmtMonth(fr.coef_from)}, never re-estimated, applied to French inputs (AMECO France, EPU France, Eurosystem share of French debt). The level is not comparable (the constant is Italy's); what matters is the gap's ability to forecast. From ${fmtMonth(fr.evaluation_start)}: out-of-sample R² ${s1 ? sgn(100 * s1.oos_r2, 1) + "%" : "n/a"} at 1 month (${s1 ? s1.n : 0} forecasts), ${s3 ? sgn(100 * s3.oos_r2, 1) + "%" : "n/a"} at 3 months (${s3 ? s3.n : 0}). Few observations: indicative only.`;
  }

  const seg = (id, key, cb) => tabs($("#" + id), null, state[key], (v) => { state[key] = v; cb(); });

  async function init() {
    R = await fetch("data/spread_model/results.json", { cache: "no-cache" }).then((r) => (r.ok ? r.json() : null)).catch(() => null);
    if (!R) { $("#asof").textContent = "The model has not run yet. Check back shortly."; document.querySelectorAll(".chart").forEach((c) => { c.innerHTML = '<p class="loading">Not available yet.</p>'; }); return; }
    const charts = () => { fvChart(); pnlChart(); blocksChart(); rollChart(); franceChart(); };
    header(); statsTable(); strategyTable(); criteria(); coefTable(); diagTable(); robTable(); charts();
    seg("fv-split", "split", () => { fvChart(); pnlChart(); });
    seg("roll-var", "roll", rollChart);
    onResize(charts);
  }
  document.addEventListener("DOMContentLoaded", init);
})();
