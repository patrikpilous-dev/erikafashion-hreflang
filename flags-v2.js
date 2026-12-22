/* Erika Fashion: vlajky v paticce vedou na stejnou stranku v jine jazykove verzi, jinak na homepage.
   Zaroven doplni <link rel="alternate" hreflang> do hlavicky (hlavni zdroj hreflang jsou sitemapy).
   Data: https://patrikpilous-dev.github.io/erikafashion-hreflang/m/<web>/<shard>.json (denni generovani).
   Vlozeni do Shoptetu (paticka, HTML kod):
   <script src="https://patrikpilous-dev.github.io/erikafashion-hreflang/flags.js" defer></script> */
(function () {
  var BASE = "https://patrikpilous-dev.github.io/erikafashion-hreflang/";
  var SITES = {
    cz: { host: "www.erikafashion.cz", lang: "cs", label: "erikafashion.cz", flag: "https://cdn.myshoptet.com/usr/www.erikafashion.cz/user/documents/dklab/img/flags/flag-cs.png?v=3.211", alt: "CZ" },
    sk: { host: "www.erikafashion.sk", lang: "sk", label: "erikafashion.sk", flag: "https://cdn.myshoptet.com/usr/www.erikafashion.cz/user/documents/dklab/img/flags/flag-sk.png?v=3.211", alt: "SK" },
    pl: { host: "www.erikafashion.pl", lang: "pl", label: "erikafashion.pl", flag: BASE + "flag-pl.png", alt: "PL" }
  };
  var ORDER = ["cz", "sk", "pl"];
  var cur = null;
  for (var k in SITES) if (location.hostname.replace(/^www\./, "") === SITES[k].host.replace(/^www\./, "")) cur = k;
  if (!cur) return;

  var path = decodeURIComponent(location.pathname);
  if (path.slice(-1) !== "/") path += "/";

  function shard(p) {
    var h = 5381, b = new TextEncoder().encode(p);
    for (var i = 0; i < b.length; i++) h = (((h * 33) >>> 0) ^ b[i]) >>> 0;
    var s = (h % 64).toString(16);
    return s.length < 2 ? "0" + s : s;
  }

  /* Mapa je z verejneho repozitare: pustit jen znamy web a cestu na nem, nic jineho. */
  function clean(raw) {
    var out = {};
    ORDER.forEach(function (o) {
      var p = raw && Object.prototype.hasOwnProperty.call(raw, o) ? raw[o] : null;
      if (typeof p === "string" && p.length < 500 && /^\/(?!\/)[^\s"'<>\\]*$/.test(p)) out[o] = p;
    });
    return out;
  }

  function render(alts) {
    var box = document.querySelector(".footer-language");
    if (!box) return;
    box.textContent = "";
    ORDER.forEach(function (o) {
      if (o === cur) return;
      var s = SITES[o], a = document.createElement("a"), i = document.createElement("img");
      a.href = "https://" + s.host + (alts[o] || "/");
      a.className = "footer-language__item";
      a.hreflang = s.lang;
      i.loading = "lazy"; i.src = s.flag; i.alt = s.alt;
      a.appendChild(i);
      a.appendChild(document.createTextNode(" " + s.label));
      box.appendChild(a);
    });
  }

  function head(alts) {
    if (document.querySelector('link[rel="alternate"][hreflang]')) return;
    var all = {}; all[cur] = path;
    for (var o in alts) all[o] = alts[o];
    if (Object.keys(all).length < 2) return;
    for (var o2 in all) {
      var l = document.createElement("link");
      l.rel = "alternate"; l.hreflang = SITES[o2].lang; l.href = "https://" + SITES[o2].host + all[o2];
      document.head.appendChild(l);
    }
  }

  function run() {
    fetch(BASE + "m/" + cur + "/" + shard(path) + ".json")
      .then(function (r) { return r.ok ? r.json() : {}; })
      .catch(function () { return {}; })
      .then(function (m) { var a = clean(m && m[path]); render(a); head(a); });
  }
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", run); else run();
})();
