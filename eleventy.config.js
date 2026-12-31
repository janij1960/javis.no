import { createHash } from "node:crypto";
import fs from "node:fs";
// Eleventy-oppsett for javis.no
const MND = ["januar","februar","mars","april","mai","juni","juli","august","september","oktober","november","desember"];

export default function (eleventyConfig) {
  // Filer som kopieres rett over (bilder, stil, redigeringsverktøy)
  eleventyConfig.addPassthroughCopy({ "src/assets": "assets" });
  eleventyConfig.addPassthroughCopy({ "src/wp-content": "wp-content" });
  eleventyConfig.addPassthroughCopy({ "src/lyd": "lyd" });
  fs.mkdirSync(".nyhetslyd", { recursive: true });               // fylles av scripts/hent-nyhetslyd.mjs
  const nyhetsfil = (n) => createHash("md5").update([n.kilde, n.tittel, n.sammendrag].join("|")).digest("hex").slice(0, 16) + ".mp3";
  for (const n of JSON.parse(fs.readFileSync("src/_data/nyheter.json", "utf8")).saker)
    if (fs.existsSync(`.nyhetslyd/${nyhetsfil(n)}`)) eleventyConfig.addPassthroughCopy({ [`.nyhetslyd/${nyhetsfil(n)}`]: `lyd/nyheter/${nyhetsfil(n)}` });
  eleventyConfig.addFilter("nyesteDato", (saker) => saker.map((n) => n.dato).sort().pop());
  const fotograf = (f) => (f || "ukjent").replace(/^No machine-readable author provided\.?\s*/i, "").replace(/\s*(assumed|\(based on|from [A-Z]|derivative work|modified b|Cropped by|Photo Credit:).*$/, "").replace(/^Photo Credit:\s*/, "").trim() || "ukjent";
  // Bildet til en nyhetssak: feltet «bilde» er en id i nyhetsbilder.json. Vises bare når bildefilen er hentet.
  eleventyConfig.addFilter("nyhetsbilde", (n) => {
    if (!n.bilde) return null;
    const b = JSON.parse(fs.readFileSync("src/_data/nyhetsbilder.json", "utf8")).bilder.find((x) => x.id === n.bilde);
    const fil = `/wp-content/uploads/nyheter/${n.bilde}.webp`;
    if (!b || b.feil || !fs.existsSync("src" + fil)) return null;
    return { fil, tekst: b.tekst, side: b.side || "", foto: "Foto: " + fotograf(b.fotograf) + (/^cc by/i.test(b.lisens || "") ? " / " + b.lisens : "") };
  });
  // De to første setningene i et sammendrag, og den tredje når det er plass (nyhetsstripa øverst)
  eleventyConfig.addFilter("korttekst", (t) => {
    const s = (t || "").split(/(?<=[.!?][»”"]?)(?<!\b(?:[A-ZÆØÅ]|bl\.a|[Dd]r|[Ss]t|ca|nr|jf|kl|pst|Mr|Mrs)\.)\s+(?=[A-ZÆØÅ«–\d])/);
    const tre = s.slice(0, 3).join(" ");
    const to = s.slice(0, 2).join(" ");
    return tre.length <= 210 ? tre : to.length <= 300 ? to : s[0]; // svært lange setninger: én holder, så stripa ikke blir høy
  });
  eleventyConfig.addFilter("orglogo", (n) => ["svg", "webp", "png"].map((e) => `/assets/organisasjoner/${n}.${e}`).find((f) => fs.existsSync("src" + f)));
  // { lenken til saken: lydfilen } for nyhetene som har lyd
  eleventyConfig.addFilter("nyhetslyd", (saker) => JSON.stringify(Object.fromEntries((saker || [])
    .filter((n) => fs.existsSync(`.nyhetslyd/${nyhetsfil(n)}`))
    .map((n) => [new URL(n.lenke).href, `/lyd/nyheter/${nyhetsfil(n)}`]))).replace(/</g, "\\u003c"));
  eleventyConfig.addPassthroughCopy({ "src/admin/config.yml": "admin/config.yml" });
  eleventyConfig.addPassthroughCopy({ "src/_redirects": "_redirects" });
  eleventyConfig.addPassthroughCopy({ "src/favicon.ico": "favicon.ico" });

  // Alle innlegg, nyeste først (utkast tas ikke med)
  eleventyConfig.addCollection("innlegg", (api) =>
    api.getFilteredByGlob("src/posts/*.md")
      .filter((p) => !p.data.draft)
      .sort((a, b) => b.date - a.date)
  );

  // Innlegg gruppert per kategori (slug)
  eleventyConfig.addCollection("perKategori", (api) => {
    const kat = {};
    api.getFilteredByGlob("src/posts/*.md")
      .filter((p) => !p.data.draft)
      .sort((a, b) => b.date - a.date)
      .forEach((p) => (p.data.categories || []).forEach((c) => (kat[c] ||= []).push(p)));
    return kat;
  });

  // Én side per kategori og sidetall: /category/ledelse/, /category/ledelse/page/2/ ...
  eleventyConfig.addCollection("kategorisider", (api) => {
    const perSide = 12;
    const alle = api.getFilteredByGlob("src/posts/*.md")
      .filter((p) => !p.data.draft)
      .sort((a, b) => b.date - a.date);
    const kategorier = JSON.parse(fs.readFileSync("src/_data/kategorier.json", "utf8"));
    const sider = [];
    for (const k of kategorier) {
      const poster = alle.filter((p) => (p.data.categories || []).includes(k.slug));
      const antall = Math.max(1, Math.ceil(poster.length / perSide));
      for (let i = 0; i < antall; i++) {
        sider.push({
          kategori: k,
          nr: i + 1,
          antallSider: antall,
          poster: poster.slice(i * perSide, (i + 1) * perSide),
          url: `/category/${k.slug}/` + (i ? `page/${i + 1}/` : ""),
          forrige: i ? `/category/${k.slug}/` + (i > 1 ? `page/${i}/` : "") : null,
          neste: i + 1 < antall ? `/category/${k.slug}/page/${i + 2}/` : null,
        });
      }
    }
    return sider;
  });

  // Setter inn en fil uendret (forsideblokkene fra WordPress)
  eleventyConfig.addShortcode("raa", (fil) => fs.readFileSync("src/_includes/" + fil, "utf8"));
  eleventyConfig.addGlobalData("aar", new Date().getFullYear());
  eleventyConfig.addFilter("dato", (d) => {
    const x = new Date(d);
    return `${x.getDate()}. ${MND[x.getMonth()]} ${x.getFullYear()}`;
  });
  // Innlegg med lydfil i src/lyd får «Lytt til artikkelen»-knappen
  eleventyConfig.addFilter("harLyd", (slug) => fs.existsSync(`src/lyd/${slug}.mp3`));
  // Adressen får et avtrykk av filen, så ny lyd ikke skjules av en mellomlagret gammel
  const lydUrl = {};
  eleventyConfig.on("eleventy.before", () => { for (const k in lydUrl) delete lydUrl[k]; });
  eleventyConfig.addFilter("lydUrl", (slug) => (lydUrl[slug] ||=
    `/lyd/${slug}.mp3?v=${createHash("md5").update(fs.readFileSync(`src/lyd/${slug}.mp3`)).digest("hex").slice(0, 8)}`));
  eleventyConfig.addFilter("medLyd", (arr) => (arr || []).filter((p) => fs.existsSync(`src/lyd/${p.fileSlug}.mp3`)));
  eleventyConfig.addFilter("isodato", (d) => new Date(d).toISOString());
  eleventyConfig.addFilter("kategori", (slug, liste) => (liste.find((k) => k.slug === slug) || { navn: slug, slug }));
  eleventyConfig.addFilter("lesetid", (html) => {
    const ord = String(html || "").replace(/<[^>]+>/g, " ").split(/\s+/).filter(Boolean).length;
    return Math.max(1, Math.round(ord / 220));
  });
  eleventyConfig.addFilter("utdrag", (html, n = 30) => {
    const ord = String(html || "").replace(/<[^>]+>/g, " ").replace(/\s+/g, " ").trim().split(" ");
    return ord.slice(0, n).join(" ") + (ord.length > n ? " …" : "");
  });
  eleventyConfig.addFilter("ytid", (v) => { const m = String(v || "").match(/(?:youtu\.be\/|v=|embed\/|shorts\/)([\w-]{11})/); return m ? m[1] : String(v || "").trim(); });
  eleventyConfig.addFilter("limit", (arr, n) => (arr || []).slice(0, n));
  eleventyConfig.addFilter("skip", (arr, n) => (arr || []).slice(n));
  eleventyConfig.addFilter("medBilde", (arr) => (arr || []).filter((p) => p.data.image));

  return {
    dir: { input: "src", output: "_site", includes: "_includes", data: "_data" },
    markdownTemplateEngine: false,
    htmlTemplateEngine: "njk",
  };
}
