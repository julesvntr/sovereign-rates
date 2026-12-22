/* Home page: head of the note, Treasury-Bund spread, run table, map of the curves since 2008 and history chart.
   Reads docs/data/curves/*.json and docs/data/summary.json. Drawing helpers: plot.js. */
(function () {
  "use strict";
  const { INK, PALE, CTX, SIG, esc, mobile, T, iso, shift, fmtDate, fmtDay, idx, num, sgn, timeTicks, extent, thin, plot, hover, row, reader, seg, get, width, onResize } = SR;

  const CURVES = ["us", "de", "uk", "jp", "it", "es", "ea_aaa", "ea_all"];
  const MAPPED = CURVES.slice(0, 6);
  const RUN = { us: "UST", de: "Bund", uk: "Gilt", jp: "JGB", it: "BTP", es: "Bonos", ea_aaa: "EA AAA", ea_all: "EA all" };
  const LONG = { us: "United States", de: "Germany", uk: "United Kingdom", jp: "Japan", it: "Italy", es: "Spain", ea_aaa: "Euro area AAA", ea_all: "Euro area all" };
  // Fed and ECB turning points, with the row and side of their label.
  const EVENTS = [["2020-03-15", "Fed cut to zero", 0, 1], ["2022-03-16", "Fed first hike", 0, 1], ["2022-07-21", "ECB first hike", 1, 1], ["2024-06-06", "ECB first cut", 0, 1], ["2024-09-18", "Fed first cut", 1, 0]];
  const $ = (s) => document.querySelector(s);

  let hist = {}, by = {}, cross = {}, last = null;
  const state = { win: "1d", mode: "10Y", focus: "us", range: "max", day: null, timer: null };

  async function load() {
    const [s, ...cs] = await Promise.all([get("data/summary.json"), ...CURVES.map((c) => get(`data/curves/${c}.json`))]);
    cs.forEach((c, i) => { if (c && c.dates && c.dates.length) hist[CURVES[i]] = c; });
    if (s) { by = Object.fromEntries(s.curves.map((c) => [c.id, c])); cross = Object.fromEntries(s.cross.filter((x) => x.b === "de").map((x) => [x.a, x])); }
    last = Object.values(hist).map((c) => c.dates[c.dates.length - 1]).sort().pop();
  }

  /* ---------- Reading the files ---------- */
  const at = (c, t, w = "1d") => { const k = c ? c.tenors.indexOf(t) : -1; return k < 0 ? null : { v: c.latest[k], chg: c.changes_bp[w] ? c.changes_bp[w][k] : null }; };
  const slope = (c, a, b, w = "1d") => {
    const s = c && c.slopes && c.slopes[`${a}-${b}`]; if (s) return { v: s.bp, chg: s.change ? s.change[w] : null };
    const x = at(c, a, w), y = at(c, b, w);
    return x && y ? { v: (y.v - x.v) * 100, chg: x.chg != null && y.chg != null ? y.chg - x.chg : null } : null;
  };
  function series(id, tenor) {
    const h = hist[id], k = h ? h.tenors.indexOf(tenor) : -1; if (k < 0) return null;
    const out = []; h.dates.forEach((d, i) => { const v = h.values[i][k]; if (v != null) out.push([T(d), v]); });
    return out;
  }
  // b minus a in bp, on the days both are published.
  function difference(a, b) { if (!a || !b) return null; const m = new Map(a); return b.filter((p) => m.has(p[0])).map((p) => [p[0], (p[1] - m.get(p[0])) * 100]); }
  function curveOn(id, d) { const h = hist[id], i = h ? idx(h.dates, d) : -1; return i < 0 ? null : { date: h.dates[i], pts: h.years.map((y, k) => [y, h.values[i][k]]).filter((p) => p[1] != null) }; }

  /* ---------- Head of the note ---------- */
  // Name the move of a curve from the change of its short and long ends.
  const shape = (s, l) => (Math.abs(s - l) < 5 ? "close to a parallel shift" : s >= 0 && l >= 0 ? (s > l ? "a bear flattening" : "a bear steepening") : s <= 0 && l <= 0 ? (s < l ? "a bull steepening" : "a bull flattening") : s > l ? "a flattening, with the two ends in opposite directions" : "a steepening, with the two ends in opposite directions");

  function note() {
    const us = by.us, de = by.de, points = [];
    $("#by-date").textContent = `Data to ${fmtDate(us ? us.date : last)}`;
    if (us && de && us.date === de.date) {
      const u = at(us, "10Y"), d = at(de, "10Y"), spr = (u.v - d.v) * 100, ch = u.chg - d.chg;
      $("#headline").innerHTML = `UST 10y ${num(u.v)}% (${sgn(u.chg, 1)} bp), Bund 10y ${num(d.v)}% (${sgn(d.chg, 1)} bp): <strong>the Treasury-Bund spread ${ch < 0 ? "narrows to" : ch > 0 ? "widens to" : "holds at"} ${spr.toFixed(0)} bp</strong>`;
    }
    for (const [id, name] of [["us", "Treasuries"], ["de", "Bunds"]]) {
      const s = at(by[id], "2Y", "1y"), l = at(by[id], "30Y", "1y"), sl = slope(by[id], "2Y", "10Y");
      if (s && l && sl) points.push(`${name} over a year: 2y ${sgn(s.chg)} bp, 30y ${sgn(l.chg)} bp, ${shape(s.chg, l.chg)}. 2s10s at ${sgn(sl.v)} bp.`);
    }
    if (cross.it) points.push(`BTP-Bund 10y at ${cross.it.bp.toFixed(0)} bp on ${fmtDay(cross.it.date)}, the latest Italian publication${cross.es ? `; Bonos-Bund at ${cross.es.bp.toFixed(0)} bp on ${fmtDay(cross.es.date)}` : ""}.`);
    for (const id of ["us", "jp"]) {
      const t = by[id] && by[id].ten_year, y = at(by[id], "10Y", "1y");
      if (t && y) points.push(`${RUN[id]} 10y ${sgn(y.chg)} bp over a year, ${t.value >= t.max ? "the highest close" : `above ${Math.min(99, Math.floor(t.percentile_since_start))}% of closes`} since 2008 (range ${num(t.min)}% to ${num(t.max)}%).`);
    }
    $("#points").innerHTML = points.map((p) => `<li>${esc(p)}</li>`).join("");
  }

  /* ---------- Chart 1: the two 10-year yields and their gap ---------- */
  function spreadChart() {
    const box = $("#spread-chart"), u0 = series("us", "10Y"), d0 = series("de", "10Y"); if (!u0 || !d0) return;
    const s0 = difference(d0, u0), x1 = s0[s0.length - 1][0], x0 = x1 - 365, cut = (p) => p.filter((q) => q[0] >= x0 && q[0] <= x1), u = cut(u0), d = cut(d0), s = cut(s0), w = width(box), xt = timeTicks(x0, x1, w - 52);
    const a = Math.max(1, Math.floor(u.length * 0.02));
    box.innerHTML = `<div class="ph"><h3>A. 10-year yields</h3><span>%</span></div><div class="chart"></div><div class="ph"><h3>B. Treasury-Bund spread</h3><span>bp</span></div><div class="chart"></div>`;
    const [b1, b2] = box.querySelectorAll(".chart"), tail = (p, k) => num(p[p.length - 1][1], k);
    const L1 = [{ label: "Bund", pts: d, col: CTX, sw: 2, tag: tail(d, 2), name: ["Bund", x0 + 6, d[a][1] + 0.2] }, { label: "UST", pts: u, col: INK, sw: 2, tag: tail(u, 2), name: ["UST", x0 + 6, u[a][1] + 0.2] }];
    const L2 = [{ label: "UST minus Bund", pts: s, col: SIG, sw: 2.2, tag: tail(s, 0), fill: 1 }];
    const p1 = plot({ w, h: 176, x0, x1, y: extent([u, d], 0.1), b: 6, lines: L1, label: "10-year Treasury and Bund yields over one year" }), p2 = plot({ w, h: 170, x0, x1, y: extent([s], 0.1), xt, lines: L2, label: "10-year Treasury minus Bund, basis points, over one year" });
    b1.innerHTML = p1.svg; b2.innerHTML = p2.svg;
    hover(b1, p1, reader(L1, (v) => num(v) + "%", fmtDate)); hover(b2, p2, reader(L2, (v) => num(v, 0) + " bp", fmtDate));
  }

  /* ---------- Table 1: run ---------- */
  // Bar from the lowest to the highest 10-year close since 2008, tick at the latest, hairline at zero.
  function rangeBar(c, w) {
    const t = c.ten_year; if (!t) return "";
    const X = (v) => 4 + ((v + 1) / 9) * (w - 8);
    return `<svg viewBox="0 0 ${w} 18" style="display:block;width:${w}px;max-width:100%" role="img" aria-label="Range since 2008 ${num(t.min)}% to ${num(t.max)}%, now ${num(t.value)}%"><line x1="${X(0)}" x2="${X(0)}" y1="2" y2="16" stroke="#c9ced4"/><line x1="${X(t.min)}" x2="${X(t.max)}" y1="9" y2="9" stroke="#b7bdc5" stroke-width="5"/><rect x="${X(t.value) - 1.5}" y="1.5" width="3" height="15" fill="${INK}"/></svg>`;
  }
  function run() {
    const ids = CURVES.filter((id) => by[id]), TT = ["2Y", "5Y", "10Y", "30Y"], ref = by.us ? by.us.date : last;
    const age = (c) => Math.round(T(ref) - T(c.date)), late = (c) => age(c) > 5;
    let h = `<thead><tr><th scope="col">Issuer</th>${TT.map((t) => `<th scope="col">${t}</th><th scope="col" class="c">chg</th>`).join("")}<th scope="col">2s10s</th><th scope="col">5s30s</th><th scope="col">10y vs Bund</th><th scope="col" class="rng">10y range since 2008</th><th scope="col" class="age">as of</th></tr></thead><tbody>`, k = "", k2 = "";
    for (const id of ids) {
      const c = by[id], cls = late(c) ? ' class="late"' : "", vals = TT.map((t) => at(c, t, state.win)), asof = late(c) ? `${fmtDay(c.date)}, ${age(c)} days old` : fmtDay(c.date);
      const sl = (a, b) => { const s = slope(c, a, b, state.win); return s ? sgn(s.v) : "–"; }, vb = cross[id] ? sgn(cross[id].bp) : "–";
      h += `<tr${cls}><th scope="row">${RUN[id]}</th>${vals.map((v, i) => (v ? `<td${i === 2 ? ' class="k"' : ""}>${num(v.v)}</td><td class="c">${v.chg == null ? "" : sgn(v.chg, 1)}</td>` : '<td>–</td><td class="c"></td>')).join("")}<td>${sl("2Y", "10Y")}</td><td>${sl("5Y", "30Y")}</td><td>${vb}</td><td class="rng">${rangeBar(c, 170)}</td><td class="age">${asof}</td></tr>`;
      k += `<tr${cls}><th scope="row">${RUN[id]}<small>${asof.replace(", ", "<br>")}</small></th>${vals.map((v) => `<td>${v ? num(v.v) : "–"}<small>${v && v.chg != null ? sgn(v.chg, 1) : ""}</small></td>`).join("")}</tr>`;
      k2 += `<tr${cls}><th scope="row">${RUN[id]}</th><td>${sl("2Y", "10Y")}</td><td>${sl("5Y", "30Y")}</td><td>${vb}</td><td class="rng">${rangeBar(c, 104)}</td></tr>`;
    }
    $("#run").innerHTML = h + "</tbody>";
    $("#cards").innerHTML = `<table class="mini"><thead><tr><th scope="col">Issuer</th>${TT.map((t) => `<th scope="col">${t}</th>`).join("")}</tr></thead><tbody>${k}</tbody></table><table class="mini two"><thead><tr><th scope="col">Issuer</th><th scope="col">2s10s</th><th scope="col">5s30s</th><th scope="col">vs Bund</th><th scope="col" class="rng">10y range</th></tr></thead><tbody>${k2}</tbody></table>`;
    const refs = ids.filter((id) => by[id].ref_dates[state.win]).map((id) => `${RUN[id]} ${fmtDay(by[id].date)} vs ${fmtDate(by[id].ref_dates[state.win])}`);
    $("#run-foot").textContent = `Yields in %, changes and slopes in bp, at the latest close of each publisher. Closes compared: ${refs.join("; ")}. Spreads to the Bund are taken on each issuer's own date and mix bases (see the method page).`;
  }

  /* ---------- Chart 2: map of the curves ---------- */
  // Half-point classes: blue below zero, near-white from 0 to 0.5, then ochre to dark brick.
  const STOPS = [[-1, [38, 84, 124]], [-0.01, [158, 190, 212]], [0, [226, 230, 235]], [0.5, [226, 230, 235]], [1, [244, 212, 150]], [2, [233, 178, 104]], [3, [214, 128, 66]], [4, [181, 74, 44]], [5, [134, 34, 30]], [6.5, [84, 16, 24]], [8, [44, 8, 16]]];
  function shade(v) {
    const q = Math.floor(v * 2) / 2 + 0.25; let i = 1; while (i < STOPS.length - 1 && STOPS[i][0] < q) i++;
    const [a, ca] = STOPS[i - 1], [b, cb] = STOPS[i], f = Math.min(1, Math.max(0, (q - a) / (b - a)));
    return ca.map((c, k) => Math.round(c + (cb[k] - c) * f));
  }
  const MAP = { ids: [], span: {}, t0: 0, t1: 1, days: [] };
  const height = (id) => Math.round(Math.max(mobile() ? 38 : 48, (MAP.span[id][1] - MAP.span[id][0]) * (id === "us" ? (mobile() ? 36 : 56) : mobile() ? 18 : 27)));
  const rowOf = (id, years, h) => h - ((Math.log(years) - MAP.span[id][0]) / (MAP.span[id][1] - MAP.span[id][0])) * h;
  const px = (v, w) => 14 + ((v + 1) / 9) * (w - 30);

  function mapInit() {
    MAP.ids = MAPPED.filter((id) => hist[id]); MAP.days = (hist.us || hist[MAP.ids[0]]).dates;
    MAP.t0 = T(MAP.days[0]); MAP.t1 = T(MAP.days[MAP.days.length - 1]); state.day = MAP.days.length - 1;
    // Each strip covers only the maturities its publisher provides; its height follows that span.
    for (const id of MAP.ids) { const y = hist[id].years.filter((v) => v >= 0.2); MAP.span[id] = [Math.log(y[0]), Math.log(y[y.length - 1])]; }
    const ks = []; for (let v = -1; v < 8; v += 0.5) ks.push(v);
    $("#map-key").innerHTML = `Yield, %<div class="sw">${ks.map((v) => `<i style="background:rgb(${shade(v + 0.01)})"></i>`).join("")}</div><div class="lb">${ks.filter((v) => v % 1 === 0).map((v) => `<span>${num(v, 0)}</span>`).join("")}</div>`;
    const el = $("#strata"), sl = $("#map-day"); sl.max = MAP.days.length - 1;
    const dayAt = (e) => { const m = e.target.closest(".map"); if (!m) return null; const r = m.getBoundingClientRect(); return Math.max(0, idx(MAP.days, iso(MAP.t0 + ((e.clientX - r.left) / r.width) * (MAP.t1 - MAP.t0)))); };
    // A mouse previews a date and leaves it when it goes; a click or a tap keeps it.
    let kept = state.day;
    el.addEventListener("pointermove", (e) => { if (e.pointerType !== "mouse" || state.timer) return; const i = dayAt(e); if (i != null) setDay(i, e); });
    el.addEventListener("pointerleave", () => { if (!state.timer) setDay(kept); });
    el.addEventListener("click", (e) => { const i = dayAt(e); if (i != null) { stop(); kept = i; setDay(i, e); } });
    sl.addEventListener("input", () => { stop(); kept = +sl.value; setDay(kept); });
    MAP.keep = (i) => { stop(); kept = i; setDay(i); };
    $("#map-play").addEventListener("click", () => {
      if (state.timer) { stop(); kept = state.day; return; }
      if (state.day >= MAP.days.length - 1) state.day = 0;
      $("#map-play").textContent = "Pause";
      state.timer = setInterval(() => { setDay(Math.min(state.day + 5, MAP.days.length - 1)); if (state.day >= MAP.days.length - 1) { stop(); kept = state.day; } }, 60);
    });
  }
  function stop() { clearInterval(state.timer); state.timer = null; $("#map-play").textContent = "Play"; }

  function mapDraw() {
    const el = $("#strata");
    el.innerHTML = MAP.ids.map((id) => {
      const h = height(id), top = MAP.span[id][1], marks = (id === "us" ? [2, 5, 10, 30] : [10]).filter((y) => Math.log(y) <= top + 0.01);
      return `<div class="row"><div class="map" data-id="${id}" style="height:${h}px" role="img" aria-label="${LONG[id]}: yields by date and maturity since 2008"><canvas></canvas><b>${RUN[id]}</b>${marks.map((y) => `<span class="mt" style="top:${Math.max(9, rowOf(id, y, h))}px">${y}Y</span>`).join("")}<div class="cur"></div></div><div class="prof" data-id="${id}" style="height:${h}px"></div></div>`;
    }).join("") + '<div class="axis"></div><div class="axis"></div>';
    MAP.ids.forEach(paint);
    const w = el.querySelector(".map").clientWidth, pw = el.querySelector(".prof").clientWidth, [ax, av] = el.querySelectorAll(".axis"), vs = mobile() ? [0, 4] : [0, 2, 4, 6];
    ax.innerHTML = `<svg width="${w}" height="20">${timeTicks(MAP.t0, MAP.t1, w).map(([t, l]) => `<text x="${((t - MAP.t0) / (MAP.t1 - MAP.t0)) * w}" y="14" text-anchor="middle">${l}</text>`).join("")}</svg>`;
    av.innerHTML = `<svg width="${pw}" height="20">${vs.map((v) => `<text x="${px(v, pw)}" y="14" text-anchor="middle">${v}${v === vs[vs.length - 1] ? "%" : ""}</text>`).join("")}</svg>`;
    setDay(state.day);
  }
  function paint(id) {
    const cv = document.querySelector(`.map[data-id=${id}] canvas`), r = Math.min(2, window.devicePixelRatio || 1), W = Math.round(cv.clientWidth * r), H = Math.round(height(id) * r), h = hist[id], [s0, s1] = MAP.span[id]; if (W < 1) return;
    cv.width = W; cv.height = H;
    const g = cv.getContext("2d"), im = g.createImageData(W, H), rows = Array.from({ length: H }, (_, y) => s0 + (1 - (y + 0.5) / H) * (s1 - s0)), span = MAP.t1 - MAP.t0;
    for (let x = 0; x < W; x++) {
      const t = MAP.t0 + (x / W) * span, a = idx(h.dates, iso(t)), b = Math.max(a, idx(h.dates, iso(MAP.t0 + ((x + 1) / W) * span)));
      if (a < 0 || t - T(h.dates[a]) > 12) continue;
      // Mean of the closes that fall in this pixel column, maturity by maturity.
      const pts = [];
      h.years.forEach((yr, k) => { let s = 0, c = 0; for (let i = a; i <= b; i++) { const v = h.values[i][k]; if (v != null) { s += v; c++; } } if (c && yr >= 0.2) pts.push([Math.log(yr), s / c]); });
      if (pts.length < 2) continue;
      let k = pts.length - 1;
      for (let y = 0; y < H; y++) {
        const m = rows[y]; if (m > pts[pts.length - 1][0] + 0.02 || m < pts[0][0] - 0.02) continue;
        while (k > 1 && pts[k - 1][0] > m) k--;
        const [m0, v0] = pts[k - 1], [m1, v1] = pts[k], c = shade(v0 + (v1 - v0) * Math.min(1, Math.max(0, (m - m0) / (m1 - m0)))), o = (y * W + x) * 4;
        im.data[o] = c[0]; im.data[o + 1] = c[1]; im.data[o + 2] = c[2]; im.data[o + 3] = 255;
      }
    }
    g.putImageData(im, 0, 0);
  }
  function setDay(i) {
    state.day = i; const d = MAP.days[i], f = (T(d) - MAP.t0) / (MAP.t1 - MAP.t0);
    $("#map-day").value = i; $("#map-day").setAttribute("aria-valuetext", fmtDate(d)); $("#map-date").textContent = fmtDate(d);
    document.querySelectorAll("#strata .cur").forEach((e) => { e.style.left = `calc(${(f * 100).toFixed(3)}% - 1px)`; e.style.display = f > 0.995 ? "none" : ""; });
    document.querySelectorAll("#strata .prof").forEach((e) => {
      const id = e.dataset.id, h = height(id), w = e.clientWidth, c = curveOn(id, d); if (!c) { e.innerHTML = ""; return; }
      const line = (p) => p.filter((q) => q[0] >= 0.25).map((q, j) => `${j ? "L" : "M"}${px(q[1], w).toFixed(1)},${rowOf(id, q[0], h).toFixed(1)}`).join(""), old = curveOn(id, shift(d, -365)), ten = c.pts.find((q) => q[0] === 10), y10 = rowOf(id, 10, h), m = mobile();
      e.innerHTML = `<svg width="${w}" height="${h}" role="img" aria-label="${LONG[id]} curve on ${fmtDate(c.date)}${ten ? `, 10-year ${num(ten[1])}%` : ""}">${[0, 2, 4, 6].map((v) => `<line x1="${px(v, w)}" x2="${px(v, w)}" y1="0" y2="${h}" stroke="${v ? "#e4e7ea" : CTX}"/>`).join("")}${old ? `<path d="${line(old.pts)}" fill="none" stroke="${CTX}" stroke-width="1.6"/>` : ""}<path d="${line(c.pts)}" fill="none" stroke="${INK}" stroke-width="2"/>${ten ? `<circle cx="${px(ten[1], w)}" cy="${y10}" r="3.5" fill="${INK}"/><text x="${px(ten[1], w) + (m ? -7 : 9)}" y="${y10 + (m ? -5 : 5)}" style="font:650 ${m ? 12 : 13.5}px var(--font)" ${m ? 'text-anchor="end"' : ""} fill="${INK}" paint-order="stroke" stroke="#fff" stroke-width="4">${num(ten[1])}</text>` : ""}</svg>`;
    });
  }

  /* ---------- Chart 3: history ---------- */
  const MODES = { "2Y": ["2-year yield", "%"], "10Y": ["10-year yield", "%"], "30Y": ["30-year yield", "%"], "2s10s": ["2s10s slope", "bp"], "3m10y": ["3m10y slope", "bp"], spread: ["10-year spread over Germany", "bp"] };
  function historyOf(id) {
    if (state.mode === "spread") return id === "de" ? null : difference(series("de", "10Y"), series(id, "10Y"));
    if (state.mode === "2s10s") return difference(series(id, "2Y"), series(id, "10Y"));
    if (state.mode === "3m10y") return difference(series(id, "3M"), series(id, "10Y"));
    return series(id, state.mode);
  }
  function historyChart() {
    const box = $("#history-chart"), w = width(box), x1 = T(last), x0 = { "1y": x1 - 365, "3y": x1 - 1096, "5y": x1 - 1826 }[state.range] || T("2008-01-02"), bp = MODES[state.mode][1] === "bp";
    const av = CURVES.map((id) => [id, historyOf(id)]).filter((s) => s[1] && s[1].length);
    if (!av.some((s) => s[0] === state.focus)) state.focus = av[0][0];
    seg($("#hist-who"), av.map(([id]) => [id, RUN[id]]), state.focus, (v) => { state.focus = v; historyChart(); });
    const cut = av.map(([id, p]) => [id, p.filter((q) => q[0] >= x0)]).filter((s) => s[1].length), step = Math.max(1, Math.round((x1 - x0) / 2200)), fmt = (v) => (bp ? num(v, 0) + " bp" : num(v) + "%");
    const full = cut.map(([id, p]) => ({ id, label: RUN[id], pts: p, col: id === state.focus ? SIG : PALE, sw: id === state.focus ? 1.9 : 1.2 })).sort((a, b) => (a.id === state.focus) - (b.id === state.focus));
    const lines = full.map((L) => { const f = L.id === state.focus; return { ...L, pts: thin(L.pts, f ? Math.ceil(step / 2) : step), ...(f ? { tag: num(L.pts[L.pts.length - 1][1], bp ? 0 : 2), fill: 1 } : {}) }; });
    $("#history-title").textContent = `${MODES[state.mode][0]}: ${RUN[state.focus]} in red, the others in grey`; $("#history-unit").textContent = MODES[state.mode][1];
    const p = plot({ w, h: mobile() ? 240 : 330, x0, x1, y: extent(cut.map((s) => s[1]), 0.05), fmt: (v, d) => num(v, bp ? 0 : d), xt: timeTicks(x0, x1, w - 52), lines, label: $("#history-title").textContent, marks: EVENTS.filter(([d]) => T(d) >= x0).map(([d, l, k, left]) => ({ x: T(d), l: mobile() ? "" : l, row: k, left: left && T(d) - x0 > (x1 - x0) * 0.12 })) });
    box.innerHTML = p.svg;
    const read = reader(full.slice().reverse(), fmt, fmtDate, { maxLag: 60, extra: (t) => { const e = EVENTS.find(([d]) => Math.abs(T(d) - t) <= 3); return `${e ? `<div class="x">${esc(e[1])}</div>` : ""}<div class="x">Click to see the curves that day in Chart 2</div>`; } });
    // The day clicked is loaded in the map above.
    hover(box, p, read, (o) => { MAP.keep(Math.max(0, idx(MAP.days, iso(o.t)))); $("#curves").scrollIntoView({ block: "start" }); });
  }

  async function init() {
    await load();
    if (!last) { $("#points").innerHTML = "<li>Data is being collected. Check back shortly.</li>"; return; }
    if (by.us || by.de) { note(); run(); }
    mapInit();
    seg($("#run-win"), null, state.win, (v) => { state.win = v; run(); });
    seg($("#hist-mode"), null, state.mode, (v) => { state.mode = v; historyChart(); });
    seg($("#hist-range"), null, state.range, (v) => { state.range = v; historyChart(); });
    const draw = () => { spreadChart(); mapDraw(); historyChart(); };
    draw(); onResize(draw);
  }
  document.addEventListener("DOMContentLoaded", init);
})();
