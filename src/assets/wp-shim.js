/* javis.no – erstatter WordPress sitt REST-API for forsidekarusellene.
   Karusellene er kopiert uendret fra WordPress og spør etter /wp-json/...;
   her besvares de spørsmålene fra statiske filer bygget sammen med siden. */
(function () {
  var ekte = window.fetch.bind(window);
  var cache = {};
  function hent(url) { return cache[url] || (cache[url] = ekte(url).then(function (r) { return r.json(); })); }
  function svar(data, ekstra) {
    var h = Object.assign({ "Content-Type": "application/json" }, ekstra || {});
    return new Response(JSON.stringify(data), { status: 200, headers: h });
  }
  function rute(url) {
    var u = new URL(url, location.href);
    if (u.origin !== location.origin) return null;
    var sti = null;
    if (u.pathname.indexOf("/wp-json/") === 0) sti = u.pathname.slice(8);
    else if (u.searchParams.get("rest_route")) sti = u.searchParams.get("rest_route");
    if (!sti) return null;
    return { sti: sti.replace(/\/+$/, ""), q: u.searchParams };
  }
  var NYHETER_KILDER = null;

  window.fetch = function (input, valg) {
    var url = typeof input === "string" ? input : input.url;
    var r = rute(url);
    if (!r) return ekte(input, valg);
    var q = r.q, sti = r.sti;

    if (sti === "/javis/v1/oversett") {
      var tekster = [];
      try { tekster = JSON.parse((valg && valg.body) || "{}").tekster || []; } catch (e) {}
      return Promise.resolve(svar({ oversatt: tekster }));
    }
    if (sti === "/javis/v1/nyheter") {
      return hent("/data/nyheter.json").then(function (n) {
        var ut = {};
        (n.saker || []).forEach(function (s) { (ut[s.kilde] = ut[s.kilde] || []).push({ kilde: s.kilde, tittel: s.tittel, lenke: s.lenke }); });
        return svar(ut);
      });
    }
    if (sti === "/wp/v2/categories") {
      return hent("/data/kategorier.json").then(function (k) {
        var slug = q.get("slug");
        var l = k.filter(function (x) { return !slug || x.slug === slug; }).map(function (x) { return { id: x.id, name: x.navn, slug: x.slug }; });
        return svar(l);
      });
    }
    var m = sti.match(/^\/wp\/v2\/posts\/(\d+)$/);
    if (m) {
      if (m[1] === "13175") return hent("/data/nyhetsrapport.json").then(svar);
      return hent("/data/innlegg.json").then(function (a) {
        var p = a.filter(function (x) { return String(x.id) === m[1]; })[0];
        return p ? svar(p) : new Response("{}", { status: 404 });
      });
    }
    if (sti === "/wp/v2/posts") {
      return hent("/data/innlegg.json").then(function (a) {
        var tall = function (n) { return (q.get(n) || "").split(",").filter(Boolean).map(Number); };
        var kat = tall("categories"), ikkeKat = tall("categories_exclude"), ikke = tall("exclude"), inkl = tall("include");
        var sok = (q.get("search") || "").toLowerCase();
        var l = a.filter(function (p) {
          if (kat.length && !p.categories.some(function (c) { return kat.indexOf(c) > -1; })) return false;
          if (ikkeKat.length && p.categories.some(function (c) { return ikkeKat.indexOf(c) > -1; })) return false;
          if (ikke.indexOf(p.id) > -1) return false;
          if (inkl.length && inkl.indexOf(p.id) === -1) return false;
          if (sok && (p.title.rendered + " " + p.excerpt.rendered).toLowerCase().indexOf(sok) === -1) return false;
          return true;
        });
        if (q.get("order") === "asc") l = l.slice().reverse();
        var per = Math.min(parseInt(q.get("per_page") || "10", 10), 100), side = parseInt(q.get("page") || "1", 10);
        var totalt = l.length, sider = Math.max(1, Math.ceil(totalt / per));
        if (side > sider && totalt) return new Response('{"code":"rest_post_invalid_page_number"}', { status: 400 });
        return svar(l.slice((side - 1) * per, side * per), { "X-WP-Total": String(totalt), "X-WP-TotalPages": String(sider) });
      });
    }
    return ekte(input, valg);
  };
})();
