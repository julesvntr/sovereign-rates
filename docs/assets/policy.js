/* Central banks page: policy-rate tiles and history, curve-implied path, priced change history,
   world table and 2027 calendar. Reads docs/data/policy/*.json. Drawing helpers: plot.js. */
(function () {
  "use strict";

  const BANKS = ["fed", "ecb", "boe", "boj"];
  const SHORT = { fed: "Fed", ecb: "ECB", boe: "Bank of England", boj: "Bank of Japan" };
  const TAG = { fed: "Fed", ecb: "ECB", boe: "BoE", boj: "BoJ" };
  const CURVE_BANK = { us: "fed", ea_aaa: "ecb" };
  const CURVE_LABEL = { us: "US Treasury curve", ea_aaa: "Euro area AAA curve" };
  const { INK, INK3, MID, CTX, SIG, esc, mobile, T, iso, shift: shiftDate, fmtDate, fmtDay, num, timeTicks, extent, plot, hover, row, reader, seg: tabs, get, width, onResize } = SR;
  const $ = (s, el = document) => el.querySelector(s);
  const $$ = (s, el = document) => [...el.querySelectorAll(s)];
  const fmtPct = (v, d = 2) => (v == null ? "n/a" : num(v, d) + "%");
  const fmtBp = (v) => { if (v == null) return "n/a"; const r = Math.round(v); return (r > 0 ? "+" : r < 0 ? "−" : "±") + Math.abs(r) + " bp"; };
  const today = new Date().toISOString().slice(0, 10);
  const addMonths = (iso, m) => { const d = new Date(iso + "T12:00:00Z"); d.setUTCMonth(d.getUTCMonth() + m); return d.toISOString().slice(0, 10); };
  const RANGE_DAYS = { "3y": 1096, "5y": 1826, "10y": 3653 };

  let P = {}, world = null, fwd = null, meet = null;
  const state = { focus: "fed", range: "10y", curve: "us", phRange: "max", region: "all", sort: "size", open: null };

  async function load() {
    const [f, e, b, j, w, fw, m, dec] = await Promise.all(["fed", "ecb", "boe", "boj", "world", "forwards", "meetings", "decisions"].map((n) => get(`data/policy/${n}.json`)));
    [["fed", f], ["ecb", e], ["boe", b], ["boj", j]].forEach(([k, v]) => { if (v && v.series) P[k] = v; });
    world = w; fwd = fw; meet = m;
    addDecisions((dec && dec.decisions) || []);
    if (!P[state.focus]) state.focus = BANKS.find((k) => P[k]);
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
      return `${lo.toFixed(2)}<small> to </small>${hi.toFixed(2)}<small>%</small>`;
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
        <div class="chg">${mv ? `${fmtBp(mv.bp)}, ${fmtDate(mv.date, { month: "short", year: "numeric" })}` : ""}</div>
        <div class="note">${pe ? `${fmtPct(pe.rate)} from ${fmtDate(pe.effective, { day: "numeric", month: "short" })}, decided ${fmtDate(pe.decided, { day: "numeric", month: "short" })}. ` : ""}${nx ? `Next decision ${fmtDate(nx.date, { day: "numeric", month: "short" })}` : ""}${priced != null ? `. Curve-implied over 12 months ${fmtBp(priced)}` : ""}</div></div>`);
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

  /* ---------- Step lines ---------- */
  // Change points to the corners of a step line between two dates; a null level is a period without a policy rate.
  function corners(steps, from, to) {
    const out = [[T(from), levelOn(steps, from)]];
    for (const [d, v] of steps) if (d > from && d <= to) { out.push([T(d), out[out.length - 1][1]], [T(d), v]); }
    out.push([T(to), out[out.length - 1][1]]);
    return out;
  }
  const known = (pts) => pts.filter((q) => q[1] != null);
  const area = (X, Y, a, b) => `M${a.map((q) => `${X(q[0]).toFixed(1)},${Y(q[1]).toFixed(1)}`).join("L")}L${b.slice().reverse().map((q) => `${X(q[0]).toFixed(1)},${Y(q[1]).toFixed(1)}`).join("L")}Z`;

  /* ---------- Chart 1: policy rates, one bank in red ---------- */
  function renderRates() {
    const box = $("#rate-chart"), banks = BANKS.filter((k) => P[k]), w = width(box), r = 104, to = today, from = state.range === "max" ? "2008-01-01" : shiftDate(to, -RANGE_DAYS[state.range]), x0 = T(from), x1 = T(to);
    const F = P.fed && ["lower", "upper"].map((k) => corners(P.fed.series[k].steps, from, to)), col = (k) => (k === state.focus ? SIG : { fed: "#7d858f", ecb: "#8d949e", boe: "#a9b0b9", boj: "#c3c8cf" }[k]), sw = (k) => (k === state.focus ? 2.3 : 1.5);
    const lines = [];
    for (const k of [...banks.filter((b) => b !== state.focus), state.focus]) {
      const L = { col: col(k), sw: sw(k), fill: k === state.focus };
      if (k === "fed") { const a = levelOn(P.fed.series.lower.steps, to), b = levelOn(P.fed.series.upper.steps, to); lines.push({ ...L, sw: L.sw * 0.7, pts: F[0] }, { ...L, sw: L.sw * 0.7, pts: F[1], tag: `${num(a)}-${num(b)} Fed` }); }
      else lines.push({ ...L, pts: corners(headSteps(k), from, to), tag: `${num(levelOn(headSteps(k), to))} ${TAG[k]}` });
    }
    $("#rate-title").textContent = `${SHORT[state.focus]} in red, the others in grey`;
    const p = plot({ w, h: mobile() ? 260 : 350, x0, x1, y: extent(lines.map((L) => known(L.pts)), 0.05), xt: timeTicks(x0, x1, w - r), r, lines, label: "Policy rates over time",
      under: (X, Y) => (F ? `<path d="${area(X, Y, F[1], F[0])}" fill="${state.focus === "fed" ? "#efd3d0" : "#dfe2e6"}"/>` : "") });
    box.innerHTML = p.svg;
    hover(box, p, (t) => {
      const d = iso(t), lv = banks.map((k) => [k, k === "fed" ? [levelOn(P.fed.series.lower.steps, d), levelOn(P.fed.series.upper.steps, d)] : levelOn(headSteps(k), d)]);
      return { t, dots: lv.map(([k, v]) => [t, Array.isArray(v) ? v[1] : v, col(k)]), html: `<div class="t">${fmtDate(d)}</div>` + lv.map(([k, v]) => row(SHORT[k], Array.isArray(v) ? `${num(v[0])} to ${num(v[1])}%` : v == null ? "no policy rate" : fmtPct(v), col(k))).join("") };
    });
    $("#rate-foot").innerHTML = banks.map((k) => `${SHORT[k]}: ${esc(P[k].attribution || P[k].source)}`).join(". ") + "." + (P.boj ? " Bank of Japan: no policy rate from 4 April 2013 to 20 September 2016 in the BIS series, when it targeted the monetary base; the line is interrupted." : "");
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
    return { v: b ? a.v + (b.v - a.v) * (T(day) - T(a.from)) / (T(b.from) - T(a.from)) : a.v };
  }
  const idxBefore = SR.idx;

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
    const cur = paths[0].p, w = width(chart), r = 92, end = cur.steps[cur.steps.length - 1].to, from = shiftDate(cur.date, -95), x0 = T(from), x1 = T(end), day = T(cur.date);
    const stairs = (q) => q.steps.flatMap((z) => [[T(z.from), z.v], [T(z.to), z.v]]).filter((z) => z[0] <= x1), G = [null, MID, CTX];
    const lines = [...paths.slice(1).map((q, i) => ({ pts: stairs(q.p), col: G[i + 1], sw: 1.5, dash: i ? "2 3" : "5 4" })).reverse(),
      { pts: [[day, cur.anchor], [x1, cur.anchor]], col: INK3, sw: 1, dash: "1 4" },
      { pts: corners(bank === "fed" ? midSteps() : headSteps(bank), from, cur.date), col: INK, sw: 2.2 },
      { pts: stairs(cur), col: SIG, sw: 2.4, tag: `${num(cur.steps[cur.steps.length - 1].v)} implied`, fill: 1 }];
    const p = plot({ w, h: mobile() ? 250 : 330, x0, x1, y: extent(lines.map((L) => known(L.pts)), 0.12), xt: timeTicks(x0, x1, w - r), r, lines, n: 7, label: "Rate path implied by the curve", marks: [{ x: day, l: fmtDay(cur.date) }],
      over: (X) => meetingsOf(bank).filter((m) => T(m.date) >= x0 && T(m.date) <= x1).map((m) => `<line x1="${X(T(m.date))}" x2="${X(T(m.date))}" y1="${(mobile() ? 250 : 330) - 22}" y2="${(mobile() ? 250 : 330) - 30}" stroke="${INK}" stroke-width="1.5"/>`).join("") });
    chart.innerHTML = p.svg;
    $("#path-title").textContent = `${SHORT[bank]} rate path implied by the ${CURVE_LABEL[state.curve]}, ${fmtDate(cur.date)}`;
    $("#path-legend").innerHTML = `<span><i style="--c:${INK}"></i>Policy rate${bank === "fed" ? " (range midpoint)" : ""}</span><span><i style="--c:${SIG}"></i>Latest path</span>` + paths.slice(1).map((x, i) => `<span><i class="dash" style="--c:${G[i + 1]}"></i>${x.label}</span>`).join("");
    hover(chart, p, (t) => {
      const d = iso(t);
      if (d < cur.date) { const v = anchorOn(bank, d); return v == null ? null : { t, dots: [[t, v, INK]], html: `<div class="t">${fmtDate(d)}</div>${row("Policy rate", fmtPct(v), INK)}` }; }
      const got = paths.map(({ p: q, label }, i) => { const z = q.steps.find((y) => y.from <= d && d < y.to); return z ? [label, z.v, i ? G[i] : SIG] : null; }).filter(Boolean);
      return { t, dots: got.map((g) => [t, g[1], g[2]]), html: `<div class="t">Quarter including ${fmtDate(d)}</div>` + got.map((g) => row(g[0], fmtPct(g[1]), g[2])).join("") };
    });
    // meeting table
    const rows = meetingsOf(bank).filter((m) => m.date >= cur.date && m.date < cur.steps[cur.steps.length - 1].to).map((m) => {
      const s = forwardFrom(cur, shiftDate(m.date, 1));
      if (!s) return "";
      const chg = (s.v - cur.anchor) * 100;
      return `<tr><th>${fmtDate(m.date, { weekday: "short", day: "numeric", month: "short", year: "numeric" })}${m.projections ? ' <span class="pill">Projections</span>' : ""}</th><td>${fmtPct(s.v)}</td><td>${fmtBp(chg)}</td><td>${(chg / 25 > 0 ? "+" : chg / 25 < 0 ? "−" : "") + Math.abs(chg / 25).toFixed(1)}</td></tr>`;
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
    const from = state.phRange === "max" ? "2008-01-01" : shiftDate(last, -RANGE_DAYS[state.phRange]), w = width(chart), r = 76, x0 = T(from), x1 = T(last);
    const lines = curves.map((c) => { const f = fwd.curves[c], k = CURVE_BANK[c], pts = []; f.dates.forEach((d, i) => { if (d >= from) pts.push([T(d), (f.values[i][4] - f.values[i][0]) * 100]); }); return { label: SHORT[k], pts, col: k === "fed" ? SIG : INK, sw: 1.8, tag: `${fmtBp(pts[pts.length - 1][1]).replace(" bp", "")} ${TAG[k]}`, fill: k === "fed" }; }).reverse();
    const p = plot({ w, h: mobile() ? 240 : 320, x0, x1, y: extent(lines.map((L) => L.pts), 0.05), fmt: (v) => (v > 0 ? "+" : "") + num(v, 0), xt: timeTicks(x0, x1, w - r), r, lines, label: "Change implied over the next twelve months, basis points" });
    chart.innerHTML = p.svg;
    $("#ph-legend").innerHTML = lines.slice().reverse().map((L) => `<span><i style="--c:${L.col}"></i>${L.label}, from the ${L.label === "Fed" ? CURVE_LABEL.us : CURVE_LABEL.ea_aaa}</span>`).join("");
    hover(chart, p, reader(lines.slice().reverse(), fmtBp, fmtDate));
  }

  /* ---------- World table ---------- */
  function spark(steps, w = 92, h = 24) {
    const from = "2020-01-01", x0 = T(from), x1 = T(today), pts = known(corners(steps, from, today)); if (!pts.length) return "";
    let lo = Math.min(...pts.map((q) => q[1])), hi = Math.max(...pts.map((q) => q[1])); if (hi - lo < 0.5) { const m = (hi + lo) / 2; lo = m - 0.25; hi = m + 0.25; }
    return `<svg class="spark" viewBox="0 0 ${w} ${h}" width="${w}" height="${h}" aria-hidden="true"><path d="M${pts.map((q) => `${(1 + ((w - 2) * (q[0] - x0)) / (x1 - x0)).toFixed(1)},${(2 + (h - 4) * (1 - (q[1] - lo) / (hi - lo))).toFixed(1)}`).join("L")}" fill="none" stroke="${INK}" stroke-width="1.5"/></svg>`;
  }
  // History of one economy since 2008: step chart, definition of the rate and the moves of the last two years.
  function detail(r) {
    const w = Math.max(280, Math.min(720, width($("#world-table")) - (mobile() ? 0 : 300))), from = r.steps[0][0], to = r.ended ? r.last_obs : today, pts = corners(r.steps, from, to), y = extent([known(pts)], 0.08);
    const p = plot({ w, h: 210, x0: T(from), x1: T(to), y, xt: timeTicks(T(from), T(to), w - 52), lines: [{ pts, col: SIG, sw: 2, tag: num(pts[pts.length - 1][1]), fill: 1 }], label: `${r.economy} policy rate since ${from.slice(0, 4)}, percent` });
    const moves = r.steps.slice(1).map((x, i) => ({ d: x[0], v: x[1], bp: (x[1] - r.steps[i][1]) * 100 })).filter((m) => m.v != null && m.d >= shiftDate(to, -730)).reverse();
    const nx = meet && meet.banks.find((b) => b.code === r.code), next = nx && nx.meetings.find((m) => m.date >= today);
    return `<div class="detail"><div class="chart">${p.svg}</div>
      <div class="moves"><b>Moves over the last two years</b>${moves.length ? `<ul>${moves.map((m) => `<li><span>${fmtDate(m.d)}</span><span>${fmtBp(m.bp)}</span><span>${fmtPct(m.v)}</span></li>`).join("")}</ul>` : "<p>No change.</p>"}
      ${next ? `<p>Next decision: ${fmtDate(next.date)}.</p>` : ""}<p>${esc(r.rate)}. ${r.origin ? "From the " + esc(r.origin) + " directly." : "Source: BIS."}${r.note ? " " + esc(r.note) : ""}</p></div></div>`;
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
      const ended = (T(today) - T(e.last_obs)) > 120;
      if (ended) return { ...e, i, ended, chg: null, move: null };
      const yearAgo = levelOn(e.steps, shiftDate(e.last_obs, -365));
      const prev = e.steps.length > 1 ? e.steps[e.steps.length - 2][1] : null;
      return { ...e, i, chg: yearAgo == null ? null : (e.latest - yearAgo) * 100, move: prev == null ? null : (e.latest - prev) * 100 };
    });
    if (state.region !== "all") rows = rows.filter((r) => r.region === state.region);
    const by = { level: (a, b) => b.latest - a.latest, chg: (a, b) => (b.chg ?? -1e9) - (a.chg ?? -1e9), recent: (a, b) => (b.last_change || "").localeCompare(a.last_change || ""), size: (a, b) => a.i - b.i };
    rows.sort(by[state.sort]);
    const stale = (r) => !r.ended && (T(today) - T(r.last_obs)) > 21;
    // One line per economy; definition, note and history open below it.
    el.innerHTML = `<table class="data world"><thead><tr><th scope="col">Economy</th><th scope="col" class="l hide-sm">Central bank</th><th scope="col">Rate</th><th scope="col" class="hide-sm">as of</th><th scope="col">Last move</th><th scope="col" class="hide-sm">on</th><th scope="col">12 months</th><th scope="col" class="hide-sm">Since 2020</th></tr></thead><tbody>${rows.map((r) => `
      <tr class="eco-row" data-code="${r.code}"><th scope="row"><button type="button" aria-expanded="${state.open === r.code}">${esc(r.economy)}</button></th>
      <td class="l hide-sm">${esc(r.bank)}</td>
      <td><b>${r.ended ? "n/a" : fmtPct(r.latest)}</b></td>
      <td class="hide-sm c${stale(r) ? " stale" : ""}">${r.ended ? `ended ${fmtDate(r.last_obs, { month: "short", year: "numeric" })}` : r.decision ? `<a href="${esc(r.decision.source_url)}">${fmtDay(r.last_obs)}</a>` : `${fmtDay(r.last_obs)}${stale(r) ? ", stale" : ""}`}</td>
      <td>${r.ended ? "" : r.move == null ? '<span class="c">none</span>' : fmtBp(r.move)}</td>
      <td class="hide-sm c">${r.ended || r.move == null ? "" : fmtDate(r.last_change, { month: "short", year: "numeric" })}</td>
      <td>${r.chg == null ? "n/a" : fmtBp(r.chg)}</td>
      <td class="hide-sm">${spark(r.steps)}</td></tr>${state.open === r.code ? `<tr class="eco-detail"><td colspan="8">${detail(r)}</td></tr>` : ""}`).join("")}</tbody></table>`;
    $$(".eco-row", el).forEach((tr) => tr.addEventListener("click", (e) => {
      if (e.target.closest("a")) return;
      state.open = state.open === tr.dataset.code ? null : tr.dataset.code; renderWorld();
      const b = $(`[data-code="${tr.dataset.code}"] button`, el); if (b) b.focus({ preventScroll: true });
    }));
    const lastObs = world.economies.filter((e) => !e.decision).map((e) => e.last_obs).sort().pop();
    $("#world-foot").innerHTML = `${world.economies.length} economies. Source: Bank for International Settlements (BIS), central bank policy rates, latest observation ${fmtDate(lastObs)}. Rate definitions follow the <a href="${esc(world.doc_url)}">BIS documentation</a>. United States, euro area and United Kingdom: from the central banks directly when more recent than the BIS. A decision more recent than the BIS file is taken from the central bank's statement when it has been entered by hand (its date is then a link); others can be missing. An "as of" date marked stale, in red, is more than three weeks old. Click a row for its history, the definition of the rate and its notes.${checkText()}`;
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
  const seg = (id, key, cb) => tabs($(id), null, state[key], (v) => { state[key] = v; cb(); });
  function renderAll() {
    if (Object.keys(P).length) { tiles(); renderRates(); } else { $("#rate-chart").innerHTML = '<p class="loading">Policy-rate files not available yet.</p>'; }
    renderPath(); renderPriced(); renderWorld(); renderCalendar();
  }

  document.addEventListener("DOMContentLoaded", async () => {
    await load();
    tabs($("#rate-focus"), BANKS.filter((k) => P[k]).map((k) => [k, SHORT[k]]), state.focus, (v) => { state.focus = v; renderRates(); });
    seg("#rate-range", "range", renderRates);
    seg("#path-curve", "curve", renderPath);
    seg("#ph-range", "phRange", renderPriced);
    seg("#world-region", "region", renderWorld);
    seg("#world-sort", "sort", renderWorld);
    renderAll();
    onResize(renderAll);
  });
})();
