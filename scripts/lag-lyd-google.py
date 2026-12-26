"""Lager lydfil (src/lyd/<innlegg>.mp3) med Google Chirp 3: HD på norsk. Kjøres av .github/workflows/lyd-google.yml.

Bruk:  npm run build
       GOOGLE_TTS_KEY=... python scripts/lag-lyd-google.py <stemme> <innlegg> [<innlegg> ...]
<stemme> er f.eks. Charon. Hele setninger på engelsk leses av samme stemme på engelsk.
Nyhetene: «python scripts/lag-lyd-google.py --nyheter <stemme>» lager lyd til sakene i src/_data/nyheter.json som mangler det.
Filene legges i .nyhetslyd/ og lagres som vedlegg til utgivelsen «nyhetslyd» på GitHub (.github/workflows/lyd-nyheter.yml).
Kontroll: hvert avsnitt som har uventet lengde, lange hull eller nesten ikke lyd, leses inn på nytt.
Teller: scripts/google-tegn.json viser hvor mange tegn som er sendt hver måned. Google har 1 million gratis tegn i måneden,
og kjøringen stopper før noe sendes hvis den ville gitt mer enn MAKS_TEGN den måneden. «--reserver» før <stemme> fører
tegnene opp i telleren uten å sende noe. Den vanlige kjøringen etterpå retter tallet til det som faktisk ble sendt.
"""
import array, base64, datetime, hashlib, importlib.util, io, json, os, re, subprocess, sys, tempfile, threading, time, urllib.error, urllib.request, wave
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from zoneinfo import ZoneInfo

ROT = Path(__file__).resolve().parent.parent
_s = importlib.util.spec_from_file_location("lag_lyd", ROT / "scripts/lag-lyd.py")
L = importlib.util.module_from_spec(_s); _s.loader.exec_module(L)
HZ, MAKS_TEGN, MAKS_BIT = 24000, 980_000, 900
TELLER = ROT / "scripts/google-tegn.json"
SENDT, LAAS = 0, threading.Lock()
L.UTTALE["norsk"].pop("fibromyalgi", None)           # omskriving som bare den gamle stemmen trengte
ENGELSK = {"selvoppfyllende-profetier": "Self-fulfilling prophecies"}      # hele artikler på engelsk, med tittelen som leses

def maaned():
    return datetime.datetime.now(ZoneInfo("America/Los_Angeles")).strftime("%Y-%m")    # Google regner måneden etter amerikansk tid

def tell(mnd, endring):
    d = json.loads(TELLER.read_text()) if TELLER.exists() else {}
    d[mnd] = max(0, d.get(mnd, 0) + endring)
    TELLER.write_text(json.dumps(d, indent=1) + "\n")
    return d[mnd]

def biter(slug):
    """(type, språk, tekst) for hver bit som sendes: avsnitt, delt ved setninger når de er lange."""
    for nr, (type_, t) in enumerate(L.avsnitt((ROT / f"_site/{slug}/index.html").read_text("utf8"))):
        if nr == 0: t = ENGELSK.get(slug, t)
        buf, spraak = "", None
        for s in L.setninger(t):
            sp = "en-US" if slug in ENGELSK or L.er_engelsk(s) else "nb-NO"
            if buf and (sp != spraak or len(buf) + len(s) > MAKS_BIT): yield type_, spraak, buf; buf = ""
            buf, spraak = (buf + " " + s).strip(), sp
        if buf: yield type_, spraak, buf
        yield "slutt", None, ""

class Feil(Exception): pass

