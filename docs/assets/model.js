/* Spread model page: fair value of the BTP-Bund spread and the pre-registered backtest.
   Reads docs/data/spread_model/results.json. Plain SVG, no library. Every number comes from the file. */
(function () {
  "use strict";

  const $ = (s, el = document) => el.querySelector(s);
  const $$ = (s, el = document) => [...el.querySelectorAll(s)];
  const css = (n) => getComputedStyle(document.documentElement).getPropertyValue(n).trim();
  const esc = (s) => String(s).replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" })[c]);
  const fmtMonth = (m) => new Date(m + "-15T12:00:00Z").toLocaleDateString("en-GB", { month: "short", year: "numeric", timeZone: "UTC" });
  const ts = (m) => new Date(m + "-15T00:00:00Z").getTime();
  const f = (v, d = 2) => (v == null || !isFinite(v) ? "n/a" : (+v < 0 ? "−" : "") + Math.abs(v).toFixed(d));
  const sgn = (v, d = 2) => (v == null || !isFinite(v) ? "n/a" : (v > 0 ? "+" : v < 0 ? "−" : "") + Math.abs(v).toFixed(d));
  const pct = (v, d = 0) => (v == null || !isFinite(v) ? "n/a" : (100 * v).toFixed(d) + "%");
  const niceStep = (span, target) => { const raw = span / target, p = Math.pow(10, Math.floor(Math.log10(raw || 1))); return [1, 2, 2.5, 5, 10].map((m) => m * p).find((s) => s >= raw); };
  const fit = (el, ratio, min, max) => { const w = Math.max(320, el.clientWidth || 900); return [w, Math.round(Math.min(max, Math.max(min, w * ratio)))]; };
  const NAMES = { D: "Debt differential (pp of GDP)", B: "Primary balance differential (pp)", EPU: "log EPU Italy (t−1)", R: "CISS euro area",
    QE: "Eurosystem share of debt (%)", SMP: "SMP period", OMT: "OMT regime", TPI: "TPI regime", RxD: "CISS × debt", const: "Constant" };
  const SIGN = { D: "+", B: "−", EPU: "+", R: "+", QE: "−" };
  const VARIANTS = { overall_balance: "Overall balance instead of primary", us_ciss: "US CISS instead of euro area", interaction: "CISS × debt interaction added",
    rolling_120: "Rolling 120-month window", revised_fiscal: "Revised fiscal data (latest vintage)" };

  let R = null;
  const state = { split: "A", roll: "D" };

  const S0 = (series) => series.filter((s) => s.pts.length).length;
  // Direct labels at the right end of each series, nudged apart so they never overlap.
  function endLabels(items, top, bottom) {
    const gap = 13, L = items.filter((d) => isFinite(d.y)).sort((a, b) => a.y - b.y);
    L.forEach((d, i) => { d.ly = Math.max(d.y, top + 4, i ? L[i - 1].ly + gap : -Infinity); });
    for (let i = L.length - 1; i >= 0; i--) { const lim = i === L.length - 1 ? bottom : L[i + 1].ly - gap; if (L[i].ly > lim) L[i].ly = lim; }
    return L.map((d) => `<text class="end-label" x="${d.x + 6}" y="${(d.ly + 4).toFixed(1)}" fill="${d.col}">${esc(d.text)}</text>`).join("");
  }

  /* Line chart with optional band, zero line and hover. series: [{label, color, pts:[[month, v]], width, dash}] */
  function chart(box, { series, band, label, fmtV = (v) => f(v, 0) + " bp", ratio = 0.4, from, to, fmtY }) {
    const [W, H] = fit(box, ratio, 240, 400);
    const M = { l: 50, r: S0(series) > 1 ? 80 : 14, t: 14, b: 30 };
    const S = series.filter((s) => s.pts.length);
    if (!S.length) { box.innerHTML = '<p class="loading">No data.</p>'; return; }
    const all = [...new Set(S.flatMap((s) => s.pts.map((p) => p[0])))].sort();
    from = from || all[0]; to = to || all[all.length - 1];
    const t0 = ts(from), t1 = ts(to);
    const x = (m) => M.l + (W - M.l - M.r) * (ts(m) - t0) / (t1 - t0 || 1);
    let lo = Infinity, hi = -Infinity;
    S.forEach((s) => s.pts.forEach(([, v]) => { if (v < lo) lo = v; if (v > hi) hi = v; }));
    (band || []).forEach(([, a, b]) => { lo = Math.min(lo, a); hi = Math.max(hi, b); });
    const pad = (hi - lo) * 0.06 || 1; lo -= pad; hi += pad;
    const y = (v) => M.t + (H - M.t - M.b) * (1 - (v - lo) / (hi - lo));
    const step = niceStep(hi - lo, 5);
    let g = '<g class="grid">', ax = '<g class="axis">';
    for (let v = Math.ceil(lo / step) * step; v <= hi + 1e-9; v += step) {
      g += `<line x1="${M.l}" x2="${W - M.r}" y1="${y(v)}" y2="${y(v)}"/>`;
      ax += `<text x="${M.l - 8}" y="${y(v) + 4}" text-anchor="end">${fmtY ? fmtY(v) : +v.toFixed(2)}</text>`;
    }
    const y0 = +from.slice(0, 4), y1 = +to.slice(0, 4), every = Math.max(1, Math.ceil((y1 - y0) / (W < 600 ? 4 : 10)));
    for (let yr = y0 + 1; yr <= y1; yr++) {
      if ((yr - y0) % every) continue;
      const m = `${yr}-01`;
      g += `<line x1="${x(m)}" x2="${x(m)}" y1="${M.t}" y2="${H - M.b}"/>`;
      ax += `<text x="${x(m)}" y="${H - 9}" text-anchor="middle">${yr}</text>`;
    }
    g += "</g>"; ax += "</g>";
    let bandPath = "";
    if (band && band.length) {
      const up = band.map(([m, , b]) => `${x(m).toFixed(1)},${y(b).toFixed(1)}`);
      const dn = band.map(([m, a]) => `${x(m).toFixed(1)},${y(a).toFixed(1)}`).reverse();
      bandPath = `<path d="M${up.join("L")}L${dn.join("L")}Z" fill="var(--accent-soft)" stroke="none"/>`;
    }
    let paths = "";
    S.forEach((s) => {
      let d = "", prev = null;
      s.pts.forEach(([m, v]) => { const gap = prev && ts(m) - ts(prev) > 45 * 864e5; d += (d && !gap ? "L" : "M") + x(m).toFixed(1) + "," + y(v).toFixed(1); prev = m; });
      paths += `<path class="line" stroke="${s.color}" stroke-width="${s.width || 1.8}" ${s.dash ? `stroke-dasharray="${s.dash}"` : ""} d="${d}"/>`;
    });
    const zero = lo < 0 && hi > 0 ? `<line class="zero" x1="${M.l}" x2="${W - M.r}" y1="${y(0)}" y2="${y(0)}"/>` : "";
    const labels = S.length > 1 ? endLabels(S.map((s) => { const p = [...s.pts].reverse().find((q) => q[1] != null); return p ? { x: x(p[0]), y: y(p[1]), text: s.short || s.label, col: s.color } : { y: NaN }; }), M.t, H - M.b) : "";
    box.innerHTML = `<svg viewBox="0 0 ${W} ${H}" role="img" aria-label="${esc(label)}">${bandPath}${g}${zero}${ax}${paths}${labels}
      <line class="cross" y1="${M.t}" y2="${H - M.b}" x1="${M.l}" x2="${M.l}" visibility="hidden"/><g class="dots"></g>
      <rect class="hit" x="${M.l}" y="${M.t}" width="${W - M.l - M.r}" height="${H - M.b - M.t}"/></svg><div class="tip"></div>`;
    const svg = $("svg", box), tip = $(".tip", box), cross = $(".cross", box), dots = $(".dots", box);
    svg.addEventListener("pointermove", (ev) => {
      const r = svg.getBoundingClientRect(), px = (ev.clientX - r.left) * W / r.width;
      const tt = t0 + (px - M.l) / (W - M.l - M.r) * (t1 - t0);
      const iso = new Date(tt).toISOString().slice(0, 7);
      let best = all[0]; for (const m of all) if (m <= iso) best = m;
      cross.setAttribute("x1", x(best)); cross.setAttribute("x2", x(best)); cross.setAttribute("visibility", "visible");
      let rows = "", dd = "";
      S.forEach((s) => {
        const p = s.pts.find((q) => q[0] === best); if (!p) return;
        dd += `<circle class="pt" r="3.5" fill="${s.color}" cx="${x(p[0])}" cy="${y(p[1])}"/>`;
        rows += `<div class="r"><span><i style="--c:${s.color}"></i>${esc(s.label)}</span><b>${fmtV(p[1])}</b></div>`;
      });
      dots.innerHTML = dd;
      tip.innerHTML = `<div class="t">${fmtMonth(best)}</div>${rows}`;
      tip.classList.add("on");
      const bx = box.getBoundingClientRect(), tx = ev.clientX - bx.left;
      tip.style.left = (tx > bx.width / 2 ? tx - tip.offsetWidth - 14 : tx + 14) + "px";
      tip.style.top = Math.max(ev.clientY - bx.top - tip.offsetHeight / 2, 0) + "px";
    });
    svg.addEventListener("pointerleave", () => { tip.classList.remove("on"); dots.innerHTML = ""; cross.setAttribute("visibility", "hidden"); });
  }
  const legend = (el, items) => { el.innerHTML = items.map((s) => `<span><i style="--c:${s.color}${s.thick ? ";border-top-width:8px" : ""}"></i>${esc(s.label)}</span>`).join(""); };
  const zip = (months, vals) => months.map((m, i) => [m, vals[i]]).filter((p) => p[1] != null);

  function header() {
    const v = R.verdict, h = R.headline;
    const p = R.panel.months, last = p[p.length - 1];
    const gen = new Date(R.generated_at);
    $("#asof").innerHTML = `Spread data to <b>${fmtMonth(last)}</b>, fiscal vintages ${esc(R.vintages[0])} to ${esc(R.vintages[R.vintages.length - 1])}. Model run ${gen.toISOString().slice(0, 10)}.`;
    $("#verdict").innerHTML = `<div class="verdict ${v.predictive_value ? "yes" : "null"}"><b>${esc(v.label)}</b><p>Pre-registered test, 3-month horizon, two test periods. ${
      Object.entries(v.per_split).map(([k, c]) => `Split ${k}: ${c.all_met ? "all three criteria met" : [c.oos_r2_positive ? null : "R² not positive", c.clark_west_10pct ? null : "Clark-West not significant", c.sharpe_beats_carry ? null : "Sharpe below always long"].filter(Boolean).join(", ")}`).join(". ")}.</p></div>`;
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
      { label: "BTP-Bund spread", short: "BTP-Bund", color: css("--it"), pts: zip(P.months, P.s), width: 2 },
      { label: "Fair value, full sample (descriptive)", short: "FV full", color: css("--text-3"), pts: zip(P.months, fs.fair_value), width: 1.4, dash: "4 4" },
      { label: "Fair value, real time", short: "FV live", color: css("--accent"), pts: zip(p.months, p.fair_value), width: 1.8 },
    ];
    const from = P.months.find((m, i) => P.s[i] != null);
    series.forEach((se) => { se.pts = se.pts.filter((q) => q[0] >= from); });
    chart($("#fv-chart"), { series, band, label: "BTP-Bund spread and fair value", from });
    legend($("#fv-legend"), [...series, { label: "±1 residual s.d. (trading threshold)", color: "var(--accent-soft)", thick: true }]);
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
      { label: "Fair-value signal", short: "Signal", color: css("--accent"), pts: zip(st.signal.months, st.signal.cum_pnl) },
      { label: "Always long", short: "Always long", color: css("--text-3"), pts: zip(st.always_long.months, st.always_long.cum_pnl) },
    ];
    chart($("#pnl-chart"), { series, label: "Cumulative P&L", ratio: 0.6 });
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
    rows.push(`<tr><td class="l">Bai-Perron breaks (BIC)</td><td colspan="2" class="l">${bp.breaks.length ? bp.breaks.map(fmtMonth).join(", ") : "none"}</td></tr>`);
    $("#diag-table").innerHTML = `<table class="data"><thead><tr><th class="l">Series or test</th><th>ADF (p)</th><th>KPSS (p)</th></tr></thead><tbody>${rows.join("")}</tbody></table>`;
  }

  function blocksChart() {
    const P = R.panel, b = R.full_sample.blocks;
    const cols = { fiscal: "--ea_all", political: "--es", global_risk: "--c4", ecb: "--accent" };
    const lab = { fiscal: "Fiscal", political: "Political (EPU)", global_risk: "Systemic stress (CISS)", ecb: "ECB" };
    const ok = P.months.map((m, i) => R.full_sample.fair_value[i] != null);
    const series = Object.keys(cols).map((k) => {
      const vals = b[k].map((v, i) => (ok[i] ? v : null)), xs = vals.filter((v) => v != null), mean = xs.reduce((a, c) => a + c, 0) / (xs.length || 1);
      return { label: lab[k], short: { fiscal: "Fiscal", political: "Political", global_risk: "Stress", ecb: "ECB" }[k], color: css(cols[k]), pts: zip(P.months, vals.map((v) => (v == null ? null : v - mean))) };
    });
    chart($("#blocks-chart"), { series, label: "Fair value by block", ratio: 0.36 });
    legend($("#blocks-legend"), series);
  }

  function rollChart() {
    const r = R.rolling_60, k = state.roll;
    chart($("#roll-chart"), { series: [{ label: NAMES[k], color: css("--accent"), pts: zip(r.months, r[k]) }], label: "Rolling coefficient", ratio: 0.32, fmtV: (v) => f(v, 2) });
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
      { label: "OAT-Bund spread", short: "OAT-Bund", color: css("--fr"), pts: zip(fr.months, fr.s).filter((p) => p[0] >= from), width: 2 },
      { label: "Fair value with Italian coefficients (frozen May 2024)", short: "FV (IT)", color: css("--text-3"), pts: zip(fr.months, fr.fair_value).filter((p) => p[0] >= from), dash: "4 4" },
    ];
    chart($("#fr-chart"), { series, label: "France with Italian coefficients", ratio: 0.34 });
    legend($("#fr-legend"), series);
    const s1 = fr.stats["1"], s3 = fr.stats["3"];
    $("#fr-foot").textContent = `Coefficients estimated on Italy with data to ${fmtMonth(fr.coef_from)}, never re-estimated, applied to French inputs (AMECO France, EPU France, Eurosystem share of French debt). The level is not comparable (the constant is Italy's); what matters is the gap's ability to forecast. From ${fmtMonth(fr.evaluation_start)}: out-of-sample R² ${s1 ? sgn(100 * s1.oos_r2, 1) + "%" : "n/a"} at 1 month (${s1 ? s1.n : 0} forecasts), ${s3 ? sgn(100 * s3.oos_r2, 1) + "%" : "n/a"} at 3 months (${s3 ? s3.n : 0}). Few observations: indicative only.`;
  }

  function seg(id, key, cb) {
    $$(`#${id} button`).forEach((b) => {
      b.setAttribute("aria-pressed", b.dataset.v === state[key]);
      b.addEventListener("click", () => { state[key] = b.dataset.v; $$(`#${id} button`).forEach((o) => o.setAttribute("aria-pressed", o === b)); cb(); });
    });
  }

  async function init() {
    R = await fetch("data/spread_model/results.json", { cache: "no-cache" }).then((r) => (r.ok ? r.json() : null)).catch(() => null);
    if (!R) { $("#asof").textContent = "The model has not run yet. Check back shortly."; $$(".chart").forEach((c) => { c.innerHTML = '<p class="loading">Not available yet.</p>'; }); return; }
    const charts = () => { fvChart(); pnlChart(); blocksChart(); rollChart(); franceChart(); };
    header(); statsTable(); strategyTable(); criteria(); coefTable(); diagTable(); robTable(); charts();
    seg("fv-split", "split", () => { fvChart(); pnlChart(); });
    seg("roll-var", "roll", rollChart);
    document.addEventListener("themechange", charts);
    let lastW = window.innerWidth, rz;
    window.addEventListener("resize", () => { if (window.innerWidth === lastW) return; lastW = window.innerWidth; clearTimeout(rz); rz = setTimeout(charts, 150); });
  }
  document.addEventListener("DOMContentLoaded", init);
})();
