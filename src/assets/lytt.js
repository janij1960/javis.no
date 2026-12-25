/* javis.no – «Lytt til artikkelen». Bruker nettleserens egen norske stemme (gratis, ingen konto).
   Hvilke innlegg som har knappen, styres i src/_data/lytt.json ("alle": true = alle innlegg). */
(function () {
  var synth = window.speechSynthesis;
  var bokser = [].slice.call(document.querySelectorAll(".jv-lytt"));
  if (!synth || !window.SpeechSynthesisUtterance || !bokser.length) return;

  var stemme = null, biter = null, nr = 0, tilstand = "stoppet", runde = 0, fart = 1, naa = null;

  /* ---------- Stemme: bare norsk, helst bokmål og helst en naturlig variant ---------- */
  function finnStemme() {
    var beste = null, topp = -1;
    synth.getVoices().forEach(function (v) {
      var m = /^(nb|nob|no|nor|nn|nno)([-_]|$)/i.exec(v.lang || "");
      if (!m) return;
      var p = /^nn/i.test(m[1]) ? 0 : 10;
      if (/natural|neural|premium|enhanced|forbedret/i.test(v.name)) p += 5;
      if (v.default) p += 1;
      if (p > topp) { topp = p; beste = v; }
    });
    if (!beste) return;
    if (!naa) stemme = beste;
    bokser.forEach(function (b) { b.hidden = false; });
  }

  /* ---------- Tekst: tittel og brødtekst, uten bildetekster og kilder ---------- */
  function setninger(t) {
    var ut = [], start = 0, m, re = /[.!?…]+["»”’)]*\s+(?=["«“–(]*[A-ZÆØÅ0-9])/g;
    while ((m = re.exec(t))) {
      var foer = t.slice(start, m.index);
      // ikke del ved «16. desember», «Albert O. Hirschman» eller forkortelser
      if (t[m.index] === "." && /(\d|(^|[\s.])[A-ZÆØÅ]|\b(ca|dr|prof|nr|kl|jf|bl\.a|f\.eks|dvs|osv|mr|st))$/.test(foer) && !/\b\d{4}$/.test(foer)) continue;
      ut.push(t.slice(start, re.lastIndex).trim());
      start = re.lastIndex;
    }
    ut.push(t.slice(start).trim());
    // svært lange setninger deles ved komma, ellers stopper noen nettlesere midt i
    return ut.reduce(function (a, s) {
      while (s.length > 280) {
        var k = Math.max(s.lastIndexOf(", ", 260), s.lastIndexOf("; ", 260), s.lastIndexOf(": ", 260), s.lastIndexOf(" – ", 260));
        if (k < 60) k = s.lastIndexOf(" ", 260);
        if (k < 1) break;
        a.push(s.slice(0, k + 1).trim()); s = s.slice(k + 1).trim();
      }
      if (/[A-Za-zÆØÅæøå0-9]/.test(s)) a.push(s);
      return a;
    }, []);
  }

  function lagBiter() {
    var ut = setninger(document.querySelector(".jv-artikkel h1").textContent.trim());
    var kopi = document.querySelector(".jv-innhold").cloneNode(true);
    kopi.querySelectorAll("figure,figcaption,script,style,iframe,video,audio,table,pre,sup,[aria-hidden=true]").forEach(function (e) { e.remove(); });
    kopi.querySelectorAll("br").forEach(function (e) { e.replaceWith("\u0001"); });
    var valg = "p,h2,h3,h4,h5,h6,li", el = kopi.querySelectorAll(valg);
    for (var i = 0; i < el.length; i++) {
      if (el[i].parentElement.closest(valg)) continue; // leses sammen med elementet rundt
      var t = el[i].textContent.replace(/\s+/g, " ").trim();
      if (/^(kilder?|referanser|litteratur(liste)?|fotnoter|noter)\s*:?$/i.test(t)) break;
      if (/^(kilder?\s*:|foto\s*:|les hele |publisert (i|på) )/i.test(t) && t.length < 250) continue;
      t.split("\u0001").forEach(function (d) { if (d.trim()) ut = ut.concat(setninger(d.trim())); });
    }
    return ut;
  }

  /* ---------- Avspilling: én setning om gangen ---------- */
  function vis(melding) {
    var aktiv = tilstand !== "stoppet";
    bokser.forEach(function (b) {
      b.querySelector(".jv-lytt-ikon").textContent = tilstand === "leser" ? "⏸" : aktiv ? "▶" : "🔊";
      b.querySelector(".jv-lytt-tekst").textContent = tilstand === "leser" ? "Pause" : aktiv ? "Fortsett" : "Lytt til artikkelen";
      b.querySelector(".jv-lytt-stopp").hidden = !aktiv;
      b.querySelector(".jv-lytt-fart").hidden = !aktiv;
      b.querySelector(".jv-lytt-melding").textContent = melding || "";
    });
  }

  function les(r) {
    if (r !== runde) return;
    if (nr >= biter.length) { nr = 0; naa = null; tilstand = "stoppet"; vis(); return; }
    var u = naa = new SpeechSynthesisUtterance(biter[nr]);
    u.voice = stemme; u.lang = stemme.lang.replace("_", "-"); u.rate = fart;
    u.onend = function () { if (r === runde) { nr++; les(r); } };
    u.onerror = function () {
      if (r !== runde) return;
      runde++; naa = null; tilstand = "stoppet"; vis("Opplesningen stoppet. Trykk for å fortsette.");
    };
    synth.speak(u);
  }

  function start() {
    biter = biter || lagBiter();
    var r = ++runde, opptatt = synth.speaking || synth.pending;
    tilstand = "leser"; vis();
    if (opptatt) { synth.cancel(); setTimeout(function () { les(r); }, 80); } else les(r);
  }
  // Pause husker setningen og leser den på nytt; nettleserens egen pause virker ikke på Android
  function stans(ny) { runde++; synth.cancel(); naa = null; tilstand = ny; if (ny === "stoppet") nr = 0; vis(); }

  try { fart = +localStorage.getItem("jv-lytt-fart") || 1; } catch (e) {}
  bokser.forEach(function (b) {
    var valg = b.querySelector("select");
    valg.value = String(fart); if (!valg.value) { valg.value = "1"; fart = 1; }
    b.querySelector(".jv-lytt-spill").addEventListener("click", function () { tilstand === "leser" ? stans("pause") : start(); });
    b.querySelector(".jv-lytt-stopp").addEventListener("click", function () { stans("stoppet"); b.querySelector(".jv-lytt-spill").focus(); });
    valg.addEventListener("change", function () {
      fart = +valg.value;
      bokser.forEach(function (x) { x.querySelector("select").value = valg.value; });
      try { localStorage.setItem("jv-lytt-fart", valg.value); } catch (e) {}
      if (tilstand === "leser") start();
    });
  });
  window.addEventListener("pagehide", function () { stans("stoppet"); });

  finnStemme();
  if (synth.addEventListener) synth.addEventListener("voiceschanged", finnStemme); else synth.onvoiceschanged = finnStemme;
  [300, 1000, 3000].forEach(function (ms) { setTimeout(finnStemme, ms); }); // noen mobiler varsler ikke
})();
