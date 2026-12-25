/* Shared by every page: the list of pages is open in the bar on a wide screen and folded on a small one. */
document.addEventListener("DOMContentLoaded", () => {
  const menu = document.querySelector("#menu"); if (!menu) return;
  let wide = null;
  const sync = () => { const w = window.innerWidth > 1120; if (w !== wide) { wide = w; menu.open = w; } };
  sync(); window.addEventListener("resize", sync);
});
