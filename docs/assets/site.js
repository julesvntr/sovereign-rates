/* Shared by every page: the list of pages is open beside the note on a wide screen and folded on a phone. */
document.addEventListener("DOMContentLoaded", () => {
  const menu = document.querySelector("#menu"); if (!menu) return;
  let wide = null;
  const sync = () => { const w = window.innerWidth > 820; if (w !== wide) { wide = w; menu.open = w; } };
  sync(); window.addEventListener("resize", sync);
});
