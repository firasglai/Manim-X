// Runs before the first paint. The CSP allows same-origin scripts only, so this cannot be inline.
// It must agree with src/theme/themeStore.ts; themeStore.test.ts runs both over every input.
(function () {
  var theme = "dark";
  try {
    var saved = window.localStorage.getItem("evs.settings.theme");
    if (saved === "light" || saved === "system") theme = saved;
  } catch (error) { /* storage unavailable */ }
  if (theme === "system") {
    theme = "dark";
    try {
      if (window.matchMedia("(prefers-color-scheme: light)").matches) theme = "light";
    } catch (error) { /* no media queries */ }
  }
  var root = document.documentElement;
  root.setAttribute("data-chrome", theme);
  root.setAttribute("data-editor", theme);
  root.style.colorScheme = theme;
})();