def hent(tekst, spraak, stemme):
    data = json.dumps({"input": {"text": tekst}, "voice": {"languageCode": spraak, "name": f"{spraak}-Chirp3-HD-{stemme}"},
                       "audioConfig": {"audioEncoding": "LINEAR16", "sampleRateHertz": HZ}}).encode()
    global SENDT
    for forsok in range(6):
        with LAAS: SENDT += len(tekst)             # også mislykkede forsøk telles, for sikkerhets skyld
        try:
            r = urllib.request.Request("https://texttospeech.googleapis.com/v1/text:synthesize", data,
                                       {"Content-Type": "application/json", "X-Goog-Api-Key": os.environ["GOOGLE_TTS_KEY"].strip()})
            with urllib.request.urlopen(r, timeout=120) as f: lyd = base64.b64decode(json.load(f)["audioContent"])
            with wave.open(io.BytesIO(lyd)) as w: return w.readframes(w.getnframes())
        except urllib.error.HTTPError as e:
            melding = e.read().decode("utf8", "replace")
            if e.code == 429:
                with LAAS: SENDT -= len(tekst)     # avvist på grunn av fart, ikke lest
            if e.code not in (429, 500, 502, 503, 504) or forsok == 5: raise Feil(f"Google svarte {e.code}: {melding}")
        except (urllib.error.URLError, TimeoutError, ConnectionError) as e:
            if forsok == 5: raise Feil(f"Fikk ikke kontakt med Google: {e}")
        time.sleep(5 * 2 ** forsok)

def avvik(lyd, tekst, spraak="nb-NO"):
    """Hva som eventuelt er galt med lyden: avkuttet, for lang, hull i midten eller for svak. Tom tekst når den er god."""
    a = array.array("h", lyd); sek = len(a) / HZ; n = HZ // 20
    niva = [max(map(abs, a[i:i + n]), default=0) for i in range(0, len(a), n)]
    if not niva or max(niva) < 2000: return "nesten ikke lyd"
    hoert = [i for i, x in enumerate(niva) if x > 300]
    hull = max((j - i for i, j in zip(hoert, hoert[1:])), default=0) / 20
    if hull > 2.5: return f"{hull:.1f} s stillhet"
    tale = (hoert[-1] - hoert[0] + 1) / 20
    if len(tekst) >= 60 and not 8 <= len(tekst) / tale <= (28 if spraak == "en-US" else 23): return f"{len(tekst) / tale:.1f} tegn i sekundet"
    return f"{sek:.0f} s for {len(tekst)} tegn" if len(tekst) < 60 and sek > 12 else ""

def les(tekst, spraak, stemme):
    try:
        for forsok in range(3):
            lyd = hent(tekst, spraak, stemme); galt = avvik(lyd, tekst, spraak)
            if not galt: return lyd
            print(f"  {'LEST INN PÅ NYTT' if forsok < 2 else 'SJEKK'} ({galt}): {tekst[:70]}", flush=True)
        return lyd
    except Feil as e:
        # Google avviser enkelte svært lange setninger: del ved et komma nær midten
        k = [m.end() for m in re.finditer(r"[,;:] ", tekst)]
        if "400" not in str(e) or "long" not in str(e) or not k: raise
        m = min(k, key=lambda x: abs(x - len(tekst) / 2))
        return les(tekst[:m].strip(), spraak, stemme) + les(tekst[m:].strip(), spraak, stemme)

def lag(stemme, slug, deler, mp3=None):
    pause = lambda s: b"\0\0" * int(s * HZ)
    ut = [pause(.3)]
    with ThreadPoolExecutor(4) as ex: lyder = list(ex.map(lambda d: d[2] and les(d[2], d[1], stemme), deler))
    for (type_, spraak, t), lyd in zip(deler, lyder):
        if type_ == "slutt": ut.append(pause(.45)); continue
        if type_ == "h": ut.append(pause(.35))
        ut += [lyd, pause(.15)]
    mp3 = mp3 or ROT / f"src/lyd/{slug}.mp3"
    with tempfile.NamedTemporaryFile(suffix=".wav") as f:
        with wave.open(f.name, "wb") as w:
            w.setnchannels(1); w.setsampwidth(2); w.setframerate(HZ); w.writeframes(b"".join(ut))
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", f.name, "-af", "loudnorm=I=-16:TP=-1.5",
                        "-ar", "24000", "-ac", "1", "-b:a", "48k", str(mp3)], check=True)
    print(slug, f"{sum(map(len, ut)) / 2 / HZ / 60:.1f} min", flush=True)

class Alle:
    def __contains__(self, x): return True

