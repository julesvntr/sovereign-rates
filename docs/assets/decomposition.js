/* Decomposition page: real yields, breakevens and term premia.
   Reads docs/data/curves/us.json and docs/data/decomposition/*.json. Drawing helpers: plot.js. */
(function () {
  "use strict";

  const { INK, MID, CTX, SIG, esc, mobile, T, shift, fmtDate, num, sgn, timeTicks, placeMarks, extent, thin, plot, hover, reader, seg: tabs, get, width, onResize } = SR;
  const $ = (s) => document.querySelector(s);
  const fmtPct = (v, d = 2) => (v == null ? "n/a" : num(v, d) + "%");
  const fmtBp = (v) => (v == null ? "n/a" : sgn(v, Math.abs(v) < 10 ? 1 : 0) + " bp");

  // One role per colour on the whole page: red for the part under study, ink for the total or the second model, grey for the rest.
  const COL = { nominal: INK, fit: INK, kw: INK, real: SIG, tp: SIG, fwd: SIG, be: MID, rny: MID };
  const color = (k) => COL[k] || CTX;
  const EVENTS = [
    ["2013-05-22", "Taper tantrum"],
    ["2016-06-23", "Brexit referendum"],
    ["2020-03-15", "Fed cut to zero"],
    ["2022-03-16", "Fed first hike"],
    ["2022-09-23", "UK mini-budget, LDI"],
    ["2024-09-18", "Fed first cut"],
  ];

  let D = {}, S = null;

  async function load() {
    const files = { us: "data/curves/us.json", us_real: "data/decomposition/us_real.json", us_breakeven: "data/decomposition/us_breakeven.json",
      us_acm_tp: "data/decomposition/us_acm_tp.json", us_acm_rny: "data/decomposition/us_acm_rny.json", us_kw_tp: "data/decomposition/us_kw_tp.json",
      uk_nominal_zc: "data/decomposition/uk_nominal_zc.json", uk_real_zc: "data/decomposition/uk_real_zc.json",
      uk_implied_inflation: "data/decomposition/uk_implied_inflation.json",
      us_gsw_breakeven: "data/decomposition/us_gsw_breakeven.json", us_gsw_be5f5: "data/decomposition/us_gsw_be5f5.json" };
    const keys = Object.keys(files);
    const [s, ...cs] = await Promise.all([get("data/decomposition/summary.json"), ...keys.map((k) => get(files[k]))]);
    S = s;
    cs.forEach((c, i) => { if (c && c.dates && c.dates.length) D[keys[i]] = c; });
  }

  // [[date, value]] for one tenor of a file.
  function col(id, tenor) {
    const c = D[id]; if (!c) return [];
    const k = c.tenors.indexOf(tenor); if (k < 0) return [];
    const out = [];
    c.dates.forEach((d, i) => { const v = c.values[i][k]; if (v != null) out.push([d, v]); });
    return out;
  }
  // Combine two series on common dates with f(a, b).
  function combine(a, b, f) {
    const m = new Map(b);
    return a.filter(([d]) => m.has(d)).map(([d, v]) => [d, f(v, m.get(d))]);
  }
  const fwd5y5y = (id) => combine(col(id, "10Y"), col(id, "5Y"), (t, f) => 2 * t - f);

  /* ---------- Tiles ---------- */
  function tiles() {
    const el = $("#tiles");
    if (!S || !S.measures) { el.innerHTML = ""; $("#asof").textContent = "Data is being collected. Check back shortly."; return; }
    // The exact Fed Board 5y5y replaces the par approximation in the tiles when it is available.
    const hasFed = S.measures.some((m) => m.key === "us_be_5y5y_fed");
    el.innerHTML = S.measures.filter((m) => !(hasFed && m.key === "us_be_5y5y")).map((m) => `<div class="tile"><div class="lbl">${esc(m.label)}</div>
      <div class="val">${num(m.value)}<small>%</small></div>
      <div class="chg"><span>1m ${fmtBp(m.changes_bp["1m"])}</span><span>1y ${fmtBp(m.changes_bp["1y"])}</span></div>
      <div class="note">${esc(m.note)}. ${fmtDate(m.date)}</div></div>`).join("");
    const us = S.latest && S.latest.us_real, uk = S.latest && S.latest.uk_real_zc, acm = S.latest && S.latest.us_acm_tp;
    $("#asof").innerHTML = "Latest data: " + [us && `US TIPS <b>${fmtDate(us)}</b>`, uk && `UK gilts <b>${fmtDate(uk)}</b>`, acm && `ACM <b>${fmtDate(acm)}</b>`].filter(Boolean).join(", ") + ".";
  }

  /* ---------- Split bars ---------- */
  function splits() {
    const el = $("#splits");
    if (!S || !S.splits || !S.splits.length) { el.innerHTML = '<p class="loading">Not available yet.</p>'; return; }
    const cols = { us_10y_inflation: ["real", "be"], us_10y_acm: ["rny", "tp"] };
    const titles = { us_10y_inflation: "Inflation view: what the bond pays in real terms, and what compensates for inflation",
      us_10y_acm: "Rates view: the expected path of the policy rate, and the extra yield for holding duration (ACM model)" };
    el.innerHTML = S.splits.map((s) => {
      const parts = s.parts, total = s.total[1], cs = cols[s.key];
      const pos = parts.reduce((a, p) => a + Math.max(0, p[1]), 0) || 1;
      const segs = parts.map((p, i) => p[1] > 0 ? `<span class="seg-bar" style="width:${(100 * p[1] / pos).toFixed(2)}%;background:${color(cs[i])}"></span>` : "").join("");
      const neg = parts.filter((p) => p[1] < 0);
      return `<div class="card split"><h3>${esc(titles[s.key] || s.total[0])}</h3>
        <div class="split-total"><span>${esc(s.total[0])}</span><b>${fmtPct(total)}</b></div>
        <div class="bar-track">${segs}</div>
        <div class="split-parts">${parts.map((p, i) => `<div><i style="background:${color(cs[i])}"></i><span>${esc(p[0])}</span><b>${fmtPct(p[1])}</b></div>`).join("")}</div>
        ${neg.length ? `<p class="chart-foot">A negative component (${neg.map((p) => esc(p[0]).toLowerCase()).join(", ")}) is shown in the list but not in the bar.</p>` : ""}
        <p class="chart-foot">As of ${fmtDate(s.date)}.</p></div>`;
    }).join("");
    const g = S.tp_models_gap_10y;
    if (g) $("#tp-gap").innerHTML = `On ${fmtDate(g.date)} the two models put the 10-year term premium at <b>${fmtPct(g.acm)}</b> (ACM) and <b>${fmtPct(g.kw)}</b> (Kim-Wright), a gap of ${fmtBp(g.bp)}.`;
  }

  function checks() {
    const el = $("#checks");
    if (!el) return;
    if (!S || !S.checks || !S.checks.length) { el.innerHTML = '<p class="loading">Not available yet.</p>'; return; }
    el.innerHTML = `<table class="data"><thead><tr><th>Comparison</th><th>Days</th><th>Mean gap</th><th>Mean absolute gap</th><th>Since 2011</th><th>Largest gap</th><th>Latest</th></tr></thead><tbody>`
      + S.checks.map((c) => `<tr><td>${esc(c.label)}</td><td>${c.days.toLocaleString("en-GB")}</td><td>${fmtBp(c.mean_bp)}</td><td>${c.mean_abs_bp.toFixed(1)} bp</td><td>${c.mean_abs_bp_since_2011 == null ? "n/a" : c.mean_abs_bp_since_2011.toFixed(1) + " bp"}</td>
        <td>${fmtBp(c.max_abs_bp)} on ${fmtDate(c.max_abs_date)}</td><td>${fmtBp(c.latest_bp)} (${fmtDate(c.date)})</td></tr>`).join("")
      + `</tbody></table>`;
  }

  /* ---------- Line chart: every series named with its latest value on the scale ---------- */
  function lineChart(box, series, opts) {
    series = series.filter((s) => s.pts.length);
    if (!series.length) { box.innerHTML = '<p class="loading">No data for this selection yet.</p>'; return; }
    const w = width(box), r = 104, full = series.map((s) => ({ label: s.label, short: s.short, col: color(s.c), sw: s.w || 1.8, dash: s.dash ? "5 4" : "", pts: s.pts.map((p) => [T(p[0]), p[1]]) }));
    const x0 = Math.min(...full.map((s) => s.pts[0][0])), x1 = Math.max(...full.map((s) => s.pts[s.pts.length - 1][0])), step = Math.round((x1 - x0) / 1800);
    const lines = full.map((s) => ({ ...s, pts: thin(s.pts, step), tag: `${num(s.pts[s.pts.length - 1][1])} ${s.short}`, fill: s.col === SIG })), events = EVENTS.filter(([d]) => T(d) >= x0 && T(d) <= x1);
    const marks = placeMarks(events.map(([d, l]) => [T(d), mobile() ? "" : l]), x0, x1, w - r);
    const p = plot({ w, h: mobile() ? 250 : 330, x0, x1, y: extent(full.map((s) => s.pts), 0.06), xt: timeTicks(x0, x1, w - r), r, lines, marks, label: opts.title });
    box.innerHTML = p.svg;
    opts.legend.innerHTML = full.map((s) => `<span><i ${s.dash ? 'class="dash"' : ""} style="--c:${s.col}"></i>${esc(s.label)}</span>`).join("");
    hover(box, p, reader(full, (v) => fmtPct(v), fmtDate, { extra: (t) => { const e = events.find(([d]) => Math.abs(T(d) - t) <= 3); return e ? `<div class="x">${esc(e[1])}</div>` : ""; } }));
  }

  const cut = (pts, range, last) => {
    const from = { "1y": shift(last, -365), "3y": shift(last, -1096), "5y": shift(last, -1826), "2008": "2008-01-01", max: "0000" }[range] || "0000";
    return pts.filter((p) => p[0] >= from);
  };
  const lastOf = (...ids) => ids.map((i) => D[i] && D[i].dates[D[i].dates.length - 1]).filter(Boolean).sort().pop();

  /* ---------- US inflation chart ---------- */
  const st = { usT: "10Y", usR: "max", tpM: "split", tpT: "10Y", tpR: "max", ukT: "10Y", ukR: "max" };
  function renderUS() {
    const last = lastOf("us_real", "us_breakeven");
    let series;
    if (st.usT === "5y5y") {
      series = [{ short: "Approx.", label: "5y5y forward breakeven (par approximation, here)", c: "fwd", pts: fwd5y5y("us_breakeven") },
        { short: "Fed Board", label: "5y5y forward breakeven (Fed Board, exact)", c: "kw", pts: col("us_gsw_be5f5", "10Y"), w: 1.4 },
        { short: "10Y", label: "10Y breakeven", c: "be", pts: col("us_breakeven", "10Y"), dash: true, w: 1.4 }];
    } else {
      series = [{ short: "Nominal", label: `${st.usT} nominal par yield`, c: "nominal", pts: col("us", st.usT) },
        { short: "Real", label: `${st.usT} real yield (TIPS)`, c: "real", pts: col("us_real", st.usT) },
        { short: "Breakeven", label: `${st.usT} breakeven inflation`, c: "be", pts: col("us_breakeven", st.usT) }];
      const firstReal = D.us_real && D.us_real.dates[0];
      series[0].pts = series[0].pts.filter((p) => !firstReal || p[0] >= firstReal);
    }
    series.forEach((s) => (s.pts = cut(s.pts, st.usR, last)));
    lineChart($("#us-chart"), series, { legend: $("#us-legend"), title: "US real yields and breakevens" });
  }

  function renderTP() {
    const last = lastOf("us_acm_tp", "us_kw_tp");
    const t = st.tpT;
    let series;
    if (st.tpM === "split") {
      series = [{ short: "Fitted", label: `${t} fitted zero-coupon yield`, c: "fit", pts: combine(col("us_acm_rny", t), col("us_acm_tp", t), (a, b) => a + b) },
        { short: "Expected", label: `${t} expected short rates (risk-neutral)`, c: "rny", pts: col("us_acm_rny", t) },
        { short: "Premium", label: `${t} term premium (ACM)`, c: "tp", pts: col("us_acm_tp", t) }];
    } else {
      series = [{ short: "ACM", label: `${t} term premium, ACM (NY Fed)`, c: "tp", pts: col("us_acm_tp", t) },
        { short: "Kim-Wright", label: `${t} term premium, Kim-Wright (Fed Board)`, c: "kw", pts: col("us_kw_tp", t) }];
    }
    series.forEach((s) => (s.pts = cut(s.pts, st.tpR, last)));
    lineChart($("#tp-chart"), series, { legend: $("#tp-legend"), title: "US term premium" });
  }

  function renderUK() {
    const last = lastOf("uk_real_zc", "uk_implied_inflation");
    let series;
    if (st.ukT === "5y5y") {
      series = [{ short: "5y5y", label: "5y5y forward implied RPI inflation", c: "fwd", pts: fwd5y5y("uk_implied_inflation") },
        { short: "10Y", label: "10Y implied inflation", c: "be", pts: col("uk_implied_inflation", "10Y"), dash: true, w: 1.4 }];
    } else {
      series = [{ short: "Nominal", label: `${st.ukT} nominal zero-coupon`, c: "nominal", pts: col("uk_nominal_zc", st.ukT) },
        { short: "Real", label: `${st.ukT} real zero-coupon (index-linked)`, c: "real", pts: col("uk_real_zc", st.ukT) },
        { short: "Implied", label: `${st.ukT} implied RPI inflation`, c: "be", pts: col("uk_implied_inflation", st.ukT) }];
    }
    series.forEach((s) => (s.pts = cut(s.pts, st.ukR, last)));
    lineChart($("#uk-chart"), series, { legend: $("#uk-legend"), title: "UK real yields and implied inflation" });
  }

  const seg = (el, key, cb) => tabs(el, null, st[key], (v) => { st[key] = v; cb(); });

  function renderAll() { tiles(); splits(); checks(); renderUS(); renderTP(); renderUK(); }

  async function init() {
    await load();
    seg($("#us-tenor"), "usT", renderUS); seg($("#us-range"), "usR", renderUS);
    seg($("#tp-mode"), "tpM", renderTP); seg($("#tp-tenor"), "tpT", renderTP); seg($("#tp-range"), "tpR", renderTP);
    seg($("#uk-tenor"), "ukT", renderUK); seg($("#uk-range"), "ukR", renderUK);
    renderAll();
    onResize(() => { renderUS(); renderTP(); renderUK(); });
  }

  document.addEventListener("DOMContentLoaded", init);
})();
