/* javis.no – «Lytt»-knapp på artikkelbildene i rutenettet, Kirkevekstboka og Menighetsforståelse på forsiden,
   og på nyhetssakene (forsiden og /nyhetsrapport/), der window.JV_NYHETSLYD gir lydfilen for lenken til saken.
   Mosaikken øverst har sin egen kode (02-mosaikk.html). Artikler med lydfil står i window.JV_LYD (src/index.njk). */
(function () {
  var LYD = window.JV_LYD || {}, NYTT = window.JV_NYHETSLYD || {}, lyd = new Audio(), aktiv = "";
  lyd.preload = "none";
  var SPILL = "M3 1.5v13l11-6.5z", PAUSE = "M3 2h3.5v12H3zM9.5 2H13v12H9.5z";
  // [kortet, der knappen legges i kortet ("" = selve kortet), tittelen]
  var KORT = [[".jvc-card", "", ".jvc-title"], [".kvb-kort", ".kvb-bilde", ".kvb-tittel"], [".jpk-kort", "", ".jpk-tittel"], [".nr2-kort", "", "h3"], [".jv-nyhet", "", "h3"]];

  function sti(u) { try { return new URL(u, location.href).pathname; } catch (e) { return u; } }
  function tid(s) { s = Math.floor(s || 0); return Math.floor(s / 60) + ":" + ("0" + s % 60).slice(-2); }
  function vis(k) {
    var min = k.dataset.sti === aktiv, gaar = min && !lyd.paused, navn = gaar ? "Pause" : min ? "Fortsett" : "Lytt";
    k.querySelector("path").setAttribute("d", gaar ? PAUSE : SPILL);
    var t = min ? navn + " " + tid(lyd.currentTime) : navn, s = k.querySelector("span");
    if (s.textContent !== t) s.textContent = t;
    k.setAttribute("aria-label", navn + ": " + k.dataset.tittel);
  }
  function visAlle() {
    window.JV_LYTTER = aktiv !== "" && !lyd.paused;   // karusellen for Kirkevekstboka står stille mens det spilles
    document.querySelectorAll(".jv-kortlytt").forEach(vis);
  }
  function leggTil() {
    KORT.forEach(function (o) {
      document.querySelectorAll(o[0]).forEach(function (kort) {
        if (kort.querySelector(".jv-kortlytt")) return;
        var a = kort.matches("a") ? kort : kort.querySelector("a[href]:not(.nr2-foto)"), ny = a && NYTT[a.href], s = a && (ny ? a.href : sti(a.href)), sted = o[1] ? kort.querySelector(o[1]) : kort;
        if (!s || !(ny || LYD[s]) || !sted) return;
        var k = document.createElement("button"), t = kort.querySelector(o[2]);
        k.type = "button"; k.className = ny ? "jv-kortlytt jv-nyhetslytt" : "jm-lytt jv-kortlytt"; k.dataset.sti = s; k.dataset.tittel = t ? t.textContent : "";
        if (kort.getAttribute("aria-hidden") === "true") k.tabIndex = -1;
        k.innerHTML = '<svg width="11" height="11" viewBox="0 0 16 16" fill="currentColor" aria-hidden="true"><path d=""/></svg><span></span>';
        vis(k); sted.appendChild(k);
      });
    });
  }
  document.addEventListener("click", function (e) {
    var k = e.target.closest && e.target.closest(".jv-kortlytt");
    if (!k) return;
    e.preventDefault(); e.stopPropagation();          // ikke åpne artikkelen
    var s = k.dataset.sti;
    if (s === aktiv && !lyd.paused) { lyd.pause(); return; }
    if (s !== aktiv) { aktiv = s; lyd.src = NYTT[s] || LYD[s]; }
    if (window.JV_MOSAIKK_LYD) window.JV_MOSAIKK_LYD.pause();
    var p = lyd.play();
    if (p) p.catch(function (f) { if (f.name !== "AbortError") { aktiv = ""; visAlle(); } });
  }, true);
  ["play", "pause", "timeupdate"].forEach(function (h) { lyd.addEventListener(h, visAlle); });
  lyd.addEventListener("ended", function () { aktiv = ""; visAlle(); });
  if (window.JV_MOSAIKK_LYD) window.JV_MOSAIKK_LYD.addEventListener("play", function () { lyd.pause(); });

  leggTil();
  // kortene tegnes på nytt når man blar eller nye innlegg hentes
  document.querySelectorAll(".jvc-grid, .kvb-spor, .jpk, .nr2-rutenett").forEach(function (b) {
    new MutationObserver(leggTil).observe(b, { childList: true, subtree: true });
  });
})();
