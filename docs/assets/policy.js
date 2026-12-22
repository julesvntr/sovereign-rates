/* Central banks page: policy-rate tiles and history, curve-implied path, priced change history,
   world table and 2027 calendar. Reads docs/data/policy/*.json. No library: plain SVG. */
(function () {
  "use strict";

  const BANKS = ["fed", "ecb", "boe", "boj"];
  const SHORT = { fed: "Fed", ecb: "ECB", boe: "Bank of England", boj: "Bank of Japan" };
  const COLOR = { fed: "us", ecb: "ea_aaa", boe: "c5", boj: "c4" };
  const CURVE_BANK = { us: "fed", ea_aaa: "ecb" };
  const CURVE_LABEL = { us: "US Treasury curve", ea_aaa: "Euro area AAA curve" };
  const $ = (s, el = document) => el.querySelector(s);
  const $$ = (s, el = document) => [...el.querySelectorAll(s)];
  const css = (name) => getComputedStyle(document.documentElement).getPropertyValue(name).trim();
  const color = (id) => css("--" + (COLOR[id] || id)) || css("--c4");
  const esc = (s) => String(s).replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" })[c]);
  const fmtDate = (iso, opts = { day: "numeric", month: "short", year: "numeric" }) =>
    new Date(iso + "T12:00:00Z").toLocaleDateString("en-GB", { ...opts, timeZone: "UTC" });
  const fmtPct = (v, d = 2) => (v == null ? "n/a" : (v < 0 ? "−" : "") + Math.abs(v).toFixed(d) + "%");
  const sign = (v) => (v > 0 ? "+" : v < 0 ? "−" : "±");
  const fmtBp = (v) => (v == null ? "n/a" : sign(Math.round(v)) + Math.abs(Math.round(v)) + " bp");
  const today = new Date().toISOString().slice(0, 10);
  const shiftDate = (iso, days) => { const d = new Date(iso + "T12:00:00Z"); d.setUTCDate(d.getUTCDate() + days); return d.toISOString().slice(0, 10); };
  const addMonths = (iso, m) => { const d = new Date(iso + "T12:00:00Z"); d.setUTCMonth(d.getUTCMonth() + m); return d.toISOString().slice(0, 10); };
  const t = (iso) => Date.parse(iso + "T00:00:00Z");
  const niceStep = (span, target) => { const raw = span / target, p = Math.pow(10, Math.floor(Math.log10(raw))); return [1, 2, 2.5, 5, 10].map((m) => m * p).find((s) => s >= raw); };
  const fit = (el, ratio, min, max) => { const w = Math.max(320, el.clientWidth || 900); return [w, Math.round(Math.min(max, Math.max(min, w * ratio)))]; };
  const RANGE_DAYS = { "3y": 1096, "5y": 1826, "10y": 3653 };

  let P = {}, world = null, fwd = null, meet = null;
  const state = { on: new Set(BANKS), range: "10y", curve: "us", phRange: "max", region: "all", sort: "size", open: null };

  async function load() {
    const get = (p) => fetch(p, { cache: "no-cache" }).then((r) => (r.ok ? r.json() : null)).catch(() => null);
    const [f, e, b, j, w, fw, m, dec] = await Promise.all(["fed", "ecb", "boe", "boj", "world", "forwards", "meetings", "decisions"].map((n) => get(`data/policy/${n}.json`)));
    [["fed", f], ["ecb", e], ["boe", b], ["boj", j]].forEach(([k, v]) => { if (v && v.series) P[k] = v; });
    world = w; fwd = fw; meet = m;
    addDecisions((dec && dec.decisions) || []);
    BANKS.forEach((k) => { if (!P[k]) state.on.delete(k); });
  }

  // Decisions entered by hand (decisions.json), used only while the source file stops before their effective date.
  function addDecisions(list) {
    for (const d of list) {
      const doc = d.bank && P[d.bank], eco = world && world.economies && world.economies.find((x) => x.code === d.code);
      if (doc) { const s = doc.series[doc.headline]; if (s.last_obs < d.effective) { s.steps.push([d.effective, d.rate]); doc.decision = d; } }
      if (eco && eco.last_obs < d.effective && d.effective <= today) Object.assign(eco, { steps: [...eco.steps, [d.effective, d.rate]], latest: d.rate, last_change: d.effective, last_obs: d.effective, decision: d });
    }
  }
  // An announced move that is not in force yet.
  const pending = (bank) => { const d = P[bank] && P[bank].decision; return d && d.effective > today ? d : null; };

  // Level in force on a date from change points; null inside a period without a policy rate.
  function levelOn(steps, iso) {
    let out = null;
    for (const [d, v] of steps) { if (d > iso) break; out = v; }
    return out;
  }
  const headSteps = (k) => P[k].series[P[k].headline].steps;
  // Policy rate used as the anchor of a path: midpoint of the Fed range, DFR for the ECB.
  function anchorOn(bank, iso) {
    if (!P[bank]) return null;
    if (bank === "fed") {
      const lo = levelOn(P.fed.series.lower.steps, iso), hi = levelOn(P.fed.series.upper.steps, iso);
      return lo == null || hi == null ? null : (lo + hi) / 2;
    }
    return levelOn(headSteps(bank), iso);
  }
  function levelText(bank, iso = today) {
    if (bank === "fed") {
      const lo = levelOn(P.fed.series.lower.steps, iso), hi = levelOn(P.fed.series.upper.steps, iso);
      return `${lo.toFixed(2)}<small>-</small>${hi.toFixed(2)}<small>%</small>`;
    }
    return `${levelOn(headSteps(bank), iso).toFixed(2)}<small>%</small>`;
  }
  function lastMove(bank) {
    const s = headSteps(bank).filter((x) => x[0] <= today);
    if (s.length < 2) return null;
    const [d, v] = s[s.length - 1], prev = s[s.length - 2][1];
    return { date: d, bp: (v - prev) * 100 };
  }
  const meetingsOf = (bank) => ((meet && meet.banks.find((b) => b.id === bank)) || { meetings: [] }).meetings.filter((m) => m.decision !== false);
  const nextMeeting = (bank) => meetingsOf(bank).find((m) => m.date >= today);

  /* ---------- Tiles ---------- */
  function tiles() {
    const out = [];
    for (const k of BANKS) {
      if (!P[k]) continue;
      const mv = lastMove(k), nx = nextMeeting(k), pe = pending(k);
      const priced = pricedChange(Object.keys(CURVE_BANK).find((c) => CURVE_BANK[c] === k), 4);
      out.push(`<div class="tile"><div class="lbl">${SHORT[k]}</div>
        <div class="val">${levelText(k)}</div>
        <div class="chg">${mv ? `<span>Last move ${fmtBp(mv.bp)}, ${fmtDate(mv.date, { month: "short", year: "numeric" })}</span>` : ""}</div>
        <div class="note">${pe ? `${fmtPct(pe.rate)} from ${fmtDate(pe.effective, { day: "numeric", month: "short" })}, decided ${fmtDate(pe.decided, { day: "numeric", month: "short" })}. ` : ""}${nx ? `Next decision ${fmtDate(nx.date, { day: "numeric", month: "short" })}` : ""}${priced != null ? `; 12m curve-implied ${fmtBp(priced)}` : ""}</div></div>`);
    }
    $("#pol-tiles").innerHTML = out.join("");
    const obs = BANKS.filter((k) => P[k]).map((k) => P[k].series[P[k].headline].last_obs).sort();
    $("#pol-asof").innerHTML = obs.length ? `Rates in force on <b>${fmtDate(obs[obs.length - 1])}</b>, from the New York Fed, the ECB, the Bank of England and the BIS. Updated every weekday.${BANKS.filter((k) => P[k] && P[k].decision && !pending(k)).map((k) => ` ${SHORT[k]}: ${fmtPct(P[k].decision.rate)} since ${fmtDate(P[k].decision.effective, { day: "numeric", month: "short" })}, from its <a href="${esc(P[k].decision.source_url)}">statement</a>, not yet in the source file.`).join("")}` : "Policy-rate files not available yet.";
  }

  // Priced change in bp between the forward starting at index k (in quarters) and the spot 3-month rate, latest date.
  function pricedChange(curve, k, i) {
    if (!fwd || !curve || !fwd.curves[curve]) return null;
    const c = fwd.curves[curve], row = c.values[i == null ? c.values.length - 1 : i];
    return row && row[k] != null && row[0] != null ? (row[k] - row[0]) * 100 : null;
  }

  /* ---------- Generic time chart ---------- */
  const M = { l: 46, r: 46, t: 14, b: 30 };
  const TAG = { fed: "Fed", ecb: "ECB", boe: "BoE", boj: "BoJ" };
  // Direct labels at the right end of each series, nudged apart so they never overlap.
  function endLabels(items, top, bottom) {
    const gap = 13, L = items.filter((d) => isFinite(d.y)).sort((a, b) => a.y - b.y);
    L.forEach((d, i) => { d.ly = Math.max(d.y, top + 4, i ? L[i - 1].ly + gap : -Infinity); });
    for (let i = L.length - 1; i >= 0; i--) { const lim = i === L.length - 1 ? bottom : L[i + 1].ly - gap; if (L[i].ly > lim) L[i].ly = lim; }
    return L.map((d) => `<text class="end-label" x="${d.x + 6}" y="${(d.ly + 4).toFixed(1)}" fill="${d.col}">${esc(d.text)}</text>`).join("");
  }
  function timeAxes(W, H, x0, x1, y0, y1, opts = {}) {
    const X = (ms) => M.l + (W - M.l - M.r) * (ms - x0) / (x1 - x0 || 1);
    const Y = (v) => M.t + (H - M.t - M.b) * (1 - (v - y0) / (y1 - y0 || 1));
    let g = '<g class="grid">';
    const st = niceStep(y1 - y0, 5);
    for (let v = Math.ceil(y0 / st) * st; v <= y1 + 1e-9; v += st) g += `<line x1="${M.l}" x2="${W - M.r}" y1="${Y(v).toFixed(1)}" y2="${Y(v).toFixed(1)}"/>`;
    g += '</g><g class="axis">';
    for (let v = Math.ceil(y0 / st) * st; v <= y1 + 1e-9; v += st)
      g += `<text x="${M.l - 8}" y="${Y(v) + 4}" text-anchor="end">${opts.yFmt ? opts.yFmt(v) : +v.toFixed(2)}</text>`;
    const years = (x1 - x0) / 3.156e10;
    if (opts.months) {
      const d = new Date(x0); d.setUTCDate(1); d.setUTCMonth(d.getUTCMonth() + 1);
      const every = (W < 560 ? 6 : 3);
      for (; d.getTime() <= x1; d.setUTCMonth(d.getUTCMonth() + 1)) {
        if (d.getUTCMonth() % every) continue;
        const x = X(d.getTime());
        const lab = d.getUTCMonth() === 0 ? String(d.getUTCFullYear()) : d.toLocaleDateString("en-GB", { month: "short", timeZone: "UTC" });
        g += `<text x="${x}" y="${H - 8}" text-anchor="middle"${d.getUTCMonth() === 0 ? ' font-weight="650"' : ""}>${lab}</text>`;
      }
    } else {
      const stepY = years > 12 ? 3 : years > 6 ? 2 : 1;
      for (let y = new Date(x0).getUTCFullYear() + 1; y <= new Date(x1).getUTCFullYear(); y++) {
        if (y % stepY) continue;
        g += `<text x="${X(Date.UTC(y, 0, 1))}" y="${H - 8}" text-anchor="middle">${y}</text>`;
      }
    }
    g += "</g>";
    if (y0 < 0 && y1 > 0) g += `<line class="zero" x1="${M.l}" x2="${W - M.r}" y1="${Y(0)}" y2="${Y(0)}"/>`;
    return { X, Y, g };
  }
  // Step path from change points between two dates.
  function stepPath(steps, from, to, X, Y) {
    let d = "", cur = levelOn(steps, from);
    if (cur != null) d = `M${X(t(from)).toFixed(1)},${Y(cur).toFixed(1)}`;
    for (const [dt, v] of steps) {
      if (dt <= from || dt > to) continue;
      const x = X(t(dt)).toFixed(1);
      if (v == null) d += cur == null ? "" : `H${x}`;
      else d += d && cur != null ? `H${x}V${Y(v).toFixed(1)}` : `M${x},${Y(v).toFixed(1)}`;
      cur = v;
    }
    if (d && cur != null) d += `H${X(t(to)).toFixed(1)}`;
    return d;
  }
  function tooltip(chart) {
    let tip = $(".tip", chart);
    if (!tip) { tip = document.createElement("div"); tip.className = "tip"; chart.appendChild(tip); }
    return tip;
  }
  function placeTip(chart, tip, px, py, html) {
    tip.innerHTML = html; tip.classList.add("on");
    const w = tip.offsetWidth, cw = chart.clientWidth;
    tip.style.left = Math.min(cw - w - 4, Math.max(4, px + 14)) + "px";
    tip.style.top = Math.max(0, py - 10) + "px";
  }
  function bindHover(chart, svg, W, x0, x1, onMove) {
    const tip = tooltip(chart);
    const move = (ev) => {
      const r = svg.getBoundingClientRect(), px = (ev.clientX - r.left) * (W / r.width);
      const ms = x0 + (x1 - x0) * Math.min(1, Math.max(0, (px - M.l) / (W - M.l - M.r)));
      const res = onMove(new Date(ms).toISOString().slice(0, 10), px);
      if (!res) { tip.classList.remove("on"); return; }
      const cross = $(".cross", svg); cross.setAttribute("x1", res.x); cross.setAttribute("x2", res.x); cross.style.display = "";
      placeTip(chart, tip, (res.x / W) * r.width, ev.clientY - r.top, res.html);
    };
    svg.addEventListener("pointermove", move);
    svg.addEventListener("pointerleave", () => { tip.classList.remove("on"); const c = $(".cross", svg); if (c) c.style.display = "none"; });
  }

  /* ---------- Policy rate history ---------- */
  function renderRates() {
    const chart = $("#rate-chart");
    const banks = BANKS.filter((k) => state.on.has(k));
    if (!banks.length) { chart.innerHTML = '<p class="loading">Pick at least one central bank.</p>'; return; }
    const [W, H] = fit(chart, 0.42, 260, 400);
    const to = today, from = state.range === "max" ? "2008-01-01" : shiftDate(to, -RANGE_DAYS[state.range]);
    let lo = Infinity, hi = -Infinity;
    for (const k of banks) {
      const ser = k === "fed" ? [P.fed.series.lower.steps, P.fed.series.upper.steps] : [headSteps(k)];
      for (const s of ser) { const first = levelOn(s, from); for (const [d, v] of s) if (v != null && (d >= from || v === first)) { lo = Math.min(lo, v); hi = Math.max(hi, v); } }
    }
    lo = Math.min(0, Math.floor(lo * 2) / 2); hi = Math.ceil((hi + 0.1) * 2) / 2;
    const { X, Y, g } = timeAxes(W, H, t(from), t(to), lo, hi, { yFmt: (v) => v + "%" });
    let body = "";
    if (banks.includes("fed")) {
      const up = stepPath(P.fed.series.upper.steps, from, to, X, Y), low = stepPath(P.fed.series.lower.steps, from, to, X, Y);
      // band: points of the upper path, then the lower path backwards, as one polygon
      const pts = (s) => { const out = []; let x = 0, y = 0; for (const seg of s.match(/[MLHV][^MLHV]*/g)) { const c = seg[0], n = seg.slice(1).split(",").map(Number); if (c === "M" || c === "L") { x = n[0]; y = n[1]; } else if (c === "H") x = n[0]; else y = n[0]; out.push([x, y]); } return out; };
      const pu = pts(up), pl = pts(low).reverse();
      body += `<polygon points="${[...pu, ...pl].map((p) => p.join(",")).join(" ")}" fill="${color("fed")}" opacity=".18"/>`;
      body += `<path class="line" d="${up}" stroke="${color("fed")}" stroke-width="1.6"/><path class="line" d="${low}" stroke="${color("fed")}" stroke-width="1.6"/>`;
    }
    for (const k of banks) if (k !== "fed") body += `<path class="line" d="${stepPath(headSteps(k), from, to, X, Y)}" stroke="${color(k)}"/>`;
    body += endLabels(banks.map((k) => ({ x: X(t(to)), y: Y(k === "fed" ? levelOn(midSteps(), to) : levelOn(headSteps(k), to)), text: TAG[k], col: color(k) })), M.t, H - M.b);
    chart.innerHTML = `<svg viewBox="0 0 ${W} ${H}" role="img" aria-label="Policy rates over time">${g}${body}<line class="cross" y1="${M.t}" y2="${H - M.b}" style="display:none"/><rect class="hit" x="${M.l}" y="0" width="${W - M.l - M.r}" height="${H}"/></svg>`;
    $("#rate-legend").innerHTML = banks.map((k) => `<span><i style="--c:${color(k)}"></i>${esc(P[k].headline_label)}${k === "fed" ? " (band)" : ""}</span>`).join("");
    bindHover(chart, $("svg", chart), W, t(from), t(to), (iso) => {
      const rows = banks.map((k) => `<div class="r"><span><i style="--c:${color(k)}"></i>${SHORT[k]}</span><b>${k === "fed" ? levelText("fed", iso).replace(/<small>%?<\/small>/g, (m) => (m.includes("%") ? "%" : "-")) : levelOn(headSteps(k), iso) == null ? "no policy rate" : fmtPct(levelOn(headSteps(k), iso))}</b></div>`);
      return { x: X(t(iso)), html: `<div class="t">${fmtDate(iso)}</div>${rows.join("")}` };
    });
    $("#rate-foot").innerHTML = BANKS.filter((k) => P[k]).map((k) => `${SHORT[k]}: ${esc(P[k].attribution || P[k].source)}`).join(". ") + "." + (state.on.has("boj") ? " Bank of Japan: no policy rate from 4 April 2013 to 20 September 2016 in the BIS series, when it targeted the monetary base; the line is interrupted." : "");
  }

  /* ---------- Implied path ---------- */
  function pathAt(curve, i) {
    const c = fwd.curves[curve], row = c.values[i], date = c.dates[i];
    const anchor = anchorOn(CURVE_BANK[curve], date);
    if (anchor == null || !row) return null;
    return { date, anchor, steps: fwd.starts_months.map((m, k) => ({ from: addMonths(date, m), to: addMonths(date, m + 3), v: anchor + row[k] - row[0] })) };
  }
  // Three-month forward starting on a given day, linear between the two quarterly forwards around it.
  function forwardFrom(path, day) {
    const i = path.steps.findIndex((q) => q.from <= day && day < q.to);
    if (i < 0) return null;
    const a = path.steps[i], b = path.steps[i + 1];
    return { v: b ? a.v + (b.v - a.v) * (t(day) - t(a.from)) / (t(b.from) - t(a.from)) : a.v };
  }
  function idxBefore(dates, iso) { let ans = -1; for (let i = 0; i < dates.length; i++) { if (dates[i] <= iso) ans = i; else break; } return ans; }

  function renderPath() {
    const chart = $("#path-chart");
    if (!fwd || !fwd.curves[state.curve] || !P[CURVE_BANK[state.curve]]) { chart.innerHTML = '<p class="loading">Forwards or policy rates not available yet.</p>'; $("#path-table").innerHTML = ""; return; }
    const c = fwd.curves[state.curve], bank = CURVE_BANK[state.curve];
    const last = c.dates.length - 1;
    const paths = [
      { p: pathAt(state.curve, last), label: "Latest", ghost: false },
      { p: pathAt(state.curve, idxBefore(c.dates, shiftDate(c.dates[last], -30))), label: "1 month ago", ghost: true, op: 0.75 },
      { p: pathAt(state.curve, idxBefore(c.dates, shiftDate(c.dates[last], -91))), label: "3 months ago", ghost: true, op: 0.45 },
    ].filter((x) => x.p);
    const cur = paths[0].p;
    const [W, H] = fit(chart, 0.4, 260, 380);
    const x0 = t(shiftDate(cur.date, -95)), x1 = t(addMonths(cur.date, 27));
    let lo = Infinity, hi = -Infinity;
    for (const { p } of paths) for (const s of p.steps) { lo = Math.min(lo, s.v, p.anchor); hi = Math.max(hi, s.v, p.anchor); }
    const pad = Math.max(0.15, (hi - lo) * 0.15);
    lo = Math.floor((lo - pad) * 4) / 4; hi = Math.ceil((hi + pad) * 4) / 4;
    const { X, Y, g } = timeAxes(W, H, x0, x1, lo, hi, { months: true, yFmt: (v) => v.toFixed(2) + "%" });
    const col = color(bank);
    let body = "";
    // scheduled meetings
    for (const m of meetingsOf(bank)) {
      const ms = t(m.date); if (ms < x0 || ms > x1) continue;
      body += `<line x1="${X(ms)}" x2="${X(ms)}" y1="${H - M.b}" y2="${H - M.b - 7}" stroke="${css("--text-3")}" stroke-width="1.5"/>`;
    }
    body += `<line x1="${X(t(cur.date))}" x2="${X(t(cur.date))}" y1="${M.t}" y2="${H - M.b}" stroke="${css("--border-2")}" stroke-dasharray="2 3"/>`;
    body += `<text x="${X(t(cur.date)) + 4}" y="${M.t + 10}" class="lab">${fmtDate(cur.date, { day: "numeric", month: "short" })}</text>`;
    // policy rate history over the window and flat after
    body += `<path d="${stepPath(bank === "fed" ? midSteps() : headSteps(bank), new Date(x0).toISOString().slice(0, 10), cur.date, X, Y)}" fill="none" stroke="${col}" stroke-width="2.4"/>`;
    for (const { p, ghost, op } of paths.slice().reverse()) {
      let d = "";
      for (const s of p.steps) d += `${d ? "L" : "M"}${X(t(s.from)).toFixed(1)},${Y(s.v).toFixed(1)}H${X(t(s.to)).toFixed(1)}`;
      body += ghost ? `<path d="${d}" fill="none" stroke="${col}" stroke-width="1.5" stroke-dasharray="5 4" opacity="${op}"/>` : `<path d="${d}" fill="none" stroke="${col}" stroke-width="2.6" stroke-linejoin="round"/>`;
    }
    body += `<line x1="${X(t(cur.date))}" x2="${W - M.r}" y1="${Y(cur.anchor)}" y2="${Y(cur.anchor)}" stroke="${css("--text-3")}" stroke-dasharray="1 4" stroke-width="1.5"/>`;
    chart.innerHTML = `<svg viewBox="0 0 ${W} ${H}" role="img" aria-label="Rate path implied by the curve">${g}${body}<line class="cross" y1="${M.t}" y2="${H - M.b}" style="display:none"/><rect class="hit" x="${M.l}" y="0" width="${W - M.l - M.r}" height="${H}"/></svg>`;
    $("#path-title").textContent = `${SHORT[bank]} rate path implied by the ${CURVE_LABEL[state.curve]}, ${fmtDate(cur.date)}`;
    $("#path-legend").innerHTML = `<span><i style="--c:${col}"></i>Policy rate${bank === "fed" ? " (range midpoint)" : ""} and latest path</span>` +
      paths.slice(1).map((x) => `<span><i class="dash" style="--c:${col};opacity:${x.op}"></i>${x.label}</span>`).join("");
    bindHover(chart, $("svg", chart), W, x0, x1, (iso) => {
      if (iso < cur.date) { const v = anchorOn(bank, iso); return v == null ? null : { x: X(t(iso)), html: `<div class="t">${fmtDate(iso)}</div><div class="r"><span>Policy rate</span><b>${fmtPct(v)}</b></div>` }; }
      const rows = paths.map(({ p, label }) => { const s = p.steps.find((q) => q.from <= iso && iso < q.to) || (iso >= p.steps[p.steps.length - 1].to ? null : p.steps[0]); return s ? `<div class="r"><span>${label}</span><b>${fmtPct(s.v)}</b></div>` : ""; });
      return { x: X(t(iso)), html: `<div class="t">Quarter including ${fmtDate(iso, { day: "numeric", month: "short", year: "numeric" })}</div>${rows.join("")}` };
    });
    // meeting table
    const rows = meetingsOf(bank).filter((m) => m.date >= cur.date && m.date < cur.steps[cur.steps.length - 1].to).map((m) => {
      const s = forwardFrom(cur, shiftDate(m.date, 1));
      if (!s) return "";
      const chg = (s.v - cur.anchor) * 100;
      return `<tr><th>${fmtDate(m.date, { weekday: "short", day: "numeric", month: "short", year: "numeric" })}${m.projections ? ' <span class="pill">Projections</span>' : ""}</th><td>${fmtPct(s.v)}</td><td class="${chg > 0.5 ? "up" : chg < -0.5 ? "down" : ""}">${fmtBp(chg)}</td><td>${(chg / 25 > 0 ? "+" : chg / 25 < 0 ? "−" : "") + Math.abs(chg / 25).toFixed(1)}</td></tr>`;
    }).join("");
    $("#path-table").innerHTML = rows ? `<table class="data"><thead><tr><th>${SHORT[bank]} decision</th><th>Three months after it, implied</th><th>vs today</th><th>25 bp moves</th></tr></thead><tbody>${rows}</tbody></table>
      <p class="chart-foot">Average rate implied for the three months that start the day after each decision, anchored on today's ${bank === "fed" ? "target-range midpoint" : "deposit facility rate"} of ${fmtPct(cur.anchor)}. A reading includes later decisions inside its three months, so rows are not the odds of one meeting; read from government curves, not OIS.${pending(bank) ? ` The move to ${fmtPct(pending(bank).rate)} decided on ${fmtDate(pending(bank).decided, { day: "numeric", month: "long" })} takes effect on ${fmtDate(pending(bank).effective, { day: "numeric", month: "long" })}: until then the path starts from the old rate and reads about ${Math.round((pending(bank).rate - cur.anchor) * 100)} bp too low.` : ""}</p>` : "";
  }
  function midSteps() {
    const ds = [...new Set([...P.fed.series.lower.steps, ...P.fed.series.upper.steps].map((s) => s[0]))].sort();
    return ds.map((d) => [d, (levelOn(P.fed.series.lower.steps, d) + levelOn(P.fed.series.upper.steps, d)) / 2]);
  }

  /* ---------- Priced change history ---------- */
  function renderPriced() {
    const chart = $("#ph-chart");
    if (!fwd) { chart.innerHTML = '<p class="loading">Forwards not available yet.</p>'; return; }
    const curves = Object.keys(fwd.curves).filter((c) => CURVE_BANK[c]);
    const last = curves.map((c) => fwd.curves[c].dates.slice(-1)[0]).sort().pop();
    const from = state.phRange === "max" ? "2008-01-01" : shiftDate(last, -RANGE_DAYS[state.phRange]);
    const [W, H] = fit(chart, 0.38, 240, 360);
    const series = curves.map((c) => { const f = fwd.curves[c]; const pts = []; f.dates.forEach((d, i) => { if (d >= from) pts.push([d, (f.values[i][4] - f.values[i][0]) * 100]); }); return { c, pts }; });
    let lo = 0, hi = 0;
    for (const s of series) for (const [, v] of s.pts) { lo = Math.min(lo, v); hi = Math.max(hi, v); }
    const st = niceStep(hi - lo, 5); lo = Math.floor(lo / st) * st; hi = Math.ceil(hi / st) * st;
    const { X, Y, g } = timeAxes(W, H, t(from), t(last), lo, hi, { yFmt: (v) => (v > 0 ? "+" : "") + v });
    let body = "";
    for (const s of series) body += `<path class="line" d="${s.pts.map(([d, v], i) => (i ? "L" : "M") + X(t(d)).toFixed(1) + "," + Y(v).toFixed(1)).join("")}" stroke="${color(CURVE_BANK[s.c])}" stroke-width="1.8"/>`;
    body += endLabels(series.filter((s) => s.pts.length).map((s) => { const [d, v] = s.pts[s.pts.length - 1]; return { x: X(t(d)), y: Y(v), text: s.c === "us" ? "US" : "EA AAA", col: color(CURVE_BANK[s.c]) }; }), M.t, H - M.b);
    chart.innerHTML = `<svg viewBox="0 0 ${W} ${H}" role="img" aria-label="Priced change over the next twelve months">${g}${body}<line class="cross" y1="${M.t}" y2="${H - M.b}" style="display:none"/><rect class="hit" x="${M.l}" y="0" width="${W - M.l - M.r}" height="${H}"/></svg>`;
    $("#ph-legend").innerHTML = series.map((s) => `<span><i style="--c:${color(CURVE_BANK[s.c])}"></i>${CURVE_LABEL[s.c]} (${SHORT[CURVE_BANK[s.c]]})</span>`).join("");
    bindHover(chart, $("svg", chart), W, t(from), t(last), (iso) => {
      const rows = series.map((s) => { let v = null, d = null; for (const [dd, vv] of s.pts) { if (dd > iso) break; v = vv; d = dd; } return v == null ? "" : `<div class="r"><span><i style="--c:${color(CURVE_BANK[s.c])}"></i>${SHORT[CURVE_BANK[s.c]]} (${fmtDate(d, { day: "numeric", month: "short" })})</span><b>${fmtBp(v)}</b></div>`; });
      return { x: X(t(iso)), html: `<div class="t">${fmtDate(iso, { month: "short", year: "numeric" })}</div>${rows.join("")}` };
    });
  }

  /* ---------- World table ---------- */
  function spark(steps, w = 92, h = 24) {
    const from = "2020-01-01", x0 = t(from), x1 = t(today);
    const vals = [levelOn(steps, from), ...steps.filter((s) => s[0] > from).map((s) => s[1])].filter((v) => v != null);
    if (!vals.length) return "";
    let lo = Math.min(...vals), hi = Math.max(...vals); if (hi - lo < 0.5) { const m = (hi + lo) / 2; lo = m - 0.25; hi = m + 0.25; }
    const X = (ms) => 1 + (w - 2) * (ms - x0) / (x1 - x0), Y = (v) => 2 + (h - 4) * (1 - (v - lo) / (hi - lo));
    return `<svg class="spark" viewBox="0 0 ${w} ${h}" width="${w}" height="${h}" aria-hidden="true"><path d="${stepPath(steps, from, today, X, Y)}" fill="none" stroke="var(--accent)" stroke-width="1.5"/></svg>`;
  }
  // History of one economy since 2008: step chart and the moves of the last two years.
  function detail(r) {
    const W = Math.max(300, Math.min(1060, ($("#world-table").clientWidth || 900) - 30)), H = Math.round(Math.max(170, Math.min(240, W * 0.26)));
    const from = r.steps[0][0], to = r.ended ? r.last_obs : today;
    const vals = r.steps.map((x) => x[1]).filter((v) => v != null);
    let lo = Math.min(0, ...vals), hi = Math.max(...vals);
    const st = niceStep(hi - lo || 1, 4); lo = Math.floor(lo / st) * st; hi = Math.ceil((hi + st * 0.2) / st) * st;
    const { X, Y, g } = timeAxes(W, H, t(from), t(to), lo, hi, { yFmt: (v) => +v.toFixed(2) + "%" });
    const moves = r.steps.slice(1).map((x, i) => ({ d: x[0], v: x[1], bp: (x[1] - r.steps[i][1]) * 100 })).filter((m) => m.v != null && m.d >= shiftDate(to, -730)).reverse();
    const nx = meet && meet.banks.find((b) => b.code === r.code);
    const next = nx && nx.meetings.find((m) => m.date >= today);
    return `<div class="detail"><div class="chart"><svg viewBox="0 0 ${W} ${H}" role="img" aria-label="${esc(r.economy)} policy rate since ${from.slice(0, 4)}">${g}<path class="line" d="${stepPath(r.steps, from, to, X, Y)}" stroke="var(--accent)" stroke-width="2"/></svg></div>
      <div class="moves"><b>Moves over the last two years</b>${moves.length ? `<ul>${moves.map((m) => `<li><span>${fmtDate(m.d)}</span><span class="${m.bp > 0 ? "up" : "down"}">${fmtBp(m.bp)}</span><span>${fmtPct(m.v)}</span></li>`).join("")}</ul>` : "<p class=\"c\">No change.</p>"}
      ${next ? `<p class="c">Next decision: ${fmtDate(next.date)}.</p>` : ""}<p class="c">${esc(r.rate)}. ${r.origin ? "From the " + esc(r.origin) + " directly." : "Source: BIS."}</p></div></div>`;
  }

  function renderWorld() {
    const el = $("#world-table");
    if (!world || !world.economies) { el.innerHTML = '<p class="loading">World policy rates not available yet.</p>'; return; }
    const ORIGIN = { US: "fed", XM: "ecb", GB: "boe" };
    let rows = world.economies.map((e0, i) => {
      // Fed, ECB and BoE: the central bank's own series is more recent than the weekly BIS update.
      let e = e0;
      const k = ORIGIN[e0.code];
      if (k && P[k]) {
        const steps = (k === "fed" ? midSteps() : headSteps(k)).filter((x) => x[0] <= today), obs = P[k].series[P[k].headline].last_obs;
        if (obs && obs >= e0.last_obs) e = { ...e0, steps, last_obs: obs, latest: steps[steps.length - 1][1], last_change: steps.length > 1 ? steps[steps.length - 1][0] : null, origin: P[k].name };
      }
      const ended = (t(today) - t(e.last_obs)) / 864e5 > 120;
      if (ended) return { ...e, i, ended, chg: null, move: null };
      const yearAgo = levelOn(e.steps, shiftDate(e.last_obs, -365));
      const prev = e.steps.length > 1 ? e.steps[e.steps.length - 2][1] : null;
      return { ...e, i, chg: yearAgo == null ? null : (e.latest - yearAgo) * 100, move: prev == null ? null : (e.latest - prev) * 100 };
    });
    if (state.region !== "all") rows = rows.filter((r) => r.region === state.region);
    const by = { level: (a, b) => b.latest - a.latest, chg: (a, b) => (b.chg ?? -1e9) - (a.chg ?? -1e9), recent: (a, b) => (b.last_change || "").localeCompare(a.last_change || ""), size: (a, b) => a.i - b.i };
    rows.sort(by[state.sort]);
    const stale = (r) => !r.ended && (t(today) - t(r.last_obs)) / 864e5 > 21;
    el.innerHTML = `<table class="data world"><thead><tr><th>Economy</th><th class="hide-sm">Central bank</th><th>Rate</th><th>Last move</th><th>12 months</th><th class="hide-sm">Since 2020</th></tr></thead><tbody>${rows.map((r) => `
      <tr class="eco-row" data-code="${r.code}" tabindex="0" aria-expanded="${state.open === r.code}"><th><span class="eco"><span class="caret" aria-hidden="true">›</span>${esc(r.economy)}</span><span class="c rate-def" title="${esc(r.rate)}">${esc(r.rate)}</span></th>
      <td class="hide-sm" style="text-align:left">${esc(r.bank)}${r.note ? `<span class="c">${esc(r.note)}</span>` : ""}</td>
      <td${r.origin ? ` title="From the ${esc(r.origin)} directly"` : ""}>${r.ended ? `<b>n/a</b><span class="c">series ended ${fmtDate(r.last_obs, { month: "short", year: "numeric" })}</span>` : `<b>${fmtPct(r.latest)}</b><span class="c${stale(r) ? " stale" : ""}">as of ${fmtDate(r.last_obs, { day: "numeric", month: "short", year: "2-digit" })}${stale(r) ? ", stale" : ""}</span>${r.decision ? `<span class="c"><a href="${esc(r.decision.source_url)}">central bank statement</a></span>` : ""}`}</td>
      <td>${r.ended ? "" : r.move == null ? "<span class=\"c\">none since 2008</span>" : `<span class="${r.move > 0 ? "up" : "down"}">${fmtBp(r.move)}</span><span class="c">${fmtDate(r.last_change, { month: "short", year: "numeric" })}</span>`}</td>
      <td class="${r.chg > 0 ? "up" : r.chg < 0 ? "down" : ""}">${r.chg == null ? "n/a" : fmtBp(r.chg)}</td>
      <td class="hide-sm">${spark(r.steps)}</td></tr>${state.open === r.code ? `<tr class="eco-detail"><td colspan="6">${detail(r)}</td></tr>` : ""}`).join("")}</tbody></table>`;
    $$(".eco-row", el).forEach((tr) => {
      const toggle = () => { state.open = state.open === tr.dataset.code ? null : tr.dataset.code; renderWorld(); };
      tr.addEventListener("click", (e) => { if (!e.target.closest("a")) toggle(); });
      tr.addEventListener("keydown", (e) => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); toggle(); } });
    });
    const lastObs = world.economies.filter((e) => !e.decision).map((e) => e.last_obs).sort().pop();
    $("#world-foot").innerHTML = `${world.economies.length} economies. Source: Bank for International Settlements (BIS), central bank policy rates, latest observation ${fmtDate(lastObs)}. Rate definitions follow the <a href="${esc(world.doc_url)}">BIS documentation</a>. United States, euro area and United Kingdom: from the central banks directly when more recent than the BIS. A decision more recent than the BIS file is taken from the central bank's statement when it has been entered by hand (link in the row); others can be missing. An "as of" date marked stale, in red, is more than three weeks old. Click a row for its history.${checkText()}`;
  }

  function checkText() {
    const cs = (world && world.checks) || [];
    if (!cs.length) return "";
    const name = { US: "United States", XM: "euro area", GB: "United Kingdom" };
    return " Cross-check since 2015, BIS against the central banks' own series: " + cs.map((c) =>
      `${name[c.code]} ${c.agree} of ${c.days} days with a BIS value identical${c.timing ? `, ${c.timing} around a change date` : ""}${c.differ ? `, <b>${c.differ} different</b>` : ""}`).join("; ") + ".";
  }

  /* ---------- Calendar ---------- */
  function renderCalendar() {
    const el = $("#calendar-grid");
    if (!meet) { el.innerHTML = '<p class="loading">Calendar not available.</p>'; return; }
    const nextOf = (b) => (b.meetings.find((m) => m.date >= today && m.decision !== false) || {}).date;
    const main = meet.banks.filter((b) => b.group !== "other"), other = meet.banks.filter((b) => b.group === "other");
    el.innerHTML = main.map((b) => {
      const nx = nextOf(b);
      return `<div class="card cal"><h3>${esc(b.name)}</h3><p class="c">${esc(b.tz)}</p><ul>${b.meetings.map((m) => `
        <li class="${m.date < today ? "past" : ""}${m.date === nx ? " next" : ""}"><span>${fmtDate(m.date, { weekday: "short", day: "numeric", month: "short" })}${m.date.slice(0, 4) !== "2027" ? " " + m.date.slice(0, 4) : ""}</span>${m.date === nx ? '<span class="pill on">Next</span>' : ""}${m.projections ? '<span class="pill">Projections</span>' : ""}${m.decision === false ? `<span class="pill">${esc(m.label || "No decision")}</span>` : ""}</li>`).join("")}</ul>
        <p class="c">${esc(b.source_note)} <a href="${esc(b.source_url)}">Official calendar</a></p></div>`;
    }).join("");
    const o = $("#calendar-other");
    if (!o) return;
    o.innerHTML = other.length ? `<div class="table-wrap"><table class="data cal-other"><thead><tr><th>Central bank</th><th>2027 decisions</th></tr></thead><tbody>${other.map((b) => {
      const nx = nextOf(b);
      return `<tr><th>${esc(b.name)}<span class="c">${esc(b.tz)}, <a href="${esc(b.source_url)}">calendar</a></span></th><td><div class="dates">${b.meetings.map((m) =>
        `<span class="d${m.projections ? " proj" : ""}${m.date === nx ? " nx" : ""}${m.date < today ? " past" : ""}" title="${m.projections ? "With projections or a policy report" : ""}">${fmtDate(m.date, { day: "numeric", month: "short" })}</span>`).join("")}</div><span class="c">${esc(b.source_note)}</span></td></tr>`;
    }).join("")}</tbody></table></div><p class="chart-foot">Bold: with new projections or a monetary policy report. Outlined: next decision. ${esc(meet.not_listed || "")}</p>` : "";
  }

  /* ---------- Controls ---------- */
  function seg(id, key, cb) {
    const el = $(id);
    const sync = () => $$("button", el).forEach((b) => b.setAttribute("aria-pressed", String(b.dataset.v === state[key])));
    el.addEventListener("click", (e) => { const b = e.target.closest("button"); if (!b) return; state[key] = b.dataset.v; sync(); cb(); });
    sync();
  }
  function chips() {
    const el = $("#rate-chips");
    el.innerHTML = BANKS.filter((k) => P[k]).map((k) => `<button class="chip" style="--c:${color(k)}" data-k="${k}" aria-pressed="${state.on.has(k)}"><i></i>${SHORT[k]}</button>`).join("");
    el.addEventListener("click", (e) => {
      const b = e.target.closest(".chip"); if (!b) return;
      const k = b.dataset.k; state.on.has(k) ? state.on.delete(k) : state.on.add(k);
      b.setAttribute("aria-pressed", String(state.on.has(k))); renderRates();
    });
  }
  function renderAll() {
    if (Object.keys(P).length) { tiles(); renderRates(); } else { $("#rate-chart").innerHTML = '<p class="loading">Policy-rate files not available yet.</p>'; }
    renderPath(); renderPriced(); renderWorld(); renderCalendar();
  }

  document.addEventListener("DOMContentLoaded", async () => {
    await load();
    chips();
    seg("#rate-range", "range", renderRates);
    seg("#path-curve", "curve", renderPath);
    seg("#ph-range", "phRange", renderPriced);
    seg("#world-region", "region", renderWorld);
    seg("#world-sort", "sort", renderWorld);
    renderAll();
    let rz; window.addEventListener("resize", () => { clearTimeout(rz); rz = setTimeout(renderAll, 150); });
    document.addEventListener("themechange", renderAll);
  });
})();
