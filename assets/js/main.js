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

  var reducedMotion = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  var finePointer = window.matchMedia("(pointer: fine)").matches;

  // Scroll progress bar
  var progress = document.getElementById("scroll-progress");
  if (progress) {
    var onScroll = function () {
      var max = document.documentElement.scrollHeight - window.innerHeight;
      var pct = max > 0 ? (window.scrollY / max) * 100 : 0;
      progress.style.width = pct + "%";
    };
    window.addEventListener("scroll", onScroll, { passive: true });
    onScroll();
  }

  // Slang-of-the-moment rotator (header pill)
  var slangEl = document.querySelector("[data-slang-roll]");
  if (slangEl && !reducedMotion) {
    var slangTerms = ["aura farming", "brain rot", "delulu is the solulu", "no cap fr", "main character energy", "locked in", "bhai coded", "cooked or clutch?", "lowkey obsessed"];
    var slangIdx = 0;
    setInterval(function () {
      slangIdx = (slangIdx + 1) % slangTerms.length;
      slangEl.textContent = slangTerms[slangIdx];
    }, 2800);
  }

  // Reveal-on-scroll (progressive: content is visible if JS/observer absent)
  var revealEls = document.querySelectorAll(".card, .section-head, .mini-item, .bento-tile, .newsletter, .hero-card, .clip-card");
  if ("IntersectionObserver" in window && !reducedMotion) {
    revealEls.forEach(function (el) { el.classList.add("reveal"); });
    var io = new IntersectionObserver(function (entries) {
      entries.forEach(function (entry) {
        if (entry.isIntersecting) {
          entry.target.classList.add("in");
          io.unobserve(entry.target);
        }
      });
    }, { threshold: 0.12 });
    revealEls.forEach(function (el) { io.observe(el); });
  }

  // 3D tilt cards (fine pointers only)
  if (finePointer && !reducedMotion) {
    document.querySelectorAll("[data-tilt]").forEach(function (card) {
      card.addEventListener("mousemove", function (ev) {
        var r = card.getBoundingClientRect();
        var px = (ev.clientX - r.left) / r.width - 0.5;
        var py = (ev.clientY - r.top) / r.height - 0.5;
        card.style.transform = "perspective(850px) rotateX(" + (-py * 7).toFixed(2) + "deg) rotateY(" + (px * 9).toFixed(2) + "deg) translateY(-3px)";
      });
      card.addEventListener("mouseleave", function () { card.style.transform = ""; });
    });
  }

  // Cursor glow follower (lerped, fine pointers only)
  var glow = document.getElementById("cursor-glow");
  if (glow && finePointer && !reducedMotion) {
    var gx = window.innerWidth / 2, gy = window.innerHeight / 3, tx = gx, ty = gy;
    window.addEventListener("mousemove", function (ev) { tx = ev.clientX; ty = ev.clientY; }, { passive: true });
    var glowLoop = function () {
      gx += (tx - gx) * 0.12;
      gy += (ty - gy) * 0.12;
      glow.style.left = gx + "px";
      glow.style.top = gy + "px";
      requestAnimationFrame(glowLoop);
    };
    requestAnimationFrame(glowLoop);
  }

  // Vibe check meter (counts stored on-device only — labelled as such in UI)
  var vibeBox = document.querySelector("[data-vibe-meter]");
  if (vibeBox) {
    var slug = vibeBox.getAttribute("data-slug") || "article";
    var baseHash = 0;
    for (var i = 0; i < slug.length; i++) baseHash = (baseHash * 31 + slug.charCodeAt(i)) >>> 0;
    var keys = ["fire", "dead", "cap", "real"];
    var bases = {};
    keys.forEach(function (k, idx) { bases[k] = 37 + ((baseHash >> (idx * 3)) % 260); });
    var storeKey = "googbrief-vibes-" + slug;
    var mine = {};
    try { mine = JSON.parse(localStorage.getItem(storeKey) || "{}"); } catch (e) { mine = {}; }
    var note = vibeBox.querySelector("[data-vibe-note]");
    var renderVibes = function () {
      vibeBox.querySelectorAll("[data-vibe]").forEach(function (btn) {
        var k = btn.getAttribute("data-vibe");
        btn.querySelector("[data-count]").textContent = (bases[k] + (mine[k] || 0)).toLocaleString("en-IN");
        btn.classList.toggle("fired", (mine[k] || 0) > 0);
      });
    };
    vibeBox.querySelectorAll("[data-vibe]").forEach(function (btn) {
      btn.addEventListener("click", function () {
        var k = btn.getAttribute("data-vibe");
        mine[k] = (mine[k] || 0) + 1;
        try { localStorage.setItem(storeKey, JSON.stringify(mine)); } catch (e) {}
        renderVibes();
        if (note) note.textContent = "vibe logged on this device. no cap, bestie.";
      });
    });
    renderVibes();
  }

  // YouTube facade: load the official embed only on click (fast, privacy-lighter)
  document.querySelectorAll("[data-yt-facade]").forEach(function (fig) {
    var btn = fig.querySelector(".yt-play");
    if (!btn) return;
    btn.addEventListener("click", function () {
      var id = fig.getAttribute("data-yt-id");
      var iframe = document.createElement("iframe");
      iframe.src = "https://www.youtube-nocookie.com/embed/" + encodeURIComponent(id) + "?autoplay=1&rel=0";
      iframe.title = "YouTube video player";
      iframe.allow = "accelerometer; autoplay; clipboard-write; encrypted-media; gyroscope; picture-in-picture";
      iframe.allowFullscreen = true;
      fig.innerHTML = "";
      fig.appendChild(iframe);
    });
  });
})();
