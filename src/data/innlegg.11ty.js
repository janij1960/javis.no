// Lager /data/innlegg.json: alle innlegg i samme form som WordPress sitt REST-API,
// slik at forsidens karuseller (kopiert fra WordPress) virker uendret.
import fs from "node:fs";

function tekstFra(fil) {
  const r = fs.readFileSync(fil, "utf8").replace(/^---[\s\S]*?---/, "");
  return r.replace(/<[^>]+>/g, " ").replace(/!\[[^\]]*\]\([^)]*\)/g, " ").replace(/\[([^\]]*)\]\([^)]*\)/g, "$1")
    .replace(/[#*_>`\\]/g, "").replace(/\s+/g, " ").trim();
}
const esc = (s) => String(s).replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;");

export default class {
  data() { return { permalink: "/data/innlegg.json", eleventyExcludeFromCollections: true }; }
  render({ collections, kategorier }) {
    const kat = Object.fromEntries(kategorier.map((k) => [k.slug, k]));
    const ut = collections.innlegg.map((p) => {
      const d = p.data;
      const ord = tekstFra(p.inputPath).split(" ");
      const utdrag = d.excerpt ? esc(d.excerpt) : esc(ord.slice(0, 55).join(" ")) + (ord.length > 55 ? " [&hellip;]" : "");
      const kats = (d.categories || []).map((s) => kat[s] || { id: 1, navn: s, slug: s });
      const bilde = d.image || "";
      const str = { source_url: bilde };
      return {
        id: d.wpId || 0,
        date: new Date(p.date).toISOString().slice(0, 19),
        link: p.url,
        slug: p.fileSlug,
        title: { rendered: esc(d.title) },
        excerpt: { rendered: "<p>" + utdrag + "</p>\n" },
        categories: kats.map((k) => k.id),
        tags: [],
        author: 1,
        featured_media: bilde ? 1 : 0,
        _embedded: {
          author: [{ id: 1, name: "Jan Inge Jenssen" }],
          "wp:featuredmedia": bilde ? [{ source_url: bilde, media_details: { sizes: { full: str, large: str, medium_large: str, medium: str, thumbnail: str } } }] : [],
          "wp:term": [kats.map((k) => ({ id: k.id, name: k.navn, slug: k.slug, taxonomy: "category" })), []],
        },
      };
    });
    return JSON.stringify(ut);
  }
}
