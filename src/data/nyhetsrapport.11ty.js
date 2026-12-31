// Nyhetsrapporten i samme HTML-form som det gamle WordPress-innlegget (brukes av forsidekarusellen)
const MND = ["januar","februar","mars","april","mai","juni","juli","august","september","oktober","november","desember"];
const esc = (s) => String(s || "").replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;").replace(/"/g, "&quot;");
const dato = (d) => { const x = new Date(d); return `${x.getDate()}. ${MND[x.getMonth()]} ${x.getFullYear()}`; };
const bilde = (b) => (b ? ` data-bilde="${esc(b.fil)}" data-tekst="${esc(b.tekst)}" data-foto="${esc(b.foto)}" data-side="${esc(b.side)}"` : "");
export default class {
  data() { return { permalink: "/data/nyhetsrapport.json", eleventyExcludeFromCollections: true }; }
  render({ nyheter }) {
    const s = nyheter.saker || [];
    const html = (s.length ? `<p class="nr-oppdatert">Sist oppdatert: ${dato(s.map((n) => n.dato).sort().pop())}</p>` : "") +
      s.map((n) => `<div class="nr-kort"${bilde(this.nyhetsbilde(n))}><span class="nr-kilde">${esc(n.kilde)}</span><span class="nr-dato">${dato(n.dato)}</span><h3>${esc(n.tittel)}</h3><p>${esc(n.sammendrag)}</p><a href="${esc(n.lenke)}">Les saken →</a></div>`).join("\n");
    return JSON.stringify({ id: 13175, content: { rendered: html } });
  }
}
