(function () {
  // Dark mode toggle (persisted only in this browser)
  var root = document.body;
  var saved = null;
  try { saved = localStorage.getItem("googbrief-theme"); } catch (e) {}
  if (saved === "dark" || (!saved && window.matchMedia("(prefers-color-scheme: dark)").matches)) {
    root.classList.add("dark");
  }
  var toggle = document.querySelector("[data-theme-toggle]");
  if (toggle) {
    var sync = function () {
      toggle.textContent = root.classList.contains("dark") ? "Light mode" : "Dark mode";
      toggle.setAttribute("aria-pressed", root.classList.contains("dark") ? "true" : "false");
    };
    sync();
    toggle.addEventListener("click", function () {
      root.classList.toggle("dark");
      try { localStorage.setItem("googbrief-theme", root.classList.contains("dark") ? "dark" : "light"); } catch (e) {}
      sync();
    });
  }

  // Newsletter demo form — nothing leaves the browser until a provider is connected (see README).
  var form = document.querySelector("[data-newsletter-form]");
  if (form) {
    form.addEventListener("submit", function (ev) {
      ev.preventDefault();
      var input = form.querySelector('input[type="email"]');
      var note = form.parentElement.querySelector(".form-note");
      var email = (input.value || "").trim();
      if (!/^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(email)) {
        if (note) note.textContent = "Please enter a valid email address.";
        return;
      }
      var list = [];
      try { list = JSON.parse(localStorage.getItem("googbrief-subscribers") || "[]"); } catch (e) { list = []; }
      if (list.indexOf(email) === -1) list.push(email);
      try { localStorage.setItem("googbrief-subscribers", JSON.stringify(list)); } catch (e) {}
      if (note) note.textContent = "You're on the list. (Demo mode: saved only in this browser until the subscription provider is connected.)";
      input.value = "";
    });
  }

  // Copy-link buttons on articles
  document.querySelectorAll("[data-copy-link]").forEach(function (btn) {
    btn.addEventListener("click", function () {
      var url = btn.getAttribute("data-copy-link");
      var done = function () { btn.textContent = "Copied"; setTimeout(function () { btn.textContent = "Copy link"; }, 1800); };
      if (navigator.clipboard && navigator.clipboard.writeText) {
        navigator.clipboard.writeText(url).then(done, done);
      } else { done(); }
    });
  });
})();
