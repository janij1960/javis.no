// Henter lyden til nyhetssakene fra utgivelsen «nyhetslyd» på GitHub før siden bygges, så lydfilene ikke fyller opp repoet.
// Saker uten lyd får ingen lytteknapp. Byggingen stopper aldri på grunn av dette. «--liste» skriver bare filnavnene.
import { createHash } from "node:crypto";
import fs from "node:fs";

const filer = JSON.parse(fs.readFileSync("src/_data/nyheter.json", "utf8")).saker
  .map((n) => createHash("md5").update([n.kilde, n.tittel, n.sammendrag].join("|")).digest("hex").slice(0, 16) + ".mp3");

if (process.argv.includes("--liste")) console.log(filer.join("\n"));
else {
  fs.mkdirSync(".nyhetslyd", { recursive: true });
  const ok = await Promise.all(filer.map(async (f) => {
    if (fs.existsSync(`.nyhetslyd/${f}`)) return true;
    try {
      const r = await fetch(`https://github.com/janij1960/javis.no/releases/download/nyhetslyd/${f}`, { signal: AbortSignal.timeout(20000) });
      if (!r.ok) return false;
      fs.writeFileSync(`.nyhetslyd/${f}`, Buffer.from(await r.arrayBuffer()));
      return true;
    } catch { return false; }
  }));
  console.log(`Nyhetslyd: ${ok.filter(Boolean).length} av ${filer.length} saker har lyd`);
}
