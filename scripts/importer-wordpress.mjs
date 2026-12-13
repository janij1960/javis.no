// Gjør om en WordPress-eksport (.xml) til innlegg og sider for den statiske siden.
// Bruk:  node scripts/importer-wordpress.mjs sti/til/eksport.xml
import fs from "node:fs";
import path from "node:path";
import { XMLParser } from "fast-xml-parser";
import TurndownService from "turndown";

const fil = process.argv[2];
if (!fil) { console.error("Oppgi stien til WordPress-eksporten (.xml)"); process.exit(1); }

const parser = new XMLParser({ ignoreAttributes: false, attributeNamePrefix: "@", cdataPropName: false, textNodeName: "#text", isArray: (n) => ["item", "category", "wp:postmeta"].includes(n) });
const xml = parser.parse(fs.readFileSync(fil, "utf8"));
const items = xml.rss.channel.item || [];
const tekst = (v) => (v == null ? "" : typeof v === "object" ? (v["#text"] ?? "") : String(v));
const meta = (it, key) => { const m = (it["wp:postmeta"] || []).find((x) => tekst(x["wp:meta_key"]) === key); return m ? tekst(m["wp:meta_value"]) : ""; };

// Sider som den nye løsningen lager selv
const HOPP_OVER = new Set(["forsiden", "category", "social-feed", "fagartikler", "sok"]);

const lokal = (u) => String(u || "")
  .replace(/https?:\/\/(www\.)?javis\.no\/wp-content\//g, "/wp-content/")
  .replace(/https?:\/\/(www\.)?javis\.no\//g, "/");

// Vedlegg: id -> url
const vedlegg = {};
for (const it of items) if (tekst(it["wp:post_type"]) === "attachment") vedlegg[tekst(it["wp:post_id"])] = lokal(tekst(it["wp:attachment_url"]));

const td = new TurndownService({ headingStyle: "atx", codeBlockStyle: "fenced", bulletListMarker: "-", emDelimiter: "*" });
td.keep(["iframe", "figure", "table", "video", "audio", "script", "style", "div", "sup", "sub", "u"]);
td.addRule("figurBeholdes", { filter: (n) => n.nodeName === "FIGURE" || (n.nodeName === "DIV" && n.getAttribute("class")), replacement: (_c, n) => "\n\n" + n.outerHTML + "\n\n" });

function autop(html) {
  if (/<p[\s>]/i.test(html)) return html;
  return html.split(/\n\s*\n/).map((b) => b.trim()).filter(Boolean)
    .map((b) => (/^<(h\d|ul|ol|blockquote|figure|table|div|iframe|pre|hr)/i.test(b) ? b : `<p>${b.replace(/\n/g, "<br>")}</p>`)).join("\n");
}

function rensInnhold(html) {
  let h = tekst(html);
  h = h.replace(/<!--\s*\/?wp:[\s\S]*?-->/g, "");
  // [caption]-kortkoder -> figure
  h = h.replace(/\[caption[^\]]*\]([\s\S]*?)\[\/caption\]/g, (_m, inner) => {
    const img = (inner.match(/<a[^>]*>\s*<img[\s\S]*?>\s*<\/a>|<img[\s\S]*?>/) || [""])[0];
    return `<figure>${img}<figcaption>${inner.replace(img, "").trim()}</figcaption></figure>`;
  });
  // YouTube-lenker alene på en linje / [embed] -> innebygd video
  const yt = (url) => { const id = (url.match(/(?:youtu\.be\/|v=|embed\/|shorts\/)([\w-]{11})/) || [])[1]; return id ? `<div class="video"><iframe src="https://www.youtube-nocookie.com/embed/${id}" title="YouTube-video" loading="lazy" allowfullscreen style="width:100%;aspect-ratio:16/9;border:0"></iframe></div>` : url; };
  h = h.replace(/\[embed\]([^\[]+)\[\/embed\]/g, (_m, u) => yt(u.trim()));
  h = h.replace(/^\s*(https?:\/\/(www\.)?(youtube\.com|youtu\.be)\/\S+)\s*$/gm, (_m, u) => yt(u));
  h = autop(h);
  h = lokal(h);
  return h;
}

const ut = { posts: "src/posts", sider: "src/sider" };
for (const d of Object.values(ut)) fs.mkdirSync(d, { recursive: true });

const rapport = { innlegg: 0, utkast: 0, sider: 0, tommeSider: [], kortkoder: new Set(), hoppetOver: [] };
const fm = (o) => "---\n" + Object.entries(o).filter(([, v]) => v !== "" && v != null && !(Array.isArray(v) && !v.length))
  .map(([k, v]) => `${k}: ${JSON.stringify(v)}`).join("\n") + "\n---\n\n";

for (const it of items) {
  const type = tekst(it["wp:post_type"]);
  const status = tekst(it["wp:status"]);
  if (!["post", "page"].includes(type) || !["publish", "draft", "future", "private"].includes(status)) continue;
  let slug = decodeURIComponent(tekst(it["wp:post_name"])) || "innlegg-" + tekst(it["wp:post_id"]);
  if (type === "page" && HOPP_OVER.has(slug)) { rapport.hoppetOver.push(slug); continue; }

  const kat = (it.category || []).filter((c) => c["@domain"] === "category").map((c) => c["@nicename"]);
  const tags = (it.category || []).filter((c) => c["@domain"] === "post_tag").map((c) => tekst(c));
  const html = rensInnhold(it["content:encoded"]);
  (html.match(/\[[a-z_-]+[\s\]]/gi) || []).forEach((k) => rapport.kortkoder.add(k.slice(0, -1) + "]"));
  const markdown = td.turndown(html || "");
  const bilde = vedlegg[meta(it, "_thumbnail_id")] || "";

  const data = {
    title: tekst(it.title),
    date: tekst(it["wp:post_date"]).replace(" ", "T"),
    categories: type === "post" ? (kat.length ? kat : ["uncategorized"]) : [],
    tags: type === "post" ? tags : [],
    image: bilde,
    excerpt: tekst(it["excerpt:encoded"]).trim(),
    seoTitle: meta(it, "_yoast_wpseo_title").includes("%%") ? "" : meta(it, "_yoast_wpseo_title"),
    description: meta(it, "_yoast_wpseo_metadesc") || meta(it, "rank_math_description"),
    draft: status !== "publish" ? true : "",
    wpId: Number(tekst(it["wp:post_id"])),
  };
  if (type === "post") { status === "publish" ? rapport.innlegg++ : rapport.utkast++; }
  else { rapport.sider++; if (markdown.trim().length < 40) rapport.tommeSider.push(slug); }
  const mappe = type === "post" ? ut.posts : ut.sider;
  fs.writeFileSync(path.join(mappe, slug + ".md"), fm(data) + markdown.trim() + "\n");
}

console.log(`Innlegg: ${rapport.innlegg}  Utkast: ${rapport.utkast}  Sider: ${rapport.sider}`);
if (rapport.tommeSider.length) console.log("Sider uten innhold (laget med Elementor?):", rapport.tommeSider.join(", "));
if (rapport.hoppetOver.length) console.log("Sider som lages på nytt i den nye løsningen:", rapport.hoppetOver.join(", "));
if (rapport.kortkoder.size) console.log("Kortkoder som må sjekkes:", [...rapport.kortkoder].join(" "));
