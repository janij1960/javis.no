# javis.no – statisk versjon

Denne mappen er hele javis.no, bygget som en statisk nettside som Cloudflare Pages viser fram.
Siden er laget med Eleventy og har samme design, de samme kategoriene og de samme adressene som WordPress-siden.

## Slik er mappen bygget opp

| Mappe / fil | Hva den inneholder |
|---|---|
| `src/posts/` | Alle innlegg, én fil per innlegg (filnavnet blir adressen, f.eks. `javis.no/tittel-pa-innlegg/`) |
| `src/sider/` | Faste sider som Kirkeledelse, Kontakt og Abonner |
| `src/_data/nyheter.json` | Nyhetsrapporten på forsiden |
| `src/_data/nyhetsbilder.json` | Bildearkivet til nyhetene. Nye bilder hentes automatisk fra Wikimedia Commons når filen endres |
| `src/_data/sitater.json` | Sitatene som roterer på forsiden |
| `src/_data/fagartikler.json` | Listen over fagartikler |
| `src/_data/kategorier.json` | Kategoriene |
| `src/wp-content/uploads/` | Bildene (samme mappestruktur som i WordPress, så gamle bildelenker virker) |
| `src/assets/javis.css` | Designet (farger, skrift, topp og bunn) |
| `src/admin/` | Redigeringsverktøyet på javis.no/admin |

## Legge filene i GitHub (gjøres én gang)

Siden har flere hundre filer, og nettsiden til GitHub tar bare 100 filer om gangen. Bruk derfor GitHub Desktop:

1. Gå til github.com/janij1960/javis.no og trykk **Set up in GitHub Desktop**. Velg en mappe på Macen.
2. Pakk ut **javis-no.zip** i den mappen.
3. Pakk ut **javis-bilder.zip** inne i mappen `src`, slik at bildene havner i `src/wp-content/uploads/`.
4. I GitHub Desktop: skriv «Første versjon» nederst til venstre, trykk **Commit to main** og så **Publish branch** (eller **Push origin**).

## Koble til Cloudflare Pages (gjøres én gang)

1. Logg inn på Cloudflare og gå til **Workers & Pages → Create → Pages → Connect to Git**.
2. Velg repoet **janij1960/javis.no**.
3. Fyll inn:
   - **Framework preset:** None
   - **Build command:** `npm run build`
   - **Build output directory:** `_site`
4. Trykk **Save and Deploy**. Etter et par minutter ligger siden på en adresse som slutter på `.pages.dev`, så du kan se på den før du flytter domenet.
5. Når alt ser riktig ut: under **Custom domains** legger du til `javis.no`. Først da peker domenet til den nye siden.

## Skrive nye innlegg

Gå til **javis.no/admin** (eller `…pages.dev/admin` før domenet er flyttet), logg inn med GitHub og trykk **Innlegg → Nytt**.
Velg kategori, skriv teksten, legg til toppbilde og trykk **Lagre**. Siden oppdateres av seg selv etter et minutt eller to.

## Når WordPress-eksporten skal hentes inn

```
npm install
node scripts/importer-wordpress.mjs eksport.xml
```
