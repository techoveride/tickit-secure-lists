// Apply the saved theme before the page paints. Without a saved choice the
// CSS follows the device's light or dark setting.
(function () {
  var root = document.documentElement;
  root.classList.add("js");
  try {
    var saved = localStorage.getItem("tickit-theme");
    if (saved === "light" || saved === "dark") root.setAttribute("data-theme", saved);
  } catch (e) { /* storage blocked: follow the device setting */ }
})();
