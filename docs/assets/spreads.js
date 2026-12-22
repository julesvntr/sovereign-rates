/* Spreads page: euro sovereign spreads against the Bund, annotated episodes and the stress index (ESSI).
   Reads docs/data/spreads.json, stress_index.json and episodes.json. Plain SVG, no library. */
(function () {
  "use strict";

  const NAMES = { FR: "France", IT: "Italy", ES: "Spain", EA: "Euro area (GDP-weighted)" };
  const PAIR = { FR: "OAT-Bund", IT: "BTP-Bund", ES: "Bonos-Bund" };
  const COMP = { L10: "Spread level (L10)", V3: "3-month volatility (V3)" };
  const $ = (s, el = document) => el.querySelector(s);
  const $$ = (s, el = document) => [...el.querySelectorAll(s)];
  const css = (n) => getComputedStyle(document.documentElement).getPropertyValue(n).trim();
  const col = (c) => css("--" + c.toLowerCase()) || css("--c4");
  const esc = (s) => String(s).replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" })[c]);
  const fmtDate = (iso, o = { day: "numeric", month: "short", year: "numeric" }) => new Date(iso + "T12:00:00Z").toLocaleDateString("en-GB", { ...o, timeZone: "UTC" });
  const fmtMonth = (m) => fmtDate(m + "-15", { month: "short", year: "numeric" });
  const fmtBp = (v) => (v == null ? "n/a" : (v > 0 ? "+" : v < 0 ? "−" : "") + Math.abs(v).toFixed(0) + " bp");
  const ts = (iso) => new Date((iso.length === 7 ? iso + "-15" : iso) + "T00:00:00Z").getTime();
  // English ordinal, and 100 only for the highest value itself.
  const pctile = (v, isMax) => { const n = isMax ? 100 : Math.min(99, Math.round(v)), t = n % 100, u = n % 10; return n + (t > 10 && t < 14 ? "th" : ["th", "st", "nd", "rd"][u] || "th"); };
  const niceStep = (span, target) => { const raw = span / target, p = Math.pow(10, Math.floor(Math.log10(raw))); return [1, 2, 2.5, 5, 10].map((m) => m * p).find((s) => s >= raw); };
  const fit = (el, ratio, min, max) => { const w = Math.max(320, el.clientWidth || 900); return [w, Math.round(Math.min(max, Math.max(min, w * ratio)))]; };

  let S = null, X = null, E = [];
  const state = { mRange: "max", dRange: "max", essi: "EA", epFilter: "3" };

  /* Generic time chart: lines or stacked areas, optional episode markers, hover tooltip. */
  // Direct labels at the right end of each series, nudged apart so they never overlap.
  function endLabels(items, top, bottom) {
    const gap = 13, L = items.filter((d) => isFinite(d.y)).sort((a, b) => a.y - b.y);
    L.forEach((d, i) => { d.ly = Math.max(d.y, top + 4, i ? L[i - 1].ly + gap : -Infinity); });
    for (let i = L.length - 1; i >= 0; i--) { const lim = i === L.length - 1 ? bottom : L[i + 1].ly - gap; if (L[i].ly > lim) L[i].ly = lim; }
    return L.map((d) => `<text class="end-label" x="${d.x + 6}" y="${(d.ly + 4).toFixed(1)}" fill="${d.col}">${esc(d.text)}</text>`).join("");
  }

  function timeChart(box, opts) {
    const [W, H] = fit(box, opts.ratio || 0.42, 260, 400);
    const M = { l: 48, r: 72, t: opts.episodes && opts.episodes.length ? 36 : 14, b: 30 };
    const labels = [];
    const series = opts.series.filter((s) => s.pts.length);
    if (!series.length) { box.innerHTML = '<p class="loading">No data for this selection.</p>'; return; }
    const from = opts.from, to = opts.to;
    const t0 = ts(from), t1 = ts(to);
    const x = (d) => M.l + (W - M.l - M.r) * (ts(d) - t0) / (t1 - t0 || 1);
    let lo = opts.min != null ? opts.min : Infinity, hi = -Infinity;
    if (opts.stacked) {
      const n = series[0].pts.length;
      for (let i = 0; i < n; i++) { let s = 0; series.forEach((se) => { s += se.pts[i][1] || 0; }); hi = Math.max(hi, s); }
      lo = 0;
    } else series.forEach((s) => s.pts.forEach(([, v]) => { if (v < lo) lo = v; if (v > hi) hi = v; }));
    if (opts.max != null) hi = Math.max(hi, opts.max);
    const pad = (hi - lo) * 0.06 || 1; if (opts.min == null && !opts.stacked) lo -= pad; hi += pad;
    const y = (v) => M.t + (H - M.t - M.b) * (1 - (v - lo) / (hi - lo));
    const step = niceStep(hi - lo, 5);
    let g = '<g class="grid">', ax = '<g class="axis">';
    for (let v = Math.ceil(lo / step) * step; v <= hi + 1e-9; v += step) {
      g += `<line x1="${M.l}" x2="${W - M.r}" y1="${y(v)}" y2="${y(v)}"/>`;
      ax += `<text x="${M.l - 8}" y="${y(v) + 4}" text-anchor="end">${opts.fmtY ? opts.fmtY(v) : Math.round(v)}</text>`;
    }
    const y0 = +from.slice(0, 4), y1 = +to.slice(0, 4), span = y1 - y0, every = Math.max(1, Math.ceil(span / (W < 600 ? 4 : 10)));
    for (let yr = y0 + 1; yr <= y1; yr++) {
      if ((yr - y0) % every) continue;
      const d = `${yr}-01-01`;
      g += `<line x1="${x(d)}" x2="${x(d)}" y1="${M.t}" y2="${H - M.b}"/>`;
      ax += `<text x="${x(d)}" y="${H - 9}" text-anchor="middle">${yr}</text>`;
    }
    g += "</g>"; ax += "</g>";
    let bands = "";
    (opts.bands || []).forEach(([a, b, label]) => {
      const xa = Math.max(M.l, x(a)), xb = Math.min(W - M.r, x(b)); if (xb <= M.l || xa >= W - M.r) return;
      bands += `<rect x="${xa}" y="${M.t}" width="${Math.max(1, xb - xa)}" height="${H - M.t - M.b}" fill="var(--surface-2)" opacity=".85"><title>${esc(label)}</title></rect>`;
    });
    let marks = "";
    const eps = (opts.episodes || []).filter((e) => e.date >= from && e.date <= to);
    let lastX = -1e9, row = 0;
    eps.forEach((e, i) => {
      const xe = x(e.date);
      row = xe - lastX < 15 ? (row + 1) % 2 : 0; lastX = xe;
      const cy = M.t - 8 - row * 13;
      if (e.end_date) bands += `<rect x="${xe}" y="${M.t}" width="${Math.max(2, x(e.end_date) - xe)}" height="${H - M.t - M.b}" fill="var(--accent-soft)"/>`;
      marks += `<g class="ep" data-i="${i}"><line x1="${xe}" x2="${xe}" y1="${M.t}" y2="${H - M.b}" stroke="var(--text-3)" stroke-dasharray="2 3" opacity=".6"/>`
        + `<circle cx="${xe}" cy="${cy}" r="${e.importance === 3 ? 6 : 4.5}" fill="var(--surface)" stroke="var(--text-2)" stroke-width="1.4"/>`
        + (e.importance === 3 ? `<text x="${xe}" y="${cy + 3}" text-anchor="middle" style="font:700 8.5px var(--font);fill:var(--text-2)">${e.n}</text>` : "") + "</g>";
    });
    let paths = "";
    if (opts.stacked) {
      const n = series[0].pts.length, base = new Array(n).fill(0);
      series.forEach((s) => {
        const top = s.pts.map(([, v], i) => base[i] + (v || 0));
        const up = s.pts.map(([d], i) => `${x(d).toFixed(1)},${y(top[i]).toFixed(1)}`);
        const dn = s.pts.map(([d], i) => `${x(d).toFixed(1)},${y(base[i]).toFixed(1)}`).reverse();
        paths += `<path d="M${up.join("L")}L${dn.join("L")}Z" fill="${s.color}" opacity=".78"/>`;
        const k = n - 1, [dl] = s.pts[k];
        if (top[k] - base[k] > 0) labels.push({ x: x(dl), y: y((top[k] + base[k]) / 2), text: s.short || s.label, col: s.color });
        top.forEach((v, i) => { base[i] = v; });
      });
      if (opts.total) paths += `<path class="line" stroke="var(--text)" stroke-width="1.4" d="${opts.total.map(([d, v], i) => (i ? "L" : "M") + x(d).toFixed(1) + "," + y(v).toFixed(1)).join("")}"/>`;
    } else {
      series.forEach((s) => {
        let d = "", prev = null;
        s.pts.forEach(([dt, v]) => {
          const gap = prev && (ts(dt) - ts(prev)) > (opts.gapDays || 20) * 864e5;
          d += (d && !gap ? "L" : "M") + x(dt).toFixed(1) + "," + y(v).toFixed(1); prev = dt;
        });
        paths += `<path class="line" stroke="${s.color}" stroke-width="${s.width || 1.8}" d="${d}"/>`;
        const [dl, vl] = s.pts[s.pts.length - 1];
        labels.push({ x: x(dl), y: y(vl), text: s.short || s.label, col: s.color });
      });
    }
    const zero = lo < 0 && hi > 0 ? `<line class="zero" x1="${M.l}" x2="${W - M.r}" y1="${y(0)}" y2="${y(0)}"/>` : "";
    box.innerHTML = `<svg viewBox="0 0 ${W} ${H}" role="img" aria-label="${esc(opts.label || "Chart")}">${bands}${g}${zero}${ax}${paths}${endLabels(labels, M.t, H - M.b)}${marks}
      <line class="cross" y1="${M.t}" y2="${H - M.b}" x1="${M.l}" x2="${M.l}" visibility="hidden"/><g class="dots"></g>
      <rect class="hit" x="${M.l}" y="${Math.max(0, M.t - 30)}" width="${W - M.l - M.r}" height="${H - M.b - Math.max(0, M.t - 30)}"/></svg><div class="tip"></div>`;
    const svg = $("svg", box), tip = $(".tip", box), cross = $(".cross", box), dots = $(".dots", box);
    const all = [...new Set(series.flatMap((s) => s.pts.map((p) => p[0])))].sort();
    const near = (arr, d) => { let lo2 = 0, hi2 = arr.length - 1, a = -1; while (lo2 <= hi2) { const m = (lo2 + hi2) >> 1; if (arr[m] <= d) { a = m; lo2 = m + 1; } else hi2 = m - 1; } return a; };
    const epNear = (px) => eps.reduce((b, e) => { const g = Math.abs(x(e.date) - px); return g < 7 && (!b || g < Math.abs(x(b.date) - px)) ? e : b; }, null);
    svg.addEventListener("pointermove", (ev) => {
      const r = svg.getBoundingClientRect(), px = (ev.clientX - r.left) * W / r.width;
      const tt = t0 + (px - M.l) / (W - M.l - M.r) * (t1 - t0);
      const iso = new Date(tt).toISOString().slice(0, all[0].length === 7 ? 7 : 10);
      // Over a marker, the tooltip moves to the date of the nearest episode: values and event then share one date.
      const hitEp = epNear(px);
      const i = Math.max(0, near(all, hitEp ? hitEp.date.slice(0, all[0].length) : iso)), d = all[i];
      cross.setAttribute("x1", x(d)); cross.setAttribute("x2", x(d)); cross.setAttribute("visibility", "visible");
      let rows = "", dd = "", acc = 0;
      series.forEach((s) => {
        const j = near(s.pts.map((p) => p[0]), d); if (j < 0) return;
        const [pd, v] = s.pts[j]; if (pd !== d && !opts.stacked && (ts(d) - ts(pd)) > (opts.gapDays || 20) * 864e5) return;
        acc += v || 0;
        if (!opts.stacked) dd += `<circle class="pt" r="3.5" fill="${s.color}" cx="${x(pd)}" cy="${y(v)}"/>`;
        const own = pd !== d && !opts.stacked ? ` (${pd.length === 7 ? fmtMonth(pd) : fmtDate(pd, { day: "numeric", month: "short" })})` : "";
        rows += `<div class="r"><span><i style="--c:${s.color}"></i>${esc(s.label)}${own}</span><b>${opts.fmtV ? opts.fmtV(v) : Math.round(v) + " bp"}</b></div>`;
      });
      if (opts.stacked && opts.total) { const j = near(opts.total.map((p) => p[0]), d); if (j >= 0) rows += `<div class="r"><span>Index</span><b>${opts.total[j][1].toFixed(2)}</b></div>`; }
      const extra = opts.extra ? opts.extra(d) : "";
      dots.innerHTML = dd;
      tip.innerHTML = `<div class="t">${d.length === 7 ? fmtMonth(d) : fmtDate(d)}</div>${rows}${extra}${hitEp ? `<div style="margin-top:6px;max-width:260px;white-space:normal"><b>${esc(hitEp.title)}</b><br><span style="color:var(--text-3)">${fmtDate(hitEp.date)}</span></div>` : ""}`;
      tip.classList.add("on");
      const bx = box.getBoundingClientRect(), tx = ev.clientX - bx.left;
      tip.style.left = (tx > bx.width / 2 ? tx - tip.offsetWidth - 14 : tx + 14) + "px";
      tip.style.top = Math.max(ev.clientY - bx.top - tip.offsetHeight / 2, 0) + "px";
    });
    svg.addEventListener("pointerleave", () => { tip.classList.remove("on"); dots.innerHTML = ""; cross.setAttribute("visibility", "hidden"); });
    svg.addEventListener("click", (ev) => {
      const r = svg.getBoundingClientRect(), px = (ev.clientX - r.left) * W / r.width;
      const hitEp = epNear(px);
      if (hitEp) { const row = document.getElementById("ep-" + hitEp.id); if (row) { row.scrollIntoView({ behavior: "smooth", block: "center" }); row.classList.add("flash"); setTimeout(() => row.classList.remove("flash"), 1600); } }
    });
  }

  const rangeFrom = (last, r, first) => {
    if (r === "max") return first;
    const d = new Date(ts(last)); d.setUTCFullYear(d.getUTCFullYear() - { "3y": 3, "5y": 5, "10y": 10 }[r]);
    const iso = d.toISOString().slice(0, last.length === 7 ? 7 : 10); return iso > first ? iso : first;
  };
  // An episode belongs to one series: the euro area if listed, otherwise its first country (the one it is about).
  const primary = (e) => (e.countries.includes("EA") || !e.countries.length ? "EA" : e.countries[0]);
  const epsFor = (countries) => E.filter((e) => (state.epFilter === "all" || e.importance >= 3) && (primary(e) === "EA" || countries.includes(primary(e))));

  /* Tiles */
  function tiles() {
    const out = [];
    for (const c of ["IT", "ES"]) {
      const d = S.daily[c]; if (!d) continue;
      const s = d.stats, lagDays = Math.round((Date.now() - ts(s.date)) / 864e5);
      out.push(`<div class="tile"><div class="lbl">${PAIR[c]}, daily</div><div class="val">${s.bp.toFixed(0)}<small>bp</small></div>
        <div class="chg"><span>1m ${fmtBp(s.changes["1m"])}</span><span>1y ${fmtBp(s.changes["1y"])}</span></div><div class="note">Close of ${fmtDate(s.date)}${lagDays > 20 ? " (published with a lag)" : ""}</div></div>`);
    }
    if (S.monthly) for (const c of ["FR", "IT", "ES"]) {
      const s = S.monthly.stats[c]; if (!s) continue;
      out.push(`<div class="tile"><div class="lbl">${PAIR[c]}, monthly</div><div class="val">${s.bp.toFixed(0)}<small>bp</small></div>
        <div class="chg"><span>1y ${fmtBp(s.changes["1y"])}</span></div><div class="note">${fmtMonth(s.date)} average, ${pctile(s.percentile, s.bp >= s.max[1])} percentile since 1999${s.percentile > 99 && s.bp < s.max[1] ? `, high ${s.max[1].toFixed(0)} in ${fmtMonth(s.max[0])}` : ""}</div></div>`);
    }
    const ea = X && X.series.EA; if (ea) { const l = ea[ea.length - 1];
      out.push(`<div class="tile"><div class="lbl">Stress index, euro area</div><div class="val">${l.essi.toFixed(2)}</div>
        <div class="note">${fmtMonth(l.month)}, scale 0 to 1. Peak ${Math.max(...ea.map((p) => p.essi)).toFixed(2)} in ${fmtMonth(ea.reduce((a, b) => (b.essi > a.essi ? b : a)).month)}</div></div>`); }
    $("#tiles").innerHTML = out.join("");
    const latestD = Object.values(S.daily).map((d) => d.stats.date).sort().pop();
    $("#asof").innerHTML = `Daily spreads to <b>${latestD ? fmtDate(latestD) : "n/a"}</b>, monthly to <b>${S.monthly ? fmtMonth(S.monthly.months[S.monthly.months.length - 1]) : "n/a"}</b>. Updated every weekday.`;
  }

  function monthlyChart() {
    const m = S.monthly; if (!m) return;
    const last = m.months[m.months.length - 1], from = rangeFrom(last, state.mRange, m.months[0]);
    const series = ["FR", "IT", "ES"].filter((c) => m.bp[c]).map((c) => ({ label: PAIR[c], color: col(c), pts: m.months.map((mo, i) => [mo, m.bp[c][i]]).filter((p) => p[1] != null && p[0] >= from) }));
    timeChart($("#monthly-chart"), { series, from, to: last, episodes: epsFor(["FR", "IT", "ES"]), label: "Monthly 10-year spreads over Germany", gapDays: 45 });
    $("#monthly-legend").innerHTML = series.map((s) => `<span><i style="--c:${s.color}"></i>${s.label}</span>`).join("") + '<span><i class="dash" style="--c:var(--text-3)"></i>Episode (hover, click for detail)</span>';
  }

  function dailyChart() {
    const cs = Object.keys(S.daily); if (!cs.length) { $("#daily-chart").innerHTML = '<p class="loading">Daily spreads not available yet.</p>'; return; }
    const first = cs.map((c) => S.daily[c].dates[0]).sort()[0], last = cs.map((c) => S.daily[c].dates[S.daily[c].dates.length - 1]).sort().pop();
    const from = rangeFrom(last, state.dRange, first);
    const series = cs.map((c) => ({ label: PAIR[c], color: col(c), width: 1.4, pts: S.daily[c].dates.map((d, i) => [d, S.daily[c].bp[i]]).filter((p) => p[0] >= from) }));
    timeChart($("#daily-chart"), { series, from, to: last, episodes: epsFor(cs), label: "Daily 10-year spreads over the Bund", gapDays: 10 });
    $("#daily-legend").innerHTML = series.map((s) => `<span><i style="--c:${s.color}"></i>${s.label}</span>`).join("");
  }

  function essiChart() {
    if (!X) return;
    const c = state.essi, pts = X.series[c]; if (!pts) return;
    const from = pts[0].month, to = pts[pts.length - 1].month;
    let series, total = pts.map((p) => [p.month, p.essi]);
    if (c === "EA") series = ["FR", "IT", "ES"].map((k) => ({ label: NAMES[k], color: col(k), pts: pts.map((p) => [p.month, p.by_country[k]]) }));
    else series = [{ label: COMP.L10, short: "Level", color: col(c), pts: pts.map((p) => [p.month, p.contrib.L10]) }, { label: COMP.V3, short: "Volatility", color: "var(--text-3)", pts: pts.map((p) => [p.month, p.contrib.V3]) }];
    const exPostEnd = (pts.find((p) => !p.ex_post) || {}).month;
    const bands = exPostEnd && exPostEnd > from ? [[from, exPostEnd, "Burn-in: full-sample ranks, ex post"]] : [];
    timeChart($("#essi-chart"), {
      series, from, to, stacked: true, total, bands, episodes: epsFor(c === "EA" ? ["FR", "IT", "ES"] : [c]), max: 1, ratio: 0.38,
      fmtY: (v) => String(+v.toFixed(2)), fmtV: (v) => (v == null ? "n/a" : v.toFixed(3)), label: "Euro Sovereign Stress Index",
      extra: (m) => { const p = pts.find((q) => q.month === m); if (!p || c === "EA") return ""; return `<div style="margin-top:4px;color:var(--text-3)">Spread ${p.spread_bp != null ? p.spread_bp.toFixed(0) + " bp" : "n/a"}, percentiles L10 ${p.z.L10.toFixed(2)}, V3 ${p.z.V3.toFixed(2)}${p.ex_post ? ", ex post" : ""}</div>`; },
    });
    $("#essi-legend").innerHTML = series.map((s) => `<span><i style="--c:${s.color};border-top-width:8px"></i>${esc(s.label)}</span>`).join("")
      + '<span><i style="--c:var(--text)"></i>Index</span>' + (bands.length ? '<span><i style="--c:var(--border-2);border-top-width:8px"></i>Burn-in (ex post)</span>' : "");
    const l = pts[pts.length - 1];
    const hist = pts.filter((p) => !p.ex_post).map((p) => p.essi), pct = hist.length ? Math.round(100 * hist.filter((v) => v <= l.essi).length / hist.length) : null;
    $("#essi-note").textContent = `${NAMES[c]}: ${l.essi.toFixed(2)} in ${fmtMonth(l.month)}${pct != null ? `, ${pctile(pct, l.essi >= Math.max(...hist))} percentile of the index since the end of the burn-in` : ""}.`
      + (c === "EA" ? ` Weights: ${Object.entries(l.weights).map(([k, w]) => `${NAMES[k]} ${(w * 100).toFixed(0)}%`).join(", ")}.` : "");
  }

  function validation() {
    if (!X) return;
    const rows = X.episodes.map((e) => `<tr><td>${fmtMonth(e.month)}</td><td style="text-align:left;white-space:normal">${esc(e.title)}</td><td>${esc(e.series)}</td><td>${e.essi.toFixed(2)}</td><td>${e.peak_pm1.toFixed(2)}</td><td>${e.percentile.toFixed(0)}${e.ex_post ? " (ex post)" : ""}</td></tr>`).join("");
    $("#validation").innerHTML = `<table class="data"><thead><tr><th>Month</th><th style="text-align:left">Landmark episode</th><th>Series</th><th>Index</th><th>Peak ±1m</th><th>Percentile of peak, after burn-in</th></tr></thead><tbody>${rows}</tbody></table>`;
    $("#robust").innerHTML = `<table class="data"><thead><tr><th>Variant</th><th>Correlation with baseline</th></tr></thead><tbody>${X.robustness.map((r) => `<tr><td>${esc(r.variant)}</td><td>${r.corr_with_baseline == null ? "n/a" : r.corr_with_baseline.toFixed(3)}</td></tr>`).join("")}</tbody></table>`;
  }

  function episodes() {
    const rows = E.slice().reverse().map((e) => `<tr id="ep-${esc(e.id)}"><td>${fmtDate(e.date)}${e.end_date ? " to " + fmtDate(e.end_date) : ""}</td>
      <td style="text-align:left;white-space:normal"><b>${e.importance === 3 ? `<span class="epn">${e.n}</span> ` : ""}${esc(e.title)}</b><br><span style="color:var(--text-2)">${esc(e.description)}</span>
      <br><span style="font-size:12px">${(e.sources || []).map((s) => `<a href="${esc(s.url)}" rel="noopener">${esc(s.label)}</a>`).join(", ")}</span></td>
      <td>${e.countries.join(", ")}</td><td>${esc(e.category)}</td></tr>`).join("");
    $("#episodes").innerHTML = `<table class="data"><thead><tr><th>Date</th><th style="text-align:left">Episode</th><th>Spreads</th><th>Type</th></tr></thead><tbody>${rows}</tbody></table>`;
  }

  function seg(id, key, cb) {
    $$(`#${id} button`).forEach((b) => {
      b.setAttribute("aria-pressed", b.dataset.v === state[key]);
      b.addEventListener("click", () => { state[key] = b.dataset.v; $$(`#${id} button`).forEach((o) => o.setAttribute("aria-pressed", o === b)); cb(); });
    });
  }

  async function init() {
    const get = (p) => fetch(p, { cache: "no-cache" }).then((r) => (r.ok ? r.json() : null)).catch(() => null);
    const [s, x, e] = await Promise.all([get("data/spreads.json"), get("data/stress_index.json"), get("data/episodes.json")]);
    if (!s) { $("#monthly-chart").innerHTML = '<p class="loading">Data is being collected. Check back shortly.</p>'; return; }
    S = s; X = x;
    let n = 0;
    E = (e ? e.episodes : []).slice().sort((a, b) => (a.date < b.date ? -1 : 1)).map((ep) => ({ ...ep, n: ep.importance === 3 ? ++n : null }));
    const all = () => { tiles(); monthlyChart(); dailyChart(); essiChart(); };
    seg("m-range", "mRange", monthlyChart); seg("d-range", "dRange", dailyChart); seg("essi-seg", "essi", essiChart);
    seg("ep-filter", "epFilter", () => { monthlyChart(); dailyChart(); essiChart(); });
    all(); validation(); episodes();
    document.addEventListener("themechange", all);
    let lastW = window.innerWidth, rz;
    window.addEventListener("resize", () => { if (window.innerWidth === lastW) return; lastW = window.innerWidth; clearTimeout(rz); rz = setTimeout(all, 150); });
  }
  document.addEventListener("DOMContentLoaded", init);
})();
