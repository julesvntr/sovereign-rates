/* Decomposition page: real yields, breakevens and term premia.
   Reads docs/data/curves/us.json and docs/data/decomposition/*.json. No library: plain SVG. */
(function () {
  "use strict";

  const $ = (s, el = document) => el.querySelector(s);
  const $$ = (s, el = document) => [...el.querySelectorAll(s)];
  const css = (name) => getComputedStyle(document.documentElement).getPropertyValue(name).trim();
  const fmtPct = (v, d = 2) => (v == null ? "n/a" : v.toFixed(d) + "%");
  const fmtBp = (v) => (v == null ? "n/a" : (v > 0 ? "+" : v < 0 ? "−" : "") + Math.abs(v).toFixed(Math.abs(v) < 10 ? 1 : 0) + " bp");
  const fmtDate = (iso, opts = { day: "numeric", month: "short", year: "numeric" }) =>
    new Date(iso + "T12:00:00Z").toLocaleDateString("en-GB", { ...opts, timeZone: "UTC" });
  const esc = (s) => String(s).replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" })[c]);
  const shiftDate = (iso, days) => { const d = new Date(iso + "T12:00:00Z"); d.setUTCDate(d.getUTCDate() + days); return d.toISOString().slice(0, 10); };
  const niceStep = (span, target) => { const raw = span / target, p = Math.pow(10, Math.floor(Math.log10(raw))); return [1, 2, 2.5, 5, 10].map((m) => m * p).find((s) => s >= raw); };
  function idxOnOrBefore(dates, iso) {
    let lo = 0, hi = dates.length - 1, ans = -1;
    while (lo <= hi) { const m = (lo + hi) >> 1; if (dates[m] <= iso) { ans = m; lo = m + 1; } else hi = m - 1; }
    return ans;
  }

  const COL = { nominal: "--us", real: "--ea_aaa", be: "--ea_all", fwd: "--c5", tp: "--c5", rny: "--c4", fit: "--us", kw: "--ea_aaa" };
  const color = (k) => css(COL[k] || k) || css("--c4");
  const EVENTS = [
    ["2013-05-22", "Bernanke testimony, taper tantrum"],
    ["2016-06-23", "Brexit referendum"],
    ["2020-03-15", "Fed emergency cut to zero"],
    ["2022-03-16", "Fed first hike"],
    ["2022-09-23", "UK mini-budget, LDI crisis"],
    ["2024-09-18", "Fed first cut"],
  ];

  let D = {}, S = null;

  async function load() {
    const get = (p) => fetch(p, { cache: "no-cache" }).then((r) => (r.ok ? r.json() : null)).catch(() => null);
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
  const TILE_COL = { us_real_10y: "real", us_be_10y: "be", us_be_5y5y: "fwd", us_be_5y5y_fed: "kw", us_acm_tp_10y: "tp", us_kw_tp_10y: "kw", uk_real_10y: "real", uk_ii_10y: "be", uk_ii_5y5y: "fwd" };
  function tiles() {
    const el = $("#tiles");
    if (!S || !S.measures) { el.innerHTML = ""; $("#asof").textContent = "Data is being collected. Check back shortly."; return; }
    // The exact Fed Board 5y5y replaces the par approximation in the tiles when it is available.
    const hasFed = S.measures.some((m) => m.key === "us_be_5y5y_fed");
    el.innerHTML = S.measures.filter((m) => !(hasFed && m.key === "us_be_5y5y")).map((m) => `<div class="tile"><div class="lbl">${esc(m.label)}</div>
      <div class="val">${m.value.toFixed(2)}<small>%</small></div>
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

  // Direct labels at the right end of each series, nudged apart so they never overlap.
  function endLabels(items, top, bottom) {
    const gap = 13, L = items.filter((d) => isFinite(d.y)).sort((a, b) => a.y - b.y);
    L.forEach((d, i) => { d.ly = Math.max(d.y, top + 4, i ? L[i - 1].ly + gap : -Infinity); });
    for (let i = L.length - 1; i >= 0; i--) { const lim = i === L.length - 1 ? bottom : L[i + 1].ly - gap; if (L[i].ly > lim) L[i].ly = lim; }
    return L.map((d) => `<text class="end-label" x="${d.x + 6}" y="${(d.ly + 4).toFixed(1)}" fill="${d.col}">${esc(d.text)}</text>`).join("");
  }

  /* ---------- Generic time-series chart ---------- */
  function lineChart(box, series, opts) {
    const W = Math.max(320, box.clientWidth || 900), H = Math.round(Math.min(380, Math.max(260, W * 0.4)));
    const M = { l: 48, r: 76, t: 14, b: 30 };
    series = series.filter((s) => s.pts.length);
    if (!series.length) { box.innerHTML = '<p class="loading">No data for this selection yet.</p>'; return; }
    const from = series.reduce((a, s) => (s.pts[0][0] < a ? s.pts[0][0] : a), "9999");
    const last = series.reduce((a, s) => (s.pts[s.pts.length - 1][0] > a ? s.pts[s.pts.length - 1][0] : a), "0000");
    let lo = Infinity, hi = -Infinity;
    series.forEach((s) => s.pts.forEach(([, v]) => { if (v < lo) lo = v; if (v > hi) hi = v; }));
    const pad = (hi - lo) * 0.06 || 0.5; lo -= pad; hi += pad;
    const t0 = Date.parse(from + "T00:00:00Z"), t1 = Date.parse(last + "T00:00:00Z");
    const x = (d) => M.l + (W - M.l - M.r) * (Date.parse(d + "T00:00:00Z") - t0) / (t1 - t0 || 1);
    const y = (v) => M.t + (H - M.t - M.b) * (1 - (v - lo) / (hi - lo));
    const step = niceStep(hi - lo, 6);
    let g = '<g class="grid">', ax = '<g class="axis">';
    for (let v = Math.ceil(lo / step) * step; v <= hi; v += step) {
      g += `<line x1="${M.l}" x2="${W - M.r}" y1="${y(v)}" y2="${y(v)}"/>`;
      ax += `<text x="${M.l - 8}" y="${y(v) + 4}" text-anchor="end">${+v.toFixed(2)}%</text>`;
    }
    const y0 = +from.slice(0, 4), y1 = +last.slice(0, 4), span = y1 - y0;
    if (span >= 2) {
      const every = Math.max(1, Math.ceil(span / (W < 600 ? 4 : 12)));
      for (let yr = y0 + 1; yr <= y1; yr++) {
        if ((yr - y0) % every) continue;
        const d = `${yr}-01-01`;
        g += `<line x1="${x(d)}" x2="${x(d)}" y1="${M.t}" y2="${H - M.b}"/>`;
        ax += `<text x="${x(d)}" y="${H - 9}" text-anchor="middle">${yr}</text>`;
      }
    } else {
      for (let i = 1; i < 6; i++) { const d = shiftDate(from, Math.round(i * (t1 - t0) / 864e5 / 6)); ax += `<text x="${x(d)}" y="${H - 9}" text-anchor="middle">${fmtDate(d, { month: "short", year: "2-digit" })}</text>`; }
    }
    g += "</g>"; ax += "</g>";
    const zero = lo < 0 && hi > 0 ? `<line class="zero" x1="${M.l}" x2="${W - M.r}" y1="${y(0)}" y2="${y(0)}"/>` : "";
    let ev = "";
    for (const [d, label] of EVENTS) if (d >= from && d <= last)
      ev += `<g><line x1="${x(d)}" x2="${x(d)}" y1="${M.t}" y2="${H - M.b}" stroke="var(--border-2)" stroke-dasharray="2 3"/><title>${esc(label)} (${fmtDate(d)})</title></g>`;
    const lines = series.map((s) => `<path class="line" stroke="${color(s.c)}" stroke-width="${s.w || 1.8}" ${s.dash ? 'stroke-dasharray="5 4"' : ""} d="${s.pts.map((p, i) => (i ? "L" : "M") + x(p[0]).toFixed(1) + "," + y(p[1]).toFixed(1)).join("")}"/>`).join("");
    const labels = endLabels(series.map((s) => { const p = s.pts[s.pts.length - 1]; return { x: x(p[0]), y: y(p[1]), text: s.short || s.label, col: color(s.c) }; }), M.t, H - M.b);
    box.innerHTML = `<svg viewBox="0 0 ${W} ${H}" role="img" aria-label="${esc(opts.title || "Chart")}">${g}${zero}${ev}${ax}${lines}${labels}
      <line class="cross" y1="${M.t}" y2="${H - M.b}" x1="${M.l}" x2="${M.l}" visibility="hidden"/><g class="dots"></g>
      <rect class="hit" x="${M.l}" y="${M.t}" width="${W - M.l - M.r}" height="${H - M.t - M.b}"/></svg><div class="tip"></div>`;
    if (opts.legend) opts.legend.innerHTML = series.map((s) => `<span><i ${s.dash ? 'class="dash"' : ""} style="--c:${color(s.c)}"></i>${esc(s.label)}</span>`).join("")
      + (EVENTS.some(([d]) => d >= from && d <= last) ? '<span><i class="dash" style="--c:var(--border-2)"></i>Events (hover)</span>' : "");
    const svg = $("svg", box), tip = $(".tip", box), cross = $(".cross", box), dots = $(".dots", box);
    const dateLists = series.map((s) => s.pts.map((p) => p[0]));
    svg.addEventListener("pointermove", (e) => {
      const r = svg.getBoundingClientRect(), px = (e.clientX - r.left) * W / r.width;
      const iso = new Date(t0 + (px - M.l) / (W - M.l - M.r) * (t1 - t0)).toISOString().slice(0, 10);
      let rows = "", dd = "", shown = null;
      const vals = [];
      series.forEach((s, j) => {
        const i = idxOnOrBefore(dateLists[j], iso); if (i < 0) return;
        const [d, v] = s.pts[i]; shown = shown && shown > d ? shown : d;
        dd += `<circle class="pt" r="3.5" fill="${color(s.c)}" cx="${x(d)}" cy="${y(v)}"/>`;
        vals.push([s, d, v]);
      });
      if (!shown) return;
      // A series that stops earlier says so: its last value is not a value of the date shown.
      for (const [s, d, v] of vals) rows += `<div class="r"><span><i style="--c:${color(s.c)}"></i>${esc(s.label)}${d !== shown ? ` (${fmtDate(d, { day: "numeric", month: "short" })})` : ""}</span><b>${fmtPct(v)}</b></div>`;
      cross.setAttribute("x1", x(shown)); cross.setAttribute("x2", x(shown)); cross.setAttribute("visibility", "visible");
      const evt = EVENTS.find(([ed]) => Math.abs(Date.parse(ed) - Date.parse(shown)) <= 3 * 864e5);
      dots.innerHTML = dd;
      tip.innerHTML = `<div class="t">${fmtDate(shown)}</div>${rows}${evt ? `<div style="margin-top:4px;color:var(--text-3)">${esc(evt[1])}</div>` : ""}`;
      tip.classList.add("on");
      const bx = box.getBoundingClientRect(), tx = e.clientX - bx.left;
      tip.style.left = (tx > bx.width / 2 ? tx - tip.offsetWidth - 14 : tx + 14) + "px";
      tip.style.top = Math.max(e.clientY - bx.top - tip.offsetHeight / 2, 0) + "px";
    });
    svg.addEventListener("pointerleave", () => { tip.classList.remove("on"); dots.innerHTML = ""; cross.setAttribute("visibility", "hidden"); });
  }

  const cut = (pts, range, last) => {
    const from = { "1y": shiftDate(last, -365), "3y": shiftDate(last, -1096), "5y": shiftDate(last, -1826), "2008": "2008-01-01", max: "0000" }[range] || "0000";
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

  function seg(el, key, cb) {
    $$("button", el).forEach((b) => {
      b.setAttribute("aria-pressed", b.dataset.v === String(st[key]));
      b.addEventListener("click", () => { st[key] = b.dataset.v; $$("button", el).forEach((o) => o.setAttribute("aria-pressed", o === b)); cb(); });
    });
  }

  function renderAll() { tiles(); splits(); checks(); renderUS(); renderTP(); renderUK(); }

  async function init() {
    await load();
    seg($("#us-tenor"), "usT", renderUS); seg($("#us-range"), "usR", renderUS);
    seg($("#tp-mode"), "tpM", renderTP); seg($("#tp-tenor"), "tpT", renderTP); seg($("#tp-range"), "tpR", renderTP);
    seg($("#uk-tenor"), "ukT", renderUK); seg($("#uk-range"), "ukR", renderUK);
    renderAll();
    document.addEventListener("themechange", renderAll);
    let rz, lastW = window.innerWidth;
    window.addEventListener("resize", () => { if (window.innerWidth === lastW) return; lastW = window.innerWidth; clearTimeout(rz); rz = setTimeout(() => { renderUS(); renderTP(); renderUK(); }, 150); });
  }

  document.addEventListener("DOMContentLoaded", init);
})();