def nyheter(stemme):
    """Lager lyd til nyhetssakene som mangler det, nyeste først, så langt månedsgrensen rekker."""
    L.UTTALE["forbokstaver"] = Alle()              # IDF, FBI, MS osv. skal leses som forkortelser
    mappe = ROT / ".nyhetslyd"; mappe.mkdir(exist_ok=True)
    finnes = set(os.environ.get("FINNES", "").split()); mnd = maaned(); feil = []
    for n in json.loads((ROT / "src/_data/nyheter.json").read_text("utf8"))["saker"]:
        # samme avtrykk regnes ut i eleventy.config.js og scripts/hent-nyhetslyd.mjs
        id_ = hashlib.md5("|".join([n["kilde"], n["tittel"], n["sammendrag"]]).encode()).hexdigest()[:16]
        if f"{id_}.mp3" in finnes: continue
        finnes.add(f"{id_}.mp3")
        deler = [(ty, "nb-NO", " ".join(L.setninger(L.tilrettelegg(t)))) for ty, t in
                 (("h", n["tittel"]), ("p", n["sammendrag"]), ("p", "Kilde: " + n["kilde"]))]
        tegn = sum(len(t) for *_, t in deler)
        if tell(mnd, 0) + tegn > MAKS_TEGN - 5000:       # litt av kvoten holdes av til nye artikler
            print("Månedsgrensen er nådd. Resten av nyhetene får ikke lyd før neste måned."); break
        foer = SENDT
        try: lag(stemme, n["tittel"], deler, mappe / f"{id_}.mp3")
        except Feil as e:
            feil.append(n["tittel"]); print(f"FEIL {n['tittel']}: {e}", flush=True)
        tell(mnd, SENDT - foer)
        if len(feil) >= 3: break
    print(f"Sendt {SENDT} tegn. Brukt i {mnd}: {tell(mnd, 0)} av {MAKS_TEGN}.")
    if feil: sys.exit(f"Mangler: {feil}")

if __name__ == "__main__":
    a = sys.argv[1:]
    if a[0] == "--nyheter": nyheter(a[1]); sys.exit()
    reserver = a[0] == "--reserver"
    stemme, *slugs = a[1:] if reserver else a
    slugs = list(dict.fromkeys(slugs))
    if not slugs or any(not re.fullmatch(r"[\w-]+", s) or not (ROT / f"_site/{s}/index.html").exists() for s in slugs): sys.exit(f"Ukjent innlegg: {slugs}")
    if not os.environ.get("GOOGLE_TTS_KEY"): sys.exit("Nøkkelen mangler: legg den inn i GitHub som GOOGLE_TTS_KEY.")
    alt = {s: list(biter(s)) for s in slugs}
    tegn = sum(len(t) for d in alt.values() for *_, t in d)
    if reserver:
        mnd = maaned(); brukt = tell(mnd, 0)
        print(f"{tegn} tegn i {len(slugs)} artikler. Brukt i {mnd}: {brukt} av {MAKS_TEGN}.", flush=True)
        if brukt + tegn > MAKS_TEGN: sys.exit(f"Stoppet: dette ville gitt {brukt + tegn} tegn denne måneden. Ingenting er sendt til Google.")
        tell(mnd, tegn)
        if os.environ.get("GITHUB_ENV"): open(os.environ["GITHUB_ENV"], "a").write(f"TEGN_MND={mnd}\n")
        sys.exit()
    mnd = os.environ.get("TEGN_MND") or sys.exit("Kjør med --reserver først, og sett TEGN_MND.")
    feil = []
    try:
        for s, d in alt.items():
            try: lag(stemme, s, d)
            except Feil as e:
                feil.append(s); print(f"FEIL {s}: {e}", flush=True)
                if len(feil) >= 3: sys.exit("Stoppet etter tre feil.")
    finally:
        print(f"Sendt {SENDT} tegn. Brukt i {mnd}: {tell(mnd, SENDT - tegn)} av {MAKS_TEGN}.", flush=True)
    if feil: sys.exit(f"Mangler: {feil}")
