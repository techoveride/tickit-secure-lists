// Small enhancements. Every feature still works without JavaScript.
(function () {
  var root = document.documentElement;

  // Theme switch: flips between light and dark and remembers the choice.
  var toggle = document.querySelector(".theme-toggle");
  if (toggle) {
    toggle.addEventListener("click", function () {
      var current = root.getAttribute("data-theme") ||
        (window.matchMedia("(prefers-color-scheme: dark)").matches ? "dark" : "light");
      var next = current === "dark" ? "light" : "dark";
      root.setAttribute("data-theme", next);
      try { localStorage.setItem("tickit-theme", next); } catch (e) {}
    });
  }

  // Toasts: close button, and auto-hide after 5 seconds unless hovered or focused.
  document.querySelectorAll(".toast").forEach(function (toast, i) {
    var timer;
    function hide() {
      toast.classList.add("is-leaving");
      setTimeout(function () { toast.remove(); }, 250);
    }
    function start() { timer = setTimeout(hide, 5000 + i * 400); }
    function stop() { clearTimeout(timer); }
    toast.querySelector(".toast-close").addEventListener("click", hide);
    toast.addEventListener("mouseenter", stop);
    toast.addEventListener("mouseleave", start);
    toast.addEventListener("focusin", stop);
    start();
  });

  // Ask before clearing done items, since it can't be undone.
  document.querySelectorAll("form[data-confirm]").forEach(function (form) {
    form.addEventListener("submit", function (e) {
      if (!window.confirm(form.getAttribute("data-confirm"))) e.preventDefault();
    });
  });
})();
