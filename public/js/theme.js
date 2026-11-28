/* Night mode. The site follows the device's light/dark setting until the
   visitor presses the moon/sun button; that choice is remembered in this
   browser. (Family Tree Program.html and update.html set a saved choice in <head> so the
   page doesn't flash light first.) */
(function () {
  "use strict";
  const root = document.documentElement;
  const media = window.matchMedia ? window.matchMedia("(prefers-color-scheme: dark)") : null;
  const isDark = () => (root.dataset.theme ? root.dataset.theme === "dark" : !!(media && media.matches));

  function sync() {
    document.querySelectorAll(".theme-toggle").forEach((b) => {
      const dark = isDark();
      b.setAttribute("aria-pressed", dark ? "true" : "false");
      b.title = dark ? "Switch to day mode" : "Switch to night mode";
      b.setAttribute("aria-label", b.title);
    });
  }

  document.addEventListener("click", (ev) => {
    const btn = ev.target.closest(".theme-toggle");
    if (!btn) return;
    const next = isDark() ? "light" : "dark";
    root.dataset.theme = next;
    try {
      localStorage.setItem("theme", next);
    } catch (e) {
      /* private browsing: the choice lasts for this page only */
    }
    sync();
  });
  if (media && media.addEventListener) media.addEventListener("change", sync);
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", sync);
  else sync();
})();
