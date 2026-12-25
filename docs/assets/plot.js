/* Shared by the pages that draw charts: dates, number formats, one plot style and its tooltip. No library: plain SVG.
   Plot style: tinted area, scale on the right, the latest value written on the scale at the end of its line,
   one series in red and the others in ink or grey, each named on the chart. */
window.SR = (function () {
  "use strict";

  const INK = "#121417", INK3 = "#666d77", MID = "#666d77", CTX = "#8d949e", PALE = "#c3c8cf", SIG = "#b42318", PLOT = "#f4f5f7";
  const esc = (s) => String(s).replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" })[c]);
  const mobile = () => window.innerWidth <= 820;

  /* ---------- Dates: ISO strings in the files, day numbers on the axes ---------- */
  const T = (iso) => Date.parse((iso.length === 7 ? iso + "-15" : iso) + "T12:00:00Z") / 864e5;
  const iso = (t) => new Date(t * 864e5).toISOString().slice(0, 10);
  const shift = (d, n) => iso(T(d) + n);
  const fmtDate = (d, o = { day: "numeric", month: "short", year: "numeric" }) => new Date(d + "T12:00:00Z").toLocaleDateString("en-GB", { ...o, timeZone: "UTC" });
  const fmtDay = (d) => fmtDate(d, { day: "numeric", month: "short" });
  const fmtMonth = (m) => fmtDate(m.slice(0, 7) + "-15", { month: "short", year: "numeric" });
  // Last index with dates[i] <= d (dates sorted), or -1.
  function idx(dates, d) { let lo = 0, hi = dates.length - 1, a = -1; while (lo <= hi) { const m = (lo + hi) >> 1; if (dates[m] <= d) { a = m; lo = m + 1; } else hi = m - 1; } return a; }

  /* ---------- Numbers: typographic minus, never a signed zero ---------- */
  const num = (v, d = 2) => { const r = +v.toFixed(d); return (r < 0 ? "−" : "") + Math.abs(r).toFixed(d); };
  const sgn = (v, d = 0) => { const r = +v.toFixed(d); return (r > 0 ? "+" : r < 0 ? "−" : "") + Math.abs(r).toFixed(d); };

  /* ---------- Scales ---------- */
  function ticks(lo, hi, n) {
    const raw = (hi - lo) / n, p = 10 ** Math.floor(Math.log10(raw)), s = [1, 2, 2.5, 5, 10].map((m) => m * p).find((v) => v >= raw), out = [];
    for (let v = Math.ceil(lo / s - 1e-9) * s; v <= hi + 1e-9; v += s) out.push(+v.toFixed(6));
    return out;
  }
  // Time ticks for a span in days: years on long spans, months on short ones.
  function timeTicks(t0, t1, w) {
    const years = (t1 - t0) / 365.25, room = Math.max(3, Math.floor(w / 95)), out = [];
    if (years > 2.6) {
      const step = [1, 2, 3, 4, 5, 6, 8, 10].find((s) => years / s <= room) || 10;
      for (let y = +iso(t0).slice(0, 4) + 1; y <= +iso(t1).slice(0, 4); y++) if (y % step === 0) out.push([T(`${y}-01-01`), String(y)]);
      return out;
    }
    const every = [1, 2, 3, 6].find((m) => (years * 12) / m <= room) || 6, a = iso(t0);
    for (let y = +a.slice(0, 4), m = +a.slice(5, 7) + 1; ; m++) {
      if (m > 12) { m = 1; y++; }
      const t = T(`${y}-${String(m).padStart(2, "0")}-01`); if (t > t1) return out;
      if ((m - 1) % every === 0) out.push([t, fmtDate(iso(t), m === 1 ? { month: "short", year: "numeric" } : { month: "short" })]);
    }
  }
  // Rows and sides for the labels of dated events, so that none overlaps another. items: [[t, label]] in date order.
  function placeMarks(items, x0, x1, w) {
    const put = [], X = (t) => ((t - x0) / (x1 - x0)) * w;
    return items.map(([t, l]) => {
      const size = l.length * 5.8 + 10, x = X(t);
      for (let row = 0; row < 5; row++) for (const left of [false, true]) {
        const a = left ? x - size : x, b = left ? x : x + size;
        if (a < 0 || b > w || put.some((q) => q.row === row && a < q.b && b > q.a)) continue;
        put.push({ row, a, b }); return { x: t, l, row, left };
      }
      return { x: t, l: "" };
    });
  }
  const extent = (series, p = 0.06) => { let a = Infinity, b = -Infinity; for (const s of series) for (const q of s) { if (q[1] < a) a = q[1]; if (q[1] > b) b = q[1]; } const d = (b - a) * p || 0.5; return [a - d, b + d]; };
  // Keep one point in n on long histories, and always the last.
  const thin = (pts, n) => (n < 2 ? pts : pts.filter((_, i) => i % n === 0 || i === pts.length - 1));

  /* ---------- Plot ----------
     lines: [{ pts: [[t, v]], col, sw, dash, tag, fill, name: [text, t, v, anchor] }], tag = latest value, fill = tag on a solid ground.
     marks: named vertical lines [{ x, l, row, left }]; under(X, Y) and over(X, Y) return extra SVG. */
  function plot({ w, h, lines, x0, x1, y, fmt = (v, d) => num(v, d), xt = [], r = 52, b = 22, t = 8, n, marks = [], under, over, gap = Infinity, label = "" }) {
    const X = (v) => 1 + ((v - x0) / (x1 - x0 || 1)) * (w - r - 1), Y = (v) => t + (1 - (v - y[0]) / (y[1] - y[0])) * (h - t - b);
    const tk = ticks(y[0], y[1], n || (h < 170 ? 3 : 4)), dec = tk.some((v) => v % 1) ? (tk.some((v) => (v * 2) % 1) ? 2 : 1) : 0;
    const tags = lines.filter((L) => L.tag != null && L.pts.length).map((L) => ({ y: Y(L.pts[L.pts.length - 1][1]), L })).sort((a, c) => a.y - c.y);
    for (let i = 1; i < tags.length; i++) tags[i].y = Math.max(tags[i].y, tags[i - 1].y + 17);
    for (let i = tags.length - 1, lim = h - b + 2; i >= 0; i--, lim -= 17) tags[i].y = Math.min(tags[i].y, lim);
    let s = `<svg viewBox="0 0 ${w} ${h}" role="img" aria-label="${esc(label)}"><rect x="0" y="${t}" width="${w - r}" height="${h - t - b}" fill="${PLOT}"/>`;
    if (under) s += under(X, Y);
    for (const v of tk) {
      s += `<line x1="0" x2="${w - r}" y1="${Y(v).toFixed(1)}" y2="${Y(v).toFixed(1)}" stroke="${v === 0 ? INK3 : "#fff"}" stroke-width="${v === 0 ? 1 : 1.4}"/>`;
      if (!tags.some((g) => Math.abs(g.y - Y(v)) < 14)) s += `<text x="${w - r + 7}" y="${(Y(v) + 4).toFixed(1)}" class="tk">${fmt(v, dec)}</text>`;
    }
    for (const [v, l] of xt) {
      const x = X(v), a = x < 14 ? "start" : "middle"; if (x > w - r - 12) continue;
      s += `<line x1="${x.toFixed(1)}" x2="${x.toFixed(1)}" y1="${h - b}" y2="${h - b + 4}" stroke="${INK3}"/><text x="${x.toFixed(1)}" y="${h - 5}" class="tk" text-anchor="${a}">${l}</text>`;
    }
    for (const m of marks) s += `<line x1="${X(m.x)}" x2="${X(m.x)}" y1="${t}" y2="${h - b}" stroke="${CTX}" stroke-dasharray="2 3"/>`;
    for (const m of marks) if (m.l) s += `<text x="${X(m.x) + (m.left ? -4 : 4)}" y="${t + 13 + (m.row || 0) * 14}" text-anchor="${m.left ? "end" : "start"}" class="tk mk">${esc(m.l)}</text>`;
    for (const L of lines) {
      let d = "", prev = null;
      for (const p of L.pts) { if (p[1] == null) { prev = null; continue; } d += (prev != null && p[0] - prev <= gap ? "L" : "M") + X(p[0]).toFixed(1) + "," + Y(p[1]).toFixed(1); prev = p[0]; }
      s += `<path d="${d}" fill="none" stroke="${L.col}" stroke-width="${L.sw || 1.8}" stroke-linejoin="round"${L.dash ? ` stroke-dasharray="${L.dash}"` : ""}/>`;
    }
    if (over) s += over(X, Y);
    for (const g of tags) s += `<rect x="${w - r + 1}" y="${(g.y - 8.5).toFixed(1)}" width="${r - 1}" height="17" fill="${g.L.fill ? g.L.col : "#fff"}"/><text x="${w - r + 6}" y="${(g.y + 4).toFixed(1)}" class="tg" fill="${g.L.fill ? "#fff" : g.L.col === INK ? INK : MID}">${esc(g.L.tag)}</text>`;
    for (const L of lines) if (L.name) s += `<text x="${X(L.name[1]).toFixed(1)}" y="${Y(L.name[2]).toFixed(1)}" class="nm" fill="${L.col === INK || L.col === SIG ? L.col : MID}" text-anchor="${L.name[3] || "start"}">${esc(L.name[0])}</text>`;
    s += `<g class="dots"></g><line class="cross" y1="${t}" y2="${h - b}" visibility="hidden"/><rect class="hit" x="0" y="${t}" width="${w - r}" height="${h - t - b}"/></svg>`;
    return { svg: s, X, Y, w, r, x0, x1 };
  }

  /* ---------- Tooltip ----------
     read(t) returns { t, html, dots: [[t, v, colour]] } for the day number under the pointer, or null. */
  function hover(box, p, read, onClick) {
    const svg = box.querySelector("svg"), cross = svg.querySelector(".cross"), dots = svg.querySelector(".dots");
    const tip = document.createElement("div"); tip.className = "tip"; box.appendChild(tip);
    const at = (e) => { const q = svg.getBoundingClientRect(), px = ((e.clientX - q.left) * p.w) / q.width; return p.x0 + (Math.min(Math.max(px - 1, 0), p.w - p.r - 1) / (p.w - p.r - 1)) * (p.x1 - p.x0); };
    const off = () => { tip.classList.remove("on"); dots.innerHTML = ""; cross.setAttribute("visibility", "hidden"); };
    svg.addEventListener("pointermove", (e) => {
      const o = read(at(e)); if (!o) { off(); return; }
      const x = p.X(o.t); cross.setAttribute("x1", x); cross.setAttribute("x2", x); cross.setAttribute("visibility", "visible");
      dots.innerHTML = (o.dots || []).filter((d) => d[1] != null).map((d) => `<circle r="3.5" cx="${p.X(d[0])}" cy="${p.Y(d[1])}" fill="${d[2]}" stroke="#fff" stroke-width="1.4"/>`).join("");
      tip.innerHTML = o.html; tip.classList.add("on");
      const b = box.getBoundingClientRect(), tx = e.clientX - b.left;
      tip.style.left = Math.max(0, Math.min(b.width - tip.offsetWidth, tx > b.width / 2 ? tx - tip.offsetWidth - 14 : tx + 14)) + "px";
      tip.style.top = Math.max(e.clientY - b.top - tip.offsetHeight / 2, 0) + "px";
    });
    svg.addEventListener("pointerleave", off);
    if (onClick) svg.addEventListener("click", (e) => { const o = read(at(e)); if (o) onClick(o); });
  }
  // Tooltip line; the colour is a stroke sample, the name always spelled out.
  const row = (name, value, col) => `<div class="r"><span>${col ? `<i style="--c:${col}"></i>` : ""}${esc(name)}</span><b>${value}</b></div>`;
  // Reader of several lines at the nearest earlier date; a line that stops earlier shows its own date, or nothing past maxLag days.
  function reader(lines, fmt, title, { maxLag = Infinity, extra } = {}) {
    const keys = lines.map((L) => L.pts.map((q) => q[0]));
    return (t) => {
      const got = lines.map((L, j) => { const i = idx(keys[j], t); return i < 0 ? null : { L, p: L.pts[i] }; }).filter(Boolean);
      if (!got.length) return null;
      const d = Math.max(...got.map((g) => g.p[0])), kept = got.filter((g) => d - g.p[0] <= maxLag);
      const add = extra ? extra(d) : null;
      return { t: d, dots: kept.map((g) => [g.p[0], g.p[1], g.L.col]), html: `<div class="t">${title(iso(d))}</div>` + kept.map((g) => row(g.L.label + (g.p[0] !== d ? ` (${fmtDay(iso(g.p[0]))})` : ""), fmt(g.p[1]), g.L.col)).join("") + (add || "") };
    };
  }

  /* ---------- Text tabs: the current one is bold and underlined ---------- */
  function seg(el, items, cur, cb) {
    const put = (v) => el.querySelectorAll("button").forEach((b) => b.setAttribute("aria-pressed", String(b.dataset.v === v)));
    if (items) el.innerHTML = items.map(([v, l]) => `<button type="button" data-v="${v}">${l}</button>`).join("");
    put(String(cur));
    el.onclick = (e) => { const b = e.target.closest("button"); if (!b) return; put(b.dataset.v); cb(b.dataset.v); };
  }
  const get = (p) => fetch(p, { cache: "no-cache" }).then((r) => (r.ok ? r.json() : null)).catch(() => null);
  const width = (el) => Math.max(140, Math.floor(el.clientWidth || 900));
  // Redraw when the width changes, not when a phone hides its address bar.
  function onResize(draw) { let last = window.innerWidth, z; window.addEventListener("resize", () => { if (!window.innerWidth || window.innerWidth === last) return; last = window.innerWidth; clearTimeout(z); z = setTimeout(draw, 120); }); }

  return { INK, INK3, MID, CTX, PALE, SIG, PLOT, esc, mobile, T, iso, shift, fmtDate, fmtDay, fmtMonth, idx, num, sgn, ticks, timeTicks, placeMarks, extent, thin, plot, hover, row, reader, seg, get, width, onResize };
})();
