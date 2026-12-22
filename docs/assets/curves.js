/* Home page: head of the note, animated yield curve, run table and history chart.
   Reads docs/data/curves/*.json and docs/data/summary.json. No library: plain SVG. */
(function () {
  "use strict";

  const CURVES = ["us", "de", "uk", "jp", "it", "es", "ea_aaa", "ea_all"];
  const SHORT = { us: "US Treasury", de: "Germany", uk: "United Kingdom", jp: "Japan", it: "Italy", es: "Spain", ea_aaa: "Euro area AAA", ea_all: "Euro area all" };
  const DEFAULT_ON = ["us", "de", "uk", "jp"];
  const TABLE = { us: "US", de: "Germany", uk: "UK", jp: "Japan", it: "Italy", es: "Spain", ea_aaa: "EA AAA", ea_all: "EA all" };
  const EVENTS = [
    ["2020-03-15", "Fed emergency cut to zero"],
    ["2022-03-16", "Fed first hike"],
    ["2022-07-21", "ECB first hike"],
    ["2023-03-10", "SVB failure"],
    ["2024-06-06", "ECB first cut"],
    ["2024-09-18", "Fed first cut"],
  ];
  const $ = (s, el = document) => el.querySelector(s);
  const $$ = (s, el = document) => [...el.querySelectorAll(s)];
  const css = (name) => getComputedStyle(document.documentElement).getPropertyValue(name).trim();
  const color = (id) => css("--" + id) || css("--c4");
  const fmtPct = (v, d = 2) => (v == null ? "n/a" : v.toFixed(d) + "%");
  const fmtBp = (v) => (v == null ? "n/a" : (v > 0 ? "+" : v < 0 ? "−" : "") + Math.abs(v).toFixed(Math.abs(v) < 10 ? 1 : 0) + " bp");
  const fmtDate = (iso, opts = { day: "numeric", month: "short", year: "numeric" }) =>
    new Date(iso + "T12:00:00Z").toLocaleDateString("en-GB", { ...opts, timeZone: "UTC" });
  const esc = (s) => String(s).replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" })[c]);

  // Last index with dates[i] <= iso (dates sorted), or -1.
  function idxOnOrBefore(dates, iso) {
    let lo = 0, hi = dates.length - 1, ans = -1;
    while (lo <= hi) { const m = (lo + hi) >> 1; if (dates[m] <= iso) { ans = m; lo = m + 1; } else hi = m - 1; }
    return ans;
  }
  const shiftDate = (iso, days) => { const d = new Date(iso + "T12:00:00Z"); d.setUTCDate(d.getUTCDate() + days); return d.toISOString().slice(0, 10); };
  const daysBetween = (a, b) => Math.round((new Date(b + "T12:00:00Z") - new Date(a + "T12:00:00Z")) / 864e5);
  const niceStep = (span, target) => { const raw = span / target, p = Math.pow(10, Math.floor(Math.log10(raw))); return [1, 2, 2.5, 5, 10].map((m) => m * p).find((s) => s >= raw); };

  let data = {}, summary = null, union = [];
  const state = { on: new Set(DEFAULT_ON), di: 0, compare: "1y", playing: null, histMode: "10Y", histRange: "max" };

  async function load() {
    const get = (p) => fetch(p, { cache: "no-cache" }).then((r) => (r.ok ? r.json() : null)).catch(() => null);
    const [s, ...cs] = await Promise.all([get("data/summary.json"), ...CURVES.map((c) => get(`data/curves/${c}.json`))]);
    summary = s;
    cs.forEach((c, i) => { if (c && c.dates && c.dates.length) data[CURVES[i]] = c; });
    [...state.on].forEach((id) => { if (!data[id]) state.on.delete(id); });
    union = [...new Set(Object.values(data).flatMap((c) => c.dates))].sort();
    state.di = union.length - 1;
  }

  // Value of curve c at a date: last observation on or before it, flagged stale after 5 days.
  function curveAt(c, iso) {
    const i = idxOnOrBefore(c.dates, iso);
    if (i < 0) return null;
    return { i, date: c.dates[i], values: c.values[i], stale: daysBetween(c.dates[i], iso) > 5 };
  }

  /* ---------- Head of the note: headline, key points, benchmark table ---------- */
  const RUN = { us: "UST", de: "Bund", uk: "Gilt", jp: "JGB", it: "BTP", es: "Bonos", ea_aaa: "EA AAA", ea_all: "EA all" };
  const sgn = (v, d = 0) => { const r = +v.toFixed(d); return (r > 0 ? "+" : r < 0 ? "−" : "") + Math.abs(r).toFixed(d); };
  const num = (v, d = 2) => { const r = +v.toFixed(d); return (r < 0 ? "−" : "") + Math.abs(r).toFixed(d); }; // typographic minus, no sign for positives
  const pt = (c, t, w = "1d") => { const k = c ? c.tenors.indexOf(t) : -1; return k < 0 ? null : { v: c.latest[k], chg: c.changes_bp[w] ? c.changes_bp[w][k] : null }; };
  const slopeOf = (c, a, b, w = "1d") => {
    const s = c && c.slopes && c.slopes[`${a}-${b}`];
    if (s) return { v: s.bp, chg: s.change ? s.change[w] : null };
    const x = pt(c, a, w), y = pt(c, b, w);
    return x && y ? { v: (y.v - x.v) * 100, chg: x.chg != null && y.chg != null ? y.chg - x.chg : null } : null;
  };
  // Name the move of a curve from the change of its short and long ends.
  const shape = (s, l) => (Math.abs(s - l) < 5 ? "close to a parallel shift" : s >= 0 && l >= 0 ? (s > l ? "a bear flattening" : "a bear steepening") : s <= 0 && l <= 0 ? (s < l ? "a bull steepening" : "a bull flattening") : s > l ? "a flattening, with the two ends in opposite directions" : "a steepening, with the two ends in opposite directions");
  const day = (iso) => fmtDate(iso, { day: "numeric", month: "short" });

  function note() {
    if (!summary) return;
    const by = Object.fromEntries(summary.curves.map((c) => [c.id, c]));
    const cross = Object.fromEntries(summary.cross.filter((x) => x.b === "de").map((x) => [x.a, x]));
    const us = by.us, de = by.de;
    $("#by-date").textContent = `Data to ${fmtDate(us ? us.date : summary.curves.map((c) => c.date).sort().pop())}`;
    const points = [];
    if (us && de) {
      const u = pt(us, "10Y"), d = pt(de, "10Y"), spr = (u.v - d.v) * 100, ch = u.chg - d.chg;
      if (us.date === de.date) $("#headline").textContent = `UST 10y ${u.v.toFixed(2)}% (${sgn(u.chg, 1)} bp), Bund 10y ${d.v.toFixed(2)}% (${sgn(d.chg, 1)} bp): the Treasury-Bund spread ${ch < 0 ? "narrows to" : ch > 0 ? "widens to" : "holds at"} ${spr.toFixed(0)} bp`;
    }
    for (const [id, name] of [["us", "Treasuries"], ["de", "Bunds"]]) {
      const c = by[id], s = pt(c, "2Y", "1y"), l = pt(c, "30Y", "1y"), sl = slopeOf(c, "2Y", "10Y");
      if (s && l && sl) points.push(`${name} over a year: 2y ${sgn(s.chg)} bp, 30y ${sgn(l.chg)} bp, ${shape(s.chg, l.chg)}. 2s10s at ${sgn(sl.v)} bp.`);
    }
    if (cross.it) points.push(`BTP-Bund 10y at ${cross.it.bp.toFixed(0)} bp on ${day(cross.it.date)}, the latest Italian publication${cross.es ? `; Bonos-Bund at ${cross.es.bp.toFixed(0)} bp on ${day(cross.es.date)}` : ""}.`);
    for (const id of ["us", "jp"]) {
      const c = by[id], t = c && c.ten_year, y = pt(c, "10Y", "1y");
      if (t && y) points.push(`${RUN[id]} 10y ${sgn(y.chg)} bp over a year, ${t.value >= t.max ? "the highest close" : `above ${Math.min(99, Math.floor(t.percentile_since_start))}% of closes`} since 2008 (range ${num(t.min)}% to ${num(t.max)}%).`);
    }
    $("#points").innerHTML = points.map((p) => `<li>${esc(p)}</li>`).join("");
    const rows = ["us", "de", "uk", "jp", "it", "es"].filter((id) => by[id]).map((id) => { const p = pt(by[id], "10Y"); return p ? `<tr><td>${RUN[id]}</td><td>${num(p.v)}</td><td>${p.chg == null ? "" : sgn(p.chg, 1)}</td><td class="d">${day(by[id].date)}</td></tr>` : ""; });
    $("#bench").innerHTML = `<thead><tr><th scope="col">Issuer</th><th scope="col">%</th><th scope="col">1d bp</th><th scope="col">as of</th></tr></thead><tbody>${rows.join("")}</tbody>`;
  }

  /* ---------- Curve chart ---------- */
  let CW = 900, CH = 420;
  const CM = { l: 46, r: 64, t: 16, b: 34 };
  // Direct labels at the right end of each line, nudged apart so they never overlap.
  function endLabels(items, top, bottom, x) {
    const gap = 13, L = items.filter((d) => isFinite(d.y)).sort((a, b) => a.y - b.y);
    L.forEach((d, i) => { d.ly = Math.max(d.y, top + 4, i ? L[i - 1].ly + gap : -Infinity); });
    for (let i = L.length - 1; i >= 0; i--) { const lim = i === L.length - 1 ? bottom : L[i + 1].ly - gap; if (L[i].ly > lim) L[i].ly = lim; }
    return L.map((d) => `<text class="end-label" x="${(d.x ?? x) + 6}" y="${(d.ly + 4).toFixed(1)}" fill="${d.col}">${esc(d.text)}</text>`).join("");
  }
  const fit = (el, ratio, min, max) => { const w = Math.max(320, el.clientWidth || 900); return [w, Math.round(Math.min(max, Math.max(min, w * ratio)))]; };
  let maxY = 30;
  const xT = (y) => CM.l + (CW - CM.l - CM.r) * Math.sqrt(y) / Math.sqrt(maxY);
  let yDom = [0, 5];

  function curveDomain() {
    let lo = Infinity, hi = -Infinity;
    for (const id of state.on) for (const row of data[id].values) for (const v of row) if (v != null) { if (v < lo) lo = v; if (v > hi) hi = v; }
    if (!isFinite(lo)) { lo = 0; hi = 5; }
    maxY = Math.max(30, ...[...state.on].map((id) => Math.max(...data[id].years)));
    yDom = [Math.floor((lo - 0.2) * 2) / 2, Math.ceil((hi + 0.2) * 2) / 2];
  }
  const yC = (v) => CM.t + (CH - CM.t - CM.b) * (1 - (v - yDom[0]) / (yDom[1] - yDom[0]));

  function compareDate(iso) {
    const m = { "1m": -30, "1y": -365, "5y": -1826 }[state.compare];
    if (m) return shiftDate(iso, m);
    if (state.compare === "2021") return "2021-12-31";
    return null;
  }

  function pathFor(c, row) {
    let d = "";
    c.years.forEach((y, k) => { const v = row[k]; if (v == null) return; d += (d ? "L" : "M") + xT(y).toFixed(1) + "," + yC(v).toFixed(1); });
    return d;
  }

  function renderCurve() {
    [CW, CH] = fit($("#curve-chart"), 0.46, 280, 430);
    const iso = union[state.di];
    $("#curve-date").textContent = fmtDate(iso);
    $("#curve-slider").value = state.di;
    const cmp = compareDate(iso);
    const step = niceStep(yDom[1] - yDom[0], 6);
    let g = '<g class="grid">';
    for (let v = Math.ceil(yDom[0] / step) * step; v <= yDom[1] + 1e-9; v += step)
      g += `<line x1="${CM.l}" x2="${CW - CM.r}" y1="${yC(v)}" y2="${yC(v)}"/>`;
    g += "</g>";
    let ax = '<g class="axis">';
    for (let v = Math.ceil(yDom[0] / step) * step; v <= yDom[1] + 1e-9; v += step)
      ax += `<text x="${CM.l - 8}" y="${yC(v) + 4}" text-anchor="end">${+v.toFixed(2)}%</text>`;
    for (const [t, y] of [...(CW < 600 ? [] : [["1M", 1 / 12]]), ["3M", .25], ["1Y", 1], ["2Y", 2], ["5Y", 5], ["10Y", 10], ["20Y", 20], ["30Y", 30], ...(maxY > 30 ? [["40Y", 40]] : [])])
      ax += `<text x="${xT(y)}" y="${CH - 10}" text-anchor="middle">${t}</text>`;
    ax += "</g>";
    const zero = yDom[0] < 0 && yDom[1] > 0 ? `<line class="zero" x1="${CM.l}" x2="${CW - CM.r}" y1="${yC(0)}" y2="${yC(0)}"/>` : "";
    let lines = "";
    const legend = [], labels = [];
    for (const id of CURVES) {
      if (!state.on.has(id)) continue;
      const c = data[id], col = color(id);
      if (cmp) {
        const old = curveAt(c, cmp);
        if (old) lines += `<path class="ghost" stroke="${col}" d="${pathFor(c, old.values)}"/>`;
      }
      const now = curveAt(c, iso);
      if (!now) continue;
      lines += `<path class="line" stroke="${col}" d="${pathFor(c, now.values)}" opacity="${now.stale ? .35 : 1}"/>`;
      c.years.forEach((y, k) => { const v = now.values[k]; if (v != null) lines += `<circle class="pt" r="3.2" fill="${col}" cx="${xT(y)}" cy="${yC(v)}"/>`; });
      const lastK = now.values.map((v, k) => (v == null ? -1 : k)).filter((k) => k >= 0).pop();
      if (lastK != null) labels.push({ x: xT(c.years[lastK]), y: yC(now.values[lastK]), text: TABLE[id], col });
      if (now.stale) legend.push(`<span>${SHORT[id]}: last published ${fmtDate(now.date)}</span>`);
    }
    if (cmp) legend.push(`<span><i class="dash" style="--c:var(--text-3)"></i>${state.compare === "2021" ? "31 Dec 2021, before the hikes" : fmtDate(cmp)}</span>`);
    $("#curve-legend").innerHTML = legend.join("");
    $("#curve-chart").innerHTML = `<svg viewBox="0 0 ${CW} ${CH}" role="img" aria-label="Yield curves on ${fmtDate(iso)}">${g}${zero}${ax}${lines}${endLabels(labels, CM.t, CH - CM.b)}
      <line id="curve-cross" class="cross" y1="${CM.t}" y2="${CH - CM.b}" x1="${CM.l}" x2="${CM.l}" visibility="hidden"/><rect class="hit" x="${CM.l}" y="${CM.t}" width="${CW - CM.l - CM.r}" height="${CH - CM.t - CM.b}"/></svg><div class="tip" id="curve-tip"></div>`;
    bindCurveHover();
  }

  function bindCurveHover() {
    const box = $("#curve-chart"), svg = $("svg", box), tip = $("#curve-tip"), cross = $("#curve-cross");
    const tenors = [...new Map(Object.values(data).flatMap((c) => c.tenors.map((t, k) => [t, c.years[k]]))).entries()].sort((a, b) => a[1] - b[1]);
    const move = (e) => {
      const r = svg.getBoundingClientRect(), px = (e.clientX - r.left) * CW / r.width;
      const [t, y] = tenors.reduce((best, cur) => (Math.abs(xT(cur[1]) - px) < Math.abs(xT(best[1]) - px) ? cur : best));
      cross.setAttribute("x1", xT(y)); cross.setAttribute("x2", xT(y)); cross.setAttribute("visibility", "visible");
      const iso = union[state.di], cmp = compareDate(iso);
      let rows = "";
      for (const id of CURVES) {
        if (!state.on.has(id)) continue;
        const c = data[id], k = c.tenors.indexOf(t); if (k < 0) continue;
        const now = curveAt(c, iso), old = cmp ? curveAt(c, cmp) : null;
        const v = now && now.values[k], o = old && old.values[k];
        rows += `<div class="r"><span><i style="--c:${color(id)}"></i>${SHORT[id]}</span><b>${fmtPct(v)}</b>${cmp ? `<span>${v != null && o != null ? fmtBp((v - o) * 100) : ""}</span>` : ""}</div>`;
      }
      tip.innerHTML = `<div class="t">${t} maturity</div>${rows || "<div>No point at this maturity</div>"}`;
      tip.classList.add("on");
      const bx = box.getBoundingClientRect(), tx = e.clientX - bx.left;
      tip.style.left = Math.min(Math.max(tx + 14, 0), bx.width - tip.offsetWidth - 4) + "px";
      tip.style.top = Math.max(e.clientY - bx.top - tip.offsetHeight - 14, 0) + "px";
    };
    svg.addEventListener("pointermove", move);
    svg.addEventListener("pointerleave", () => { tip.classList.remove("on"); cross.setAttribute("visibility", "hidden"); });
  }

  function setPlaying(on) {
    const btn = $("#curve-play");
    if (state.playing) { clearInterval(state.playing); state.playing = null; }
    btn.classList.toggle("on", on);
    btn.setAttribute("aria-label", on ? "Pause" : "Play the curve through time");
    if (!on) return;
    if (state.di >= union.length - 1) state.di = 0;
    state.playing = setInterval(() => {
      state.di = Math.min(state.di + 5, union.length - 1);
      renderCurve();
      if (state.di >= union.length - 1) setPlaying(false);
    }, 55);
  }

  /* ---------- Run table ---------- */
  function table(win = "1d") {
    const el = $("#latest-table");
    if (!summary) { el.innerHTML = '<p class="loading">Summary not available yet.</p>'; return; }
    const by = Object.fromEntries(summary.curves.map((c) => [c.id, c]));
    const cross = Object.fromEntries(summary.cross.filter((x) => x.b === "de").map((x) => [x.a, x]));
    const T = ["2Y", "5Y", "10Y", "30Y"], ids = CURVES.filter((id) => by[id]);
    let h = `<table class="data run"><thead><tr><th scope="col">Issuer</th>${T.map((t) => `<th scope="col">${t}</th><th scope="col">chg</th>`).join("")}<th scope="col">2s10s</th><th scope="col">5s30s</th><th scope="col">10y vs Bund</th><th scope="col">as of</th></tr></thead><tbody>`;
    for (const id of ids) {
      const c = by[id];
      h += `<tr><th scope="row">${RUN[id]}</th>`;
      for (const t of T) { const p = pt(c, t, win); h += p ? `<td>${num(p.v, id === "us" || id === "de" ? 2 : 3)}</td><td class="chg">${p.chg == null ? "" : sgn(p.chg, 1)}</td>` : "<td>–</td><td></td>"; }
      const a = slopeOf(c, "2Y", "10Y", win), b = slopeOf(c, "5Y", "30Y", win);
      const sl = (s) => (s ? `${sgn(s.v)}${s.chg != null ? ` <span class="c" style="display:inline">${sgn(s.chg, 1)}</span>` : ""}` : "–");
      h += `<td>${sl(a)}</td><td>${sl(b)}</td><td>${cross[id] ? sgn(cross[id].bp) : "–"}</td><td class="d">${day(c.date)}</td></tr>`;
    }
    el.innerHTML = h + "</tbody></table>";
    const refs = ids.map((id) => by[id].ref_dates[win] ? `${RUN[id]} ${day(by[id].date)} vs ${fmtDate(by[id].ref_dates[win])}` : "").filter(Boolean);
    $("#latest-foot").textContent = `Changes in bp over the chosen window, slopes with their change in smaller type. Closes compared: ${refs.join("; ")}. Spreads to the Bund are taken on each issuer's own date and mix bases (see the method page).`;
  }

  /* ---------- History chart ---------- */
  let HW = 900, HH = 360;
  const HM = { l: 46, r: 64, t: 14, b: 30 };
  const MODES = {
    "2Y": { kind: "tenor", t: "2Y" }, "10Y": { kind: "tenor", t: "10Y" }, "30Y": { kind: "tenor", t: "30Y" },
    "2s10s": { kind: "slope", a: "2Y", b: "10Y" }, "3m10y": { kind: "slope", a: "3M", b: "10Y" },
    "spread": { kind: "spread" },
  };

  function histSeries() {
    const m = MODES[state.histMode], out = [];
    if (m.kind === "spread") {
      const base = data.de; if (!base) return out;
      const kb = base.tenors.indexOf("10Y"), bmap = new Map(base.dates.map((d, i) => [d, base.values[i][kb]]));
      for (const id of CURVES) {
        if (id === "de" || !data[id] || !state.on.has(id)) continue;
        const c = data[id], kc = c.tenors.indexOf("10Y"); if (kc < 0) continue;
        const pts = [];
        c.dates.forEach((d, i) => { const a = c.values[i][kc], b = bmap.get(d); if (a != null && b != null) pts.push([d, (a - b) * 100]); });
        out.push({ id, label: `${SHORT[id]} minus Germany`, pts });
      }
      return out;
    }
    for (const id of CURVES) {
      if (!state.on.has(id) || !data[id]) continue;
      const c = data[id], pts = [];
      if (m.kind === "tenor") {
        const k = c.tenors.indexOf(m.t); if (k < 0) continue;
        c.dates.forEach((d, i) => { const v = c.values[i][k]; if (v != null) pts.push([d, v]); });
      } else {
        const ka = c.tenors.indexOf(m.a), kb = c.tenors.indexOf(m.b); if (ka < 0 || kb < 0) continue;
        c.dates.forEach((d, i) => { const a = c.values[i][ka], b = c.values[i][kb]; if (a != null && b != null) pts.push([d, (b - a) * 100]); });
      }
      out.push({ id, label: SHORT[id], pts });
    }
    return out;
  }

  function renderHistory() {
    const unitBp = MODES[state.histMode].kind !== "tenor";
    const last = union[union.length - 1];
    const from = { "1y": shiftDate(last, -365), "3y": shiftDate(last, -1096), "5y": shiftDate(last, -1826), max: union[0] }[state.histRange];
    const series = histSeries().map((s) => ({ ...s, pts: s.pts.filter((p) => p[0] >= from) })).filter((s) => s.pts.length);
    const box = $("#history-chart");
    [HW, HH] = fit(box, 0.4, 260, 380);
    if (!series.length) { box.innerHTML = '<p class="loading">No data for this selection.</p>'; return; }
    let lo = Infinity, hi = -Infinity;
    series.forEach((s) => s.pts.forEach(([, v]) => { if (v < lo) lo = v; if (v > hi) hi = v; }));
    const pad = (hi - lo) * 0.06 || 1; lo -= pad; hi += pad;
    const t0 = new Date(from + "T00:00:00Z").getTime(), t1 = new Date(last + "T00:00:00Z").getTime();
    const x = (d) => HM.l + (HW - HM.l - HM.r) * (new Date(d + "T00:00:00Z").getTime() - t0) / (t1 - t0 || 1);
    const y = (v) => HM.t + (HH - HM.t - HM.b) * (1 - (v - lo) / (hi - lo));
    const step = niceStep(hi - lo, 6);
    let g = '<g class="grid">', ax = '<g class="axis">';
    for (let v = Math.ceil(lo / step) * step; v <= hi; v += step) {
      g += `<line x1="${HM.l}" x2="${HW - HM.r}" y1="${y(v)}" y2="${y(v)}"/>`;
      ax += `<text x="${HM.l - 8}" y="${y(v) + 4}" text-anchor="end">${unitBp ? Math.round(v) : +v.toFixed(2) + "%"}</text>`;
    }
    const y0 = +from.slice(0, 4), y1 = +last.slice(0, 4), every = Math.max(1, Math.ceil((y1 - y0) / (HW < 600 ? 4 : 12)));
    for (let yr = y0 + 1; yr <= y1; yr += 1) {
      if ((yr - y0) % every) continue;
      const d = `${yr}-01-01`; if (d < from) continue;
      g += `<line x1="${x(d)}" x2="${x(d)}" y1="${HM.t}" y2="${HH - HM.b}"/>`;
      ax += `<text x="${x(d)}" y="${HH - 9}" text-anchor="middle">${yr}</text>`;
    }
    if (state.histRange === "1y") {
      ax = ax.replace(/<text x="[^"]*" y="[^"]*" text-anchor="middle">\d{4}<\/text>/g, "");
      for (let i = 0; i < 12; i += 2) { const d = shiftDate(from, i * 30.5 + 15); ax += `<text x="${x(d)}" y="${HH - 9}" text-anchor="middle">${fmtDate(d, { month: "short", year: "2-digit" })}</text>`; }
    }
    g += "</g>"; ax += "</g>";
    const zero = lo < 0 && hi > 0 ? `<line class="zero" x1="${HM.l}" x2="${HW - HM.r}" y1="${y(0)}" y2="${y(0)}"/>` : "";
    let ev = "";
    for (const [d, label] of EVENTS) {
      if (d < from) continue;
      ev += `<g class="ev"><line x1="${x(d)}" x2="${x(d)}" y1="${HM.t}" y2="${HH - HM.b}" stroke="var(--border-2)" stroke-dasharray="2 3"/><title>${esc(label)} (${fmtDate(d)})</title></g>`;
    }
    const lines = series.map((s) => `<path class="line" stroke="${color(s.id)}" stroke-width="1.8" d="${s.pts.map((p, i) => (i ? "L" : "M") + x(p[0]).toFixed(1) + "," + y(p[1]).toFixed(1)).join("")}"/>`).join("");
    const hLabels = endLabels(series.map((s) => { const p = s.pts[s.pts.length - 1]; return { x: x(p[0]), y: y(p[1]), text: TABLE[s.id], col: color(s.id) }; }), HM.t, HH - HM.b);
    box.innerHTML = `<svg viewBox="0 0 ${HW} ${HH}" role="img" aria-label="History chart">${g}${zero}${ev}${ax}${lines}${hLabels}
      <line class="cross" id="h-cross" y1="${HM.t}" y2="${HH - HM.b}" x1="${HM.l}" x2="${HM.l}" visibility="hidden"/><g id="h-dots"></g>
      <rect class="hit" x="${HM.l}" y="${HM.t}" width="${HW - HM.l - HM.r}" height="${HH - HM.t - HM.b}"/></svg><div class="tip" id="h-tip"></div>`;
    $("#history-legend").innerHTML = (EVENTS.some(([d]) => d >= from) ? '<span><i class="dash" style="--c:var(--text-3)"></i>Fed and ECB turning points (hover)</span>' : "");

    const svg = $("svg", box), tip = $("#h-tip"), cross = $("#h-cross"), dots = $("#h-dots");
    const all = [...new Set(series.flatMap((s) => s.pts.map((p) => p[0])))].sort();
    const at = (e) => { const r = svg.getBoundingClientRect(), px = (e.clientX - r.left) * HW / r.width, tt = t0 + (px - HM.l) / (HW - HM.l - HM.r) * (t1 - t0);
      const iso = new Date(tt).toISOString().slice(0, 10); const i = Math.max(0, idxOnOrBefore(all, iso)); return all[i]; };
    svg.addEventListener("pointermove", (e) => {
      const d = at(e); if (!d) return;
      cross.setAttribute("x1", x(d)); cross.setAttribute("x2", x(d)); cross.setAttribute("visibility", "visible");
      let rows = "", dd = "";
      for (const s of series) {
        const i = idxOnOrBefore(s.pts.map((p) => p[0]), d); if (i < 0) continue;
        const v = s.pts[i][1];
        dd += `<circle class="pt" r="3.5" fill="${color(s.id)}" cx="${x(s.pts[i][0])}" cy="${y(v)}"/>`;
        const own = s.pts[i][0] !== d ? ` (${day(s.pts[i][0])})` : "";
        rows += `<div class="r"><span><i style="--c:${color(s.id)}"></i>${s.label}${own}</span><b>${unitBp ? Math.round(v) + " bp" : fmtPct(v)}</b></div>`;
      }
      const evt = EVENTS.find(([ed]) => Math.abs(daysBetween(ed, d)) <= 3);
      dots.innerHTML = dd;
      tip.innerHTML = `<div class="t">${fmtDate(d)}</div>${rows}${evt ? `<div style="margin-top:4px;color:var(--text-3)">${esc(evt[1])}</div>` : ""}<div style="margin-top:4px;color:var(--text-3)">Click to see the curve that day</div>`;
      tip.classList.add("on");
      const bx = box.getBoundingClientRect(), tx = e.clientX - bx.left;
      tip.style.left = (tx > bx.width / 2 ? tx - tip.offsetWidth - 14 : tx + 14) + "px";
      tip.style.top = Math.max(e.clientY - bx.top - tip.offsetHeight / 2, 0) + "px";
    });
    svg.addEventListener("pointerleave", () => { tip.classList.remove("on"); dots.innerHTML = ""; cross.setAttribute("visibility", "hidden"); });
    svg.addEventListener("click", (e) => {
      const d = at(e); if (!d) return;
      setPlaying(false); state.di = Math.max(0, idxOnOrBefore(union, d)); renderCurve();
      $("#curves").scrollIntoView({ behavior: "smooth", block: "start" });
    });
    const titles = { "2Y": "2-year yield", "10Y": "10-year yield", "30Y": "30-year yield", "2s10s": "2s10s slope (10Y minus 2Y)", "3m10y": "3m10y slope (10Y minus 3M)", spread: "10-year spread over Germany" };
    $("#history-title").textContent = titles[state.histMode] + (unitBp ? ", basis points" : ", percent");
  }

  /* ---------- Wiring ---------- */
  function seg(el, key, cb) {
    $$("button", el).forEach((b) => {
      b.setAttribute("aria-pressed", b.dataset.v === String(state[key]));
      b.addEventListener("click", () => { state[key] = b.dataset.v; $$("button", el).forEach((o) => o.setAttribute("aria-pressed", o === b)); cb(); });
    });
  }

  function chips() {
    const el = $("#curve-chips");
    el.innerHTML = CURVES.filter((id) => data[id]).map((id) => `<button class="chip" data-id="${id}" aria-pressed="${state.on.has(id)}" style="--c:${color(id)}"><i></i>${SHORT[id]}</button>`).join("");
    $$(".chip", el).forEach((b) => b.addEventListener("click", () => {
      const id = b.dataset.id;
      if (state.on.has(id) && state.on.size > 1) state.on.delete(id); else state.on.add(id);
      b.setAttribute("aria-pressed", state.on.has(id));
      curveDomain(); renderCurve(); renderHistory();
    }));
  }

  async function init() {
    await load();
    if (!union.length) { $("#curve-chart").innerHTML = '<p class="loading">Data is being collected. Check back shortly.</p>'; return; }
    note();
    chips();
    curveDomain();
    const slider = $("#curve-slider");
    slider.max = union.length - 1;
    slider.addEventListener("input", () => { setPlaying(false); state.di = +slider.value; renderCurve(); });
    $("#curve-play").addEventListener("click", () => setPlaying(!state.playing));
    $("#curve-start").textContent = fmtDate(union[0], { month: "short", year: "numeric" });
    $("#curve-end").textContent = fmtDate(union[union.length - 1], { month: "short", year: "numeric" });
    seg($("#compare-seg"), "compare", renderCurve);
    seg($("#hist-mode"), "histMode", renderHistory);
    seg($("#hist-range"), "histRange", renderHistory);
    let win = "1d";
    $$("#latest-seg button").forEach((b) => b.addEventListener("click", () => {
      win = b.dataset.v; $$("#latest-seg button").forEach((o) => o.setAttribute("aria-pressed", o === b)); table(win);
    }));
    renderCurve(); table(win); renderHistory();
        let rz, lastW = window.innerWidth;
    window.addEventListener("resize", () => { if (window.innerWidth === lastW) return; lastW = window.innerWidth; clearTimeout(rz); rz = setTimeout(() => { renderCurve(); renderHistory(); }, 150); });
    document.addEventListener("keydown", (e) => {
      if (e.target.closest("input, button, textarea, select")) return;
      if (e.key === "ArrowLeft" || e.key === "ArrowRight") { setPlaying(false); state.di = Math.min(Math.max(state.di + (e.key === "ArrowRight" ? 1 : -1), 0), union.length - 1); renderCurve(); }
    });
  }

  document.addEventListener("DOMContentLoaded", init);
})();
