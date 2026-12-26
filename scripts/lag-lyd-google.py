"""Lager lydfil (src/lyd/<innlegg>.mp3) med Google Chirp 3: HD på norsk. Kjøres av .github/workflows/lyd-google.yml.

Bruk:  npm run build
       GOOGLE_TTS_KEY=... python scripts/lag-lyd-google.py <stemme> <innlegg> [<innlegg> ...]
<stemme> er f.eks. Charon. Hele setninger på engelsk leses av samme stemme på engelsk.
Teller: scripts/google-tegn.json viser hvor mange tegn som er sendt hver måned. Google har 1 million gratis tegn i måneden,
og kjøringen stopper før noe sendes hvis den ville gitt mer enn MAKS_TEGN den måneden. «--reserver» før <stemme> fører
tegnene opp i telleren uten å sende noe. Den vanlige kjøringen etterpå retter tallet til det som faktisk ble sendt.
"""
import base64, datetime, importlib.util, io, json, os, re, subprocess, sys, tempfile, time, urllib.error, urllib.request, wave
from pathlib import Path
from zoneinfo import ZoneInfo

ROT = Path(__file__).resolve().parent.parent
_s = importlib.util.spec_from_file_location("lag_lyd", ROT / "scripts/lag-lyd.py")
L = importlib.util.module_from_spec(_s); _s.loader.exec_module(L)
HZ, MAKS_TEGN, MAKS_BIT = 24000, 950_000, 900
TELLER = ROT / "scripts/google-tegn.json"
SENDT = 0

def maaned():
    return datetime.datetime.now(ZoneInfo("America/Los_Angeles")).strftime("%Y-%m")    # Google regner måneden etter amerikansk tid

def tell(mnd, endring):
    d = json.loads(TELLER.read_text()) if TELLER.exists() else {}
    d[mnd] = max(0, d.get(mnd, 0) + endring)
    TELLER.write_text(json.dumps(d, indent=1) + "\n")
    return d[mnd]

def biter(slug):
    """(type, språk, tekst) for hver bit som sendes: avsnitt, delt ved setninger når de er lange."""
    for type_, t in L.avsnitt((ROT / f"_site/{slug}/index.html").read_text("utf8")):
        buf, spraak = "", None
        for s in L.setninger(t):
            sp = "en-US" if L.er_engelsk(s) else "nb-NO"
            if buf and (sp != spraak or len(buf) + len(s) > MAKS_BIT): yield type_, spraak, buf; buf = ""
            buf, spraak = (buf + " " + s).strip(), sp
        if buf: yield type_, spraak, buf
        yield "slutt", None, ""

def les(tekst, spraak, stemme):
    data = json.dumps({"input": {"text": tekst}, "voice": {"languageCode": spraak, "name": f"{spraak}-Chirp3-HD-{stemme}"},
                       "audioConfig": {"audioEncoding": "LINEAR16", "sampleRateHertz": HZ}}).encode()
    global SENDT
    for forsok in range(5):
        SENDT += len(tekst)                        # også mislykkede forsøk telles, for sikkerhets skyld
        try:
            r = urllib.request.Request("https://texttospeech.googleapis.com/v1/text:synthesize", data,
                                       {"Content-Type": "application/json", "X-Goog-Api-Key": os.environ["GOOGLE_TTS_KEY"].strip()})
            with urllib.request.urlopen(r, timeout=120) as f: lyd = base64.b64decode(json.load(f)["audioContent"])
            with wave.open(io.BytesIO(lyd)) as w: return w.readframes(w.getnframes())
        except urllib.error.HTTPError as e:
            melding = e.read().decode("utf8", "replace")
            if e.code not in (429, 500, 502, 503, 504) or forsok == 4: sys.exit(f"Google svarte {e.code}: {melding}")
        except urllib.error.URLError as e:
            if forsok == 4: sys.exit(f"Fikk ikke kontakt med Google: {e}")
        time.sleep(5 * 2 ** forsok)

def lag(stemme, slug, deler):
    pause = lambda s: b"\0\0" * int(s * HZ)
    ut = [pause(.3)]
    for type_, spraak, t in deler:
        if type_ == "slutt": ut.append(pause(.45)); continue
        if type_ == "h": ut.append(pause(.35))
        ut += [les(t, spraak, stemme), pause(.15)]
    mp3 = ROT / f"src/lyd/{slug}.mp3"
    with tempfile.NamedTemporaryFile(suffix=".wav") as f:
        with wave.open(f.name, "wb") as w:
            w.setnchannels(1); w.setsampwidth(2); w.setframerate(HZ); w.writeframes(b"".join(ut))
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", f.name, "-af", "loudnorm=I=-16:TP=-1.5",
                        "-ar", "24000", "-ac", "1", "-b:a", "48k", str(mp3)], check=True)
    print(slug, f"{sum(map(len, ut)) / 2 / HZ / 60:.1f} min", flush=True)

if __name__ == "__main__":
    a = sys.argv[1:]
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
    try:
        for s, d in alt.items(): lag(stemme, s, d)
    finally:
        print(f"Sendt {SENDT} tegn. Brukt i {mnd}: {tell(mnd, SENDT - tegn)} av {MAKS_TEGN}.", flush=True)
