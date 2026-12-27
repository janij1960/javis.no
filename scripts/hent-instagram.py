#!/usr/bin/env python3
"""Henter de nyeste Instagram-innleggene til karusellen på forsiden (maks GRENSE).

Kjøres av .github/workflows/instagram.yml. Trenger hemmeligheten INSTAGRAM_TOKEN.
Går noe galt mot Instagram, endres ingenting, og siden beholder bildene den har.
Nøkkelen varer i 60 dager og fornyes ukentlig. Den fornyede nøkkelen lagres kryptert
(AES-256) i scripts/instagram-nokkel.enc, låst med INSTAGRAM_TOKEN. Repoet er åpent:
nøkkelen må aldri skrives ut, heller ikke som del av en adresse i en feilmelding.
"""
import io, json, os, pathlib, re, subprocess, sys, time, urllib.error, urllib.parse, urllib.request
from PIL import Image, ImageOps

GRENSE = 100
KONTO = "jijenssen"
API = os.environ.get("INSTAGRAM_API", "https://graph.instagram.com")
ROT = pathlib.Path(__file__).resolve().parent.parent
DATA = ROT / "src/_data/instagram.json"
MAPPE = ROT / "src/wp-content/uploads/instagram"
NETT = "/wp-content/uploads/instagram/"
LAGRET = ROT / "scripts/instagram-nokkel.enc"
FORNY_ETTER = 7 * 86400


def krypt(inn, passord, lukk):
    return subprocess.run(["openssl", "enc", "-aes-256-cbc", "-pbkdf2", "-iter", "600000", "-a", "-A",
                           "-pass", "env:IG_PASS"] + ([] if lukk else ["-d"]), input=inn.encode(),
                          capture_output=True, env={**os.environ, "IG_PASS": passord})


def hent(sti, **felt):
    try:
        with urllib.request.urlopen(f"{API}/{sti}?{urllib.parse.urlencode(felt)}", timeout=40) as r:
            return json.load(r)
    except urllib.error.HTTPError as e:
        try:
            m = json.load(e).get("error", {})
            grunn = f"kode {m.get('code')}, {m.get('type')}"
        except Exception:
            grunn = "ukjent"
        sys.exit(f"Instagram svarte {e.code} på {sti.split('/')[-1]} ({grunn}). Ingenting er endret.")
    except (urllib.error.URLError, TimeoutError, ValueError) as e:
        sys.exit(f"Fikk ikke svar fra Instagram ({type(e).__name__}). Ingenting er endret.")


def skjul(n):
    if os.environ.get("GITHUB_ACTIONS"):
        print(f"::add-mask::{n}")


def finn_nokkel(hemmelig):
    """Bruker den fornyede nøkkelen hvis den hører til dagens hemmelighet, ellers hemmeligheten selv."""
    if LAGRET.exists():
        r = krypt(LAGRET.read_text().strip(), hemmelig, False)
        try:
            d = json.loads(r.stdout) if r.returncode == 0 else None
            if d:
                skjul(d["n"])
                return d["n"], d["t"]
        except (ValueError, KeyError, TypeError):
            pass
    return hemmelig, None


def lagre_nokkel(nokkel, hemmelig, tid):
    r = krypt(json.dumps({"n": nokkel, "t": tid}), hemmelig, True)
    if r.returncode == 0:
        LAGRET.write_text(r.stdout.decode() + "\n")


def forny(nokkel, hemmelig, sist):
    naa = int(time.time())
    if sist is None:                       # ny nøkkel må være minst et døgn gammel før den kan fornyes
        return lagre_nokkel(nokkel, hemmelig, naa)
    if naa - sist < FORNY_ETTER:
        return
    try:
        q = urllib.parse.urlencode({"grant_type": "ig_refresh_token", "access_token": nokkel})
        with urllib.request.urlopen(f"{API}/refresh_access_token?{q}", timeout=40) as r:
            ny = json.load(r)["access_token"]
    except Exception as e:                 # prøves igjen i morgen; det er mange uker å gå på
        print(f"::warning::Nøkkelen ble ikke fornyet ({type(e).__name__}). Prøver igjen neste gang.")
        return
    skjul(ny)
    lagre_nokkel(ny, hemmelig, naa)
    print("Nøkkelen er fornyet.")


def kode(lenke):
    m = re.search(r"/(?:p|reel|reels|tv)/([\w-]+)", lenke or "")
    return m and m.group(1)


def bildeadresse(m):
    barn = (m.get("children") or {}).get("data") or []
    for x in [m, *barn]:
        u = x.get("thumbnail_url") if x.get("media_type") == "VIDEO" else x.get("media_url")
        if u:
            return u


def last_ned(url, fil):
    with urllib.request.urlopen(url, timeout=60) as r:
        b = ImageOps.exif_transpose(Image.open(io.BytesIO(r.read()))).convert("RGB")
    f = 640 / min(b.size)
    if f < 1:
        b = b.resize((round(b.width * f), round(b.height * f)), Image.LANCZOS)
    MAPPE.mkdir(parents=True, exist_ok=True)
    b.save(fil, "WEBP", quality=80)


def main():
    hemmelig = os.environ.get("INSTAGRAM_TOKEN", "").strip()
    if not hemmelig:
        print("INSTAGRAM_TOKEN er ikke lagt inn ennå. Gjør ingenting.")
        return
    nokkel, sist = finn_nokkel(hemmelig)
    meg = hent("me", fields="user_id,username", access_token=nokkel)
    if meg.get("username") != KONTO:
        sys.exit(f"Nøkkelen hører til en annen konto enn {KONTO}. Ingenting er endret.")
    felt = "caption,media_type,media_url,thumbnail_url,permalink,children{media_type,media_url,thumbnail_url}"
    alle, etter = [], None
    while len(alle) < GRENSE:
        svar = hent("me/media", fields=felt, limit=50, access_token=nokkel, **({"after": etter} if etter else {}))
        side = svar.get("data") or []
        alle += side
        ny = ((svar.get("paging") or {}).get("cursors") or {}).get("after")
        if not side or not ny or ny == etter:
            break
        etter = ny

    data = json.loads(DATA.read_text())
    gamle = {kode(i["lenke"]): i for i in data["innlegg"]}
    ut, nye, sett = [], 0, set()
    for m in alle[:GRENSE]:
        k = kode(m.get("permalink"))
        if not k or k in sett:
            continue
        sett.add(k)
        if k in gamle and (ROT / "src" / gamle[k]["bilde"].lstrip("/")).exists():
            ut.append(gamle[k])
            continue
        try:
            last_ned(bildeadresse(m), MAPPE / f"{k}.webp")
        except Exception as e:
            print(f"::warning::Hoppet over {k}: fikk ikke bildet ({type(e).__name__})")
            continue
        nye += 1
        ut.append({"lenke": m["permalink"], "bilde": f"{NETT}{k}.webp",
                   "tekst": (m.get("caption") or "Bilde fra Instagram").strip()[:300],
                   "type": {"CAROUSEL_ALBUM": "album", "VIDEO": "video"}.get(m.get("media_type"), "bilde")})
    if not ut:
        sys.exit("Fikk ingen innlegg fra Instagram. Ingenting er endret.")
    if ut != data["innlegg"]:
        data["innlegg"] = ut
        DATA.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n")
    brukt = {pathlib.Path(i["bilde"]).name for i in ut}
    for f in MAPPE.glob("*.webp"):
        if f.name not in brukt:
            f.unlink()
    print(f"{len(ut)} innlegg i karusellen, {nye} nye bilder hentet.")
    forny(nokkel, hemmelig, sist)


if __name__ == "__main__":
    main()
