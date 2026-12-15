(function () {
  var input = document.querySelector("[data-search-input]");
  var results = document.querySelector("[data-search-results]");
  var count = document.querySelector("[data-search-count]");
  if (!input || !results) return;

  var posts = [];
  function stripHtml(html) {
    var d = document.createElement("div");
    d.innerHTML = html || "";
    return d.textContent || "";
  }

  fetch("/index.xml")
    .then(function (r) { return r.text(); })
    .then(function (xml) {
      var doc = new DOMParser().parseFromString(xml, "text/xml");
      doc.querySelectorAll("item").forEach(function (item) {
        var cats = [];
        item.querySelectorAll("category").forEach(function (c) { cats.push(c.textContent); });
        posts.push({
          title: (item.querySelector("title") || {}).textContent || "",
          link: (item.querySelector("link") || {}).textContent || "",
          desc: stripHtml((item.querySelector("description") || {}).textContent || ""),
          date: (item.querySelector("pubDate") || {}).textContent || "",
          cats: cats.join(" ")
        });
      });
      var params = new URLSearchParams(window.location.search);
      var q = params.get("q") || "";
      if (q) { input.value = q; run(q); }
      else { showAll(); }
    })
    .catch(function () {
      results.innerHTML = '<div class="empty">Search index could not be loaded. Please browse the sections instead.</div>';
    });

  function showAll() {
    if (count) count.textContent = posts.length + " articles — type to search titles, summaries and topics.";
    results.innerHTML = "";
  }

  function run(qRaw) {
    var q = qRaw.trim().toLowerCase();
    results.innerHTML = "";
    if (!q) { showAll(); return; }
    var terms = q.split(/\s+/);
    var hits = posts.filter(function (p) {
      var hay = (p.title + " " + p.desc + " " + p.cats).toLowerCase();
      return terms.every(function (t) { return hay.indexOf(t) !== -1; });
    });
    if (count) count.textContent = hits.length ? hits.length + " result(s) for \u201C" + qRaw.trim() + "\u201D" : "No results for \u201C" + qRaw.trim() + "\u201D — try a shorter word like \u201Ccricket\u201D or \u201Cfilm\u201D.";
    hits.slice(0, 20).forEach(function (p) {
      var div = document.createElement("div");
      div.className = "result-item";
      var a = document.createElement("a");
      a.href = p.link; a.textContent = p.title;
      var h = document.createElement("h3"); h.appendChild(a);
      var meta = document.createElement("div"); meta.className = "card-meta"; meta.textContent = p.cats;
      var par = document.createElement("p"); par.textContent = p.desc.slice(0, 220);
      div.appendChild(h); div.appendChild(meta); div.appendChild(par);
      results.appendChild(div);
    });
  }

  input.addEventListener("input", function () { run(input.value); });
  var form = document.querySelector("[data-search-form]");
  if (form) form.addEventListener("submit", function (e) { e.preventDefault(); run(input.value); });
})();
