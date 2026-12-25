/* javis.no – «Lytt til artikkelen». Spiller src/lyd/<innlegg>.mp3, som lages med scripts/lag-lyd.py.
   Knappen vises automatisk på innlegg som har en lydfil. */
(function () {
  var bokser = [].slice.call(document.querySelectorAll(".jv-lytt"));
  if (!bokser.length) return;
  var lyd = new Audio(), aktiv = null, startet = false, drar = false; // aktiv = boksen som spiller
  lyd.preload = "none";
  var SPILL = "M3 1.5v13l11-6.5z", PAUSE = "M3 2h3.5v12H3zM9.5 2H13v12H9.5z";

  function tid(s) { s = Math.floor(s || 0); return Math.floor(s / 60) + ":" + ("0" + s % 60).slice(-2); }
  function hver(fn) { bokser.forEach(function (b) { fn(function (v) { return b.querySelector(v); }, b === aktiv); }); }
  function vis(melding) {
    hver(function (q, er) {
      var paa = er && startet;
      q("path").setAttribute("d", paa && !lyd.paused ? PAUSE : SPILL);
      q(".jv-lytt-tekst").textContent = !paa ? "Lytt til artikkelen" : lyd.paused ? "Fortsett" : "Pause";
      q(".jv-lytt-kontroll").hidden = !paa;
      q(".jv-lytt-melding").textContent = er && melding || "";
    });
  }
  function framdrift() {
    var l = isFinite(lyd.duration) ? lyd.duration : 0;
    hver(function (q, er) {
      if (!er) return;
      var r = q("input");
      if (l) r.max = Math.floor(l);
      if (!drar) r.value = lyd.currentTime;
      r.setAttribute("aria-valuetext", tid(lyd.currentTime) + " av " + tid(l));
      q(".jv-lytt-tid").textContent = tid(lyd.currentTime) + (l ? " / " + tid(l) : "");
    });
  }
  function feil() { startet = false; vis("Lyden kunne ikke spilles av. Prøv igjen."); }
  function spill(b) {
    if (b !== aktiv) {
      aktiv = b; lyd.src = b.dataset.lyd;
      b.querySelector("input").value = 0; b.querySelector(".jv-lytt-tid").textContent = "0:00";
    }
    startet = true;
    if (lyd.error) lyd.load();
    var p = lyd.play(); vis();
    if (p) p.catch(function (e) { if (e.name !== "AbortError") feil(); });
    if ("mediaSession" in navigator && window.MediaMetadata)
      navigator.mediaSession.metadata = new MediaMetadata({ title: b.dataset.tittel, artist: "javis.no" });
  }
  function stopp() { startet = false; lyd.pause(); if (lyd.readyState) lyd.currentTime = 0; vis(); }

  lyd.addEventListener("play", function () { vis(); });
  lyd.addEventListener("pause", function () { vis(); });
  lyd.addEventListener("ended", stopp);
  lyd.addEventListener("timeupdate", framdrift);
  lyd.addEventListener("loadedmetadata", framdrift);

  var fart = "1";
  try { fart = localStorage.getItem("jv-lytt-fart") || "1"; } catch (e) {}
  function settFart(f) {
    hver(function (q) { q("select").value = f; if (!q("select").value) q("select").value = f = "1"; });
    lyd.defaultPlaybackRate = lyd.playbackRate = +f;
  }
  settFart(fart);
  bokser.forEach(function (b) {
    var r = b.querySelector("input"), s = b.querySelector("select"), k = b.querySelector(".jv-lytt-spill");
    k.addEventListener("click", function () { b === aktiv && startet && !lyd.paused ? lyd.pause() : spill(b); });
    b.querySelector(".jv-lytt-stopp").addEventListener("click", function () { stopp(); k.focus(); });
    r.addEventListener("input", function () { drar = true; });
    r.addEventListener("change", function () { drar = false; lyd.currentTime = +r.value; });
    s.addEventListener("change", function () { settFart(s.value); try { localStorage.setItem("jv-lytt-fart", s.value); } catch (e) {} });
  });
})();
