#!/usr/bin/env python3
"""Henter bildene i src/_data/nyhetsbilder.json fra Wikimedia Commons (kjøres av .github/workflows/nyhetsbilder.yml).

Nye bilder legges inn med bare «id», «tekst», «emner» og enten «commons» (filnavnet, «File:…») eller «wikipedia»
(tittelen på en engelsk Wikipedia-artikkel om et sted, en bygning eller en ting; da brukes hovedbildet i artikkelen). Skriptet kontrollerer at
lisensen er fri, lagrer et lite bilde i src/wp-content/uploads/nyheter/<id>.webp og fyller ut fotograf, lisens og side.
Bilder som ikke kan brukes, får feltet «feil» og vises aldri på siden."""
import io, json, pathlib, re, time, urllib.parse, urllib.request
from PIL import Image, ImageOps

ROT = pathlib.Path(__file__).resolve().parent.parent
FIL, MAPPE = ROT / "src/_data/nyhetsbilder.json", ROT / "src/wp-content/uploads/nyheter"
UA = {"User-Agent": "javis.no-bildearkiv/1.0 (https://javis.no)"}
FRI = re.compile(r"^(public domain|pd\b|cc0|cc by(-sa)? \d)", re.I)

def hent(url):
    for i in range(6):
        try: return urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=60).read()
        except Exception as e: feil = e; time.sleep(4 * (i + 1))
    raise RuntimeError(f"nedlasting feilet: {feil}")

def ren(html): return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", html or "")).strip()

def main():
    data = json.loads(FIL.read_text("utf8")); MAPPE.mkdir(parents=True, exist_ok=True)
    for b in data["bilder"]:
        ut = MAPPE / f"{b['id']}.webp"
        if ut.exists() or b.get("feil") or not (b.get("commons") or b.get("wikipedia")): continue
        if not re.fullmatch(r"[a-z0-9-]+", b["id"]): b["feil"] = "ugyldig id"; continue
        try:
            if not b.get("commons"):
                q = urllib.parse.urlencode(dict(action="query", format="json", titles=b["wikipedia"], redirects=1, prop="pageimages", piprop="name"))
                s = next(iter(json.loads(hent("https://en.wikipedia.org/w/api.php?" + q))["query"]["pages"].values()))
                if not s.get("pageimage"): b["feil"] = "artikkelen har ikke noe bilde"; continue
                b["commons"] = "File:" + s["pageimage"].replace("_", " ")
            q = urllib.parse.urlencode(dict(action="query", format="json", titles=b["commons"], redirects=1, prop="imageinfo",
                iiprop="url|extmetadata|mime", iiurlwidth=960, iiextmetadatafilter="LicenseShortName|Artist"))
            side = next(iter(json.loads(hent("https://commons.wikimedia.org/w/api.php?" + q))["query"]["pages"].values()))
            if "imageinfo" not in side: b["feil"] = "finnes ikke på Commons"; continue
            i = side["imageinfo"][0]; m = i.get("extmetadata", {}); lisens = ren(m.get("LicenseShortName", {}).get("value"))
            if not FRI.match(lisens): b["feil"] = f"ikke fri lisens: {lisens or 'ukjent'}"; continue
            bilde = Image.open(io.BytesIO(hent(i["thumburl"]))).convert("RGB")
            ImageOps.fit(bilde, (480, 360), Image.LANCZOS, centering=(b.get("x", .5), b.get("y", .5))).save(ut, quality=78, method=6)
            b.update(fotograf=ren(m.get("Artist", {}).get("value"))[:70] or "ukjent", lisens=lisens, side=i["descriptionurl"])
            print("hentet", b["id"], lisens, flush=True); time.sleep(.3)
        except Exception as e: print("prøver igjen neste gang:", b["id"], e, flush=True)
    FIL.write_text(json.dumps(data, ensure_ascii=False, indent=1) + "\n", "utf8")

main()
