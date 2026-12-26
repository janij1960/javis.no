/* Teller én sidevisning og viser totalen som «AB» i bunnmenyen. Skjult hvis telleren ikke svarer. */
(function () {
  var felt = document.querySelector(".jv-visninger");
  if (!felt || !window.fetch) return;
  fetch("/api/visninger", { method: navigator.webdriver ? "GET" : "POST" })
    .then(function (r) { return r.ok ? r.json() : null; })
    .then(function (d) {
      if (!d || typeof d.antall !== "number") return;
      felt.textContent = " · " + d.antall.toLocaleString("nb-NO") + " AB";
      felt.hidden = false;
    })
    .catch(function () {});
})();
