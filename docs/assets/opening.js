/* Opening of the front page: every US Treasury par curve since 2008 as one lit surface, and the reading of a date.
   Reads docs/data/curves/us.json, so it follows the daily collection. Drawing: relief.js. */
(async function () {
  const $ = (id) => document.getElementById(id), canvas = $("relief"), panel = document.querySelector(".stage .read");
  const raw = await fetch("data/curves/us.json", { cache: "no-cache" }).then((r) => (r.ok ? r.json() : null)).catch(() => null);
  if (!raw) { panel.hidden = true; return; }
  const keep = ["1M", "3M", "6M", "1Y", "2Y", "3Y", "5Y", "7Y", "10Y", "20Y", "30Y"].map((t) => raw.tenors.indexOf(t));
  const full = raw.dates.map((d, i) => [d, keep.map((k) => raw.values[i][k])]).filter((r) => r[1].every((v) => v != null));
  const rows = full.filter((_, i) => i % 5 === 0 || i === full.length - 1); // one trading day in five, plus the latest
  const data = { tenors: keep.map((k) => raw.tenors[k]), years: keep.map((k) => raw.years[k]), dates: rows.map((r) => r[0]), values: rows.map((r) => r[1]) };
  const slider = $("cv-day"), at = (i, t) => data.values[i][data.tenors.indexOf(t)].toFixed(2) + "%";
  slider.max = data.dates.length - 1;
  const show = (i) => {
    $("cv-date").textContent = new Date(data.dates[i]).toLocaleDateString("en-GB", { day: "numeric", month: "long", year: "numeric", timeZone: "UTC" });
    for (const t of ["2Y", "10Y", "30Y"]) $("cv-" + t.toLowerCase()).textContent = at(i, t);
    slider.value = i;
  };
  // Place the surface in the room the title and the panel leave. The numbers are its extent at rest, labels included,
  // in half screen heights for a camera at distance 1; NEAR lists the year labels that could meet the panel.
  const LEFT = 5.94, UP = 2.98, DOWN = 4.08, NEAR = [[4.62, 0.75], [3.58, 1.15], [2.4, 1.59]];
  function fit(w, h) {
    if (w <= 600) return { dist: 5.5 * h / w + 0.6, shift: [0, h / w > 1.6 ? -0.02 : -0.12], target: [0, 0.35, 0] };
    const stage = canvas.getBoundingClientRect(), title = document.querySelector(".stage h1").getBoundingClientRect(), box = panel.getBoundingClientRect();
    const top = title.bottom - stage.top + 24, dist = Math.max(5.2, (UP + DOWN) * (h / 2) / (h - top - 32), (LEFT * 2) * (h / 2) / (w - 40)), k = h / 2 / dist;
    const y = top + UP * k, left = 20 + LEFT * k;
    let x = w * 0.54;
    for (const [dx, dy] of NEAR) if (y + dy * k + 16 > box.top - stage.top) x = Math.min(x, box.left - stage.left - 30 - dx * k);
    x = Math.max(x, left);
    return { dist, shift: [(x - w / 2) / (w / 2), -(y - h / 2) / (h / 2)], target: [0, 0.35, 0] };
  }
  const relief = Relief(canvas, { data, overlay: $("relief-ticks"), yaw: -0.6, pitch: 0.42, onRead: show,
    view: fit });
  if (!relief) show(data.dates.length - 1);
  else new ResizeObserver(relief.draw).observe(document.querySelector(".stage h1")); // the title of the day arrives after the first drawing
  slider.addEventListener("input", () => (relief ? relief.read(+slider.value) : show(+slider.value)));
})();
