/* Spreads page: euro sovereign spreads against the Bund, annotated episodes and the stress index (ESSI).
   Reads docs/data/spreads.json, stress_index.json and episodes.json. Drawing helpers: plot.js. */
(function () {
  "use strict";
  const { INK, CTX, PALE, SIG, esc, mobile, T, iso, fmtDate, fmtDay, fmtMonth, num, sgn, timeTicks, extent, thin, plot, hover, row, reader, seg, get, width, onResize } = SR;

  const NAMES = { EA: "Euro area", FR: "France", IT: "Italy", ES: "Spain" };
  const PAIR = { FR: "OAT-Bund", IT: "BTP-Bund", ES: "Bonos-Bund" }, BOND = { FR: "OAT", IT: "BTP", ES: "Bonos" };
  const $ = (s) => document.querySelector(s);
  // English ordinal, and 100 only for the highest value itself.
  const pctile = (v, isMax) => { const n = isMax ? 100 : Math.min(99, Math.round(v)), t = n % 100, u = n % 10; return n + (t > 10 && t < 14 ? "th" : ["th", "st", "nd", "rd"][u] || "th"); };

  let S = null, X = null, E = [];
  const state = { focus: "FR", mRange: "max", dRange: "max" };
  const from = (x1, r, first) => ({ "3y": x1 - 1096, "5y": x1 - 1826, "10y": x1 - 3653 }[r] || first);

  /* Key figures */
  function tiles() {
    const out = [], tile = (lbl, val, unit, note, chg) => out.push(`<div class="tile"><div class="lbl">${lbl}</div><div class="val">${val}${unit ? `<small>${unit}</small>` : ""}</div><div class="note">${note}</div><div class="chg">${chg}</div></div>`);
    if (S.monthly) for (const c of ["FR", "IT", "ES"]) {
      const s = S.monthly.stats[c]; if (!s) continue;
      const top = s.bp >= s.max[1];
      tile(PAIR[c], num(s.bp, 0), "bp", `${fmtMonth(s.date)} average, ${pctile(s.percentile, top)} percentile since 1999${s.percentile > 99 && !top ? `, high ${num(s.max[1], 0)} in ${fmtMonth(s.max[0])}` : ""}`, `1y ${sgn(s.changes["1y"])}`);
    }
    for (const c of ["IT", "ES"]) {
      const d = S.daily[c]; if (!d) continue;
      tile(`${PAIR[c]}, daily`, num(d.stats.bp, 0), "bp", `Close of ${fmtDate(d.stats.date)}`, `1m ${sgn(d.stats.changes["1m"])}, 1y ${sgn(d.stats.changes["1y"])}`);
    }
    const ea = X && X.series.EA;
    if (ea) { const l = ea[ea.length - 1], m = ea.reduce((a, b) => (b.essi > a.essi ? b : a)); tile("Stress index", num(l.essi), "", `Euro area, ${fmtMonth(l.month)}, scale 0 to 1. Peak ${num(m.essi)} in ${fmtMonth(m.month)}`, ""); }
    $("#tiles").innerHTML = out.join("");
    const day = Object.values(S.daily).map((d) => d.stats.date).sort().pop();
    $("#asof").textContent = `${day ? `Daily to ${fmtDate(day)}, monthly` : "Monthly"} to ${S.monthly ? fmtMonth(S.monthly.months[S.monthly.months.length - 1]) : "n/a"}`;
  }

  /* Chart 1: one spread in red, its landmark episodes named above it, the two others in grey */
  // An episode belongs to one series: the euro area if listed, otherwise its first country (the one it is about).
  const primary = (e) => (e.countries.includes("EA") || !e.countries.length ? "EA" : e.countries[0]);
  function monthlyChart() {
    const m = S.monthly; if (!m) return;
    const box = $("#monthly-chart"), w = width(box), r = 66, x1 = T(m.months[m.months.length - 1]), x0 = from(x1, state.mRange, T(m.months[0]));
    const pts = Object.fromEntries(["FR", "IT", "ES"].map((c) => [c, m.months.map((k, i) => [T(k), m.bp[c][i]]).filter((p) => p[1] != null && p[0] >= x0)])), F = pts[state.focus];
    const others = ["FR", "IT", "ES"].filter((c) => c !== state.focus), lines = others.map((c, i) => ({ label: PAIR[c], pts: pts[c], col: i ? "#a9b0b9" : "#7d858f", sw: 1.5, tag: BOND[c] }));
    lines.push({ label: PAIR[state.focus], pts: F, col: SIG, sw: 2.3, tag: `${num(F[F.length - 1][1], 0)} ${BOND[state.focus]}`, fill: 1 });
    $("#monthly-title").textContent = `${PAIR[state.focus]} in red, the two others in grey`;
    const value = (t) => F.reduce((a, b) => (Math.abs(b[0] - t) < Math.abs(a[0] - t) ? b : a))[1];
    const ev = E.filter((e) => e.importance === 3 && [state.focus, "EA"].includes(primary(e)) && T(e.date) >= x0).map((e) => ({ ...e, t: T(e.date) })), px = (t) => 1 + ((t - x0) / (x1 - x0)) * (w - r - 1);
    // Left to right, each label sits above every earlier leader line it would cross; a phone keeps the dots only.
    const rows = [];
    if (!mobile()) for (const e of ev) {
      const size = e.title.length * 5.9 + 8, x = px(e.t), left = x - size > 0, a = left ? x - size : x, b = left ? x : x + size; let k = 0;
      for (const o of rows) if (a < o.b + 6 && b > o.a - 6) k = Math.max(k, o.k + 1);
      rows.push({ a, b, k, x, left, e });
    }
    const top = rows.length ? 10 + (Math.max(...rows.map((o) => o.k)) + 1) * 16 : 8, all = Object.values(pts).flat().map((p) => p[1]), pad = (Math.max(...all) - Math.min(...all)) * 0.05;
    const p = plot({ w, h: (mobile() ? 230 : 300) + top, x0, x1, y: [Math.min(...all) - pad, Math.max(...all) + pad], fmt: (v) => num(v, 0), xt: timeTicks(x0, x1, w - r), r, t: top, lines, label: `Ten-year spreads over Germany, monthly: ${$("#monthly-title").textContent}`,
      over: (X2, Y) => rows.map((o) => `<line x1="${o.x}" x2="${o.x}" y1="${top - 12 - o.k * 16}" y2="${Y(value(o.e.t))}" stroke="${CTX}"/><text x="${o.x + (o.left ? -4 : 4)}" y="${top - 6 - o.k * 16}" font-size="11.5" fill="#474e58" text-anchor="${o.left ? "end" : "start"}">${esc(o.e.title)}</text>`).join("") + ev.map((e) => `<circle cx="${X2(e.t)}" cy="${Y(value(e.t))}" r="3" fill="${SIG}"/>`).join("") });
    box.innerHTML = p.svg;
    const near = (t) => ev.reduce((a, e) => (Math.abs(p.X(e.t) - p.X(t)) < 7 && (!a || Math.abs(e.t - t) < Math.abs(a.t - t)) ? e : a), null);
    const read = reader(lines.slice().reverse(), (v) => num(v, 0) + " bp", fmtMonth, { maxLag: 45 });
    // Near a dot the reading moves to the month of the episode, so values and event share one date.
    hover(box, p, (t) => { const e = near(t), o = read(e ? T(e.date.slice(0, 7)) + 1 : t); if (o && e) { o.html += `<div class="x"><b>${esc(e.title)}</b>, ${fmtDate(e.date)}</div>`; o.ep = e; } return o; }, (o) => { if (!o.ep) return; const el = document.getElementById("ep-" + o.ep.id); if (el) { el.open = true; location.hash = "ep-" + o.ep.id; } });
  }

  /* Chart 2: one panel per country, same scale */
  function dailyChart() {
    const cs = ["IT", "ES"].filter((c) => S.daily[c]), box = $("#daily-chart"); if (!cs.length) { box.innerHTML = '<p class="loading">Daily spreads not available yet.</p>'; return; }
    const pts = Object.fromEntries(cs.map((c) => [c, S.daily[c].dates.map((d, i) => [T(d), S.daily[c].bp[i]]).filter((p) => p[1] != null)])), x1 = Math.max(...cs.map((c) => pts[c][pts[c].length - 1][0])), x0 = from(x1, state.dRange, Math.min(...cs.map((c) => pts[c][0][0])));
    for (const c of cs) pts[c] = pts[c].filter((p) => p[0] >= x0);
    const y = extent(cs.map((c) => pts[c]), 0.05);
    box.innerHTML = cs.map((c) => `<div><div class="ph"><h3>${PAIR[c]}, to ${fmtDay(S.daily[c].stats.date)}</h3><span>bp</span></div><div class="chart"></div></div>`).join("");
    box.querySelectorAll(".chart").forEach((el, i) => {
      const c = cs[i], w = width(el), full = { label: PAIR[c], pts: pts[c], col: INK, sw: 1.5 }, L = [{ ...full, pts: thin(pts[c], Math.round((x1 - x0) / 1500)), tag: num(pts[c][pts[c].length - 1][1], 0) }];
      const p = plot({ w, h: mobile() ? 160 : 220, x0, x1, y, fmt: (v) => num(v, 0), xt: timeTicks(x0, x1, w - 44), r: mobile() ? 34 : 44, lines: L, gap: 10 + 2 * Math.round((x1 - x0) / 1500), label: `${PAIR[c]}, daily, basis points` });
      el.innerHTML = p.svg; hover(el, p, reader([full], (v) => num(v, 0) + " bp", fmtDate));
    });
  }

  /* Chart 3: the index in four panels; the tooltip gives what it is made of */
  function essiChart() {
    if (!X) return;
    const keys = Object.keys(NAMES).filter((k) => X.series[k]), box = $("#essi-chart");
    box.innerHTML = keys.map((k) => `<div><div class="ph"><h3>${NAMES[k]}</h3></div><div class="chart"></div></div>`).join("");
    box.querySelectorAll(".chart").forEach((el, i) => {
      const k = keys[i], s = X.series[k], a = s.map((o) => [T(o.month), o.essi]), n = Math.max(0, s.findIndex((o) => !o.ex_post)), w = width(el), x0 = a[0][0], x1 = a[a.length - 1][0], col = k === "EA" ? SIG : INK;
      const p = plot({ w, h: 150, x0, x1, y: [0, 1], n: 2, fmt: (v) => String(v), xt: timeTicks(x0, x1, w - 36), r: 38, label: `Stress index, ${NAMES[k]}, 0 to 1`, lines: [{ pts: a.slice(0, n + 1), col: PALE, sw: 1.5 }, { pts: a.slice(n), col, sw: 1.7, tag: num(a[a.length - 1][1]), fill: k === "EA" }] });
      el.innerHTML = p.svg;
      const read = reader([{ label: "Index", pts: a, col }], (v) => num(v), fmtMonth), month = Object.fromEntries(s.map((o) => [o.month, o]));
      hover(el, p, (t) => { const o = read(t), q = o && month[iso(o.t).slice(0, 7)]; if (!q) return o;
        o.html += k === "EA" ? Object.entries(q.by_country).map(([c, v]) => row(`of which ${NAMES[c]}`, num(v))).join("") : row("of which level", num(q.contrib.L10)) + row("of which volatility", num(q.contrib.V3)) + (q.spread_bp != null ? row("Spread", num(q.spread_bp, 0) + " bp") : "");
        if (q.ex_post) o.html += '<div class="x">Burn-in, ranked ex post</div>'; return o; });
    });
    const said = keys.map((k) => { const s = X.series[k], l = s[s.length - 1], h = s.filter((o) => !o.ex_post).map((o) => o.essi); return h.length ? `${NAMES[k]} ${pctile((100 * h.filter((v) => v <= l.essi).length) / h.length, l.essi >= Math.max(...h))}` : null; }).filter(Boolean);
    const w = X.series.EA && X.series.EA[X.series.EA.length - 1].weights;
    $("#essi-note").textContent = `Notes: the first five years are ranked ex post and drawn in grey. Same 0 to 1 scale in every panel. Percentile of the latest reading since the end of the burn-in: ${said.join(", ")}.${w ? ` Euro area weights: ${Object.entries(w).map(([k, v]) => `${NAMES[k]} ${(v * 100).toFixed(0)}%`).join(", ")}.` : ""}`;
  }

  function validation() {
    if (!X) return;
    $("#validation").innerHTML = `<table class="data"><thead><tr><th scope="col">Landmark episode</th><th scope="col">Series</th><th scope="col">Month</th><th scope="col">Index</th><th scope="col">Peak ±1m</th><th scope="col">Percentile<br>of peak</th></tr></thead><tbody>${X.episodes.map((e) => `<tr><td class="l">${esc(e.title)}</td><td>${esc(e.series)}</td><td>${fmtMonth(e.month)}</td><td>${num(e.essi)}</td><td>${num(e.peak_pm1)}</td><td>${num(e.percentile, 0)}${e.ex_post ? " (ex post)" : ""}</td></tr>`).join("")}</tbody></table>`;
    $("#robust").innerHTML = `<table class="data"><thead><tr><th scope="col">Variant</th><th scope="col">Correlation<br>with baseline</th></tr></thead><tbody>${X.robustness.map((r) => `<tr><td class="l">${esc(r.variant)}</td><td>${r.corr_with_baseline == null ? "n/a" : num(r.corr_with_baseline, 3)}</td></tr>`).join("")}</tbody></table>`;
  }

  /* Table 1: one line per episode, by year, latest first */
  function episodes() {
    const list = E.slice().reverse(), years = [...new Set(list.map((e) => e.date.slice(0, 4)))];
    $("#episodes").innerHTML = years.map((y) => `<div class="yr">${y}</div>${list.filter((e) => e.date.startsWith(y)).map((e) => `<details class="ep${e.importance === 3 ? " landmark" : ""}" id="ep-${esc(e.id)}"><summary><span class="d">${fmtDay(e.date)}${e.end_date ? ` to ${fmtDay(e.end_date)}` : ""}</span><span class="h">${esc(e.title)}</span><span class="c">${esc(e.countries.join(", "))}</span><span class="c">${e.category === "ecb" ? "ECB" : esc(e.category)}</span></summary><p>${esc(e.description)}<br>${(e.sources || []).map((s) => `<a href="${esc(s.url)}" rel="noopener">${esc(s.label)}</a>`).join(", ")}</p></details>`).join("")}`).join("");
    const first = document.querySelector("#episodes details"), asked = location.hash.startsWith("#ep-") && document.getElementById(location.hash.slice(1));
    if (first) first.open = true;
    if (asked) { asked.open = true; asked.scrollIntoView(); }
  }

  async function init() {
    const [s, x, e] = await Promise.all([get("data/spreads.json"), get("data/stress_index.json"), get("data/episodes.json")]);
    if (!s) { $("#tiles").innerHTML = '<p class="loading">Data is being collected. Check back shortly.</p>'; return; }
    S = s; X = x; E = (e ? e.episodes : []).slice().sort((a, b) => (a.date < b.date ? -1 : 1));
    seg($("#m-focus"), Object.entries(PAIR), state.focus, (v) => { state.focus = v; monthlyChart(); });
    seg($("#m-range"), null, state.mRange, (v) => { state.mRange = v; monthlyChart(); });
    seg($("#d-range"), null, state.dRange, (v) => { state.dRange = v; dailyChart(); });
    tiles(); validation(); episodes();
    const draw = () => { monthlyChart(); dailyChart(); essiChart(); };
    draw(); onResize(draw);
  }
  document.addEventListener("DOMContentLoaded", init);
})();
