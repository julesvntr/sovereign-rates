/* Shared by every page: on narrow screens the menu scrolls sideways, so bring the current page into view. */
document.addEventListener("DOMContentLoaded", () => {
  const nav = document.querySelector(".site-nav"), cur = nav && nav.querySelector("[aria-current]");
  if (cur && nav.scrollWidth > nav.clientWidth) nav.scrollLeft = cur.offsetLeft - (nav.clientWidth - cur.offsetWidth) / 2;
});
