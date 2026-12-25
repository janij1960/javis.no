"""Lager lydfil (src/lyd/<innlegg>.mp3) av innlegg med den åpne norske stemmen «Talesyntese» (Piper, CC0).

Bruk:  npm run build
       pip install piper-tts        (ffmpeg må også være installert)
       python scripts/lag-lyd.py <stemme.onnx> <innlegg> [<innlegg> ...]
Uttalen styres i scripts/uttale.json. Teksten i artikkelen endres ikke.
  "engelsk": navn og uttrykk som skal uttales på engelsk (verdien er lydskrift, tilpasset lydene stemmen mestrer)
  "norsk_lyd": norske ord der regelsettet legger trykket feil (verdien er lydskrift)
  "norsk":   ord som skal leses som om de var skrevet annerledes på norsk
"""
import json, re, subprocess, sys, tempfile, wave
from html.parser import HTMLParser
from pathlib import Path
import numpy as np

ROT = Path(__file__).resolve().parent.parent
UTTALE = json.loads((ROT / "scripts/uttale.json").read_text("utf8"))
BLOKK = {"p", "li", "h1", "h2", "h3", "h4", "h5", "h6"}
HOPP = {"figure", "figcaption", "script", "style", "iframe", "video", "audio", "table", "pre", "sup"}
SMAA = "null en to tre fire fem seks sju åtte ni ti elleve tolv tretten fjorten femten seksten sytten atten nitten".split()
TIERE = ["", "", "tjue", "tretti", "førti", "femti", "seksti", "sytti", "åtti", "nitti"]


class Artikkel(HTMLParser):
    """Henter tittelen og avsnittene i .jv-innhold."""
    def __init__(self):
        super().__init__()
        self.ut, self.buf, self.tag, self.dyp, self.hopp, self.h1 = [], [], None, 0, 0, False

    def handle_starttag(self, t, a):
        kl = dict(a).get("class") or ""
        if t == "div" and (self.dyp or "jv-innhold" in kl.split()): self.dyp += 1
        if t in HOPP: self.hopp += 1
        if (self.dyp or (t == "h1" and not self.h1)) and t in BLOKK: self.tom(); self.tag = t
        if t == "h1": self.h1 = True
        if t == "br" and self.dyp: self.tom("br")

    def handle_endtag(self, t):
        if t in HOPP: self.hopp = max(0, self.hopp - 1)
        if t in BLOKK: self.tom(); self.tag = None
        if t == "div" and self.dyp: self.dyp -= 1

    def handle_data(self, d):
        if self.tag and not self.hopp: self.buf.append(d)

    def tom(self, slutt=None):
        t = re.sub(r"\s+", " ", "".join(self.buf)).strip()
        self.buf = []
        if t: self.ut.append(("h" if (self.tag or "").startswith("h") or slutt == "br" and len(t) < 90 else "p", t))


def under100(n):
    return SMAA[n] if n < 20 else TIERE[n // 10] + (" " + SMAA[n % 10] if n % 10 else "")

def aar(m):
    n = int(m[0])
    if 2000 <= n < 2010: return "to tusen" + (f" og {SMAA[n - 2000]}" if n > 2000 else "")
    a, b = divmod(n, 100)
    return under100(a) + (" " + under100(b) if b >= 10 else " hundre" + (f" og {SMAA[b]}" if b else ""))

def tilrettelegg(t):
    """Rydder teksten for opplesning: lenker, tall, forkortelser og løse bindestreker."""
    t = re.sub(r"https?://\S+", "", t).replace("\u00ad", "")
    for fra, til in UTTALE["rett_tekst"].items():
        t = re.sub(r"(?<!\w)" + re.escape(fra) + r"(?!\w)", til, t)
    for fra, til in UTTALE["norsk"].items():
        t = re.sub(r"(?<!\w)" + re.escape(fra) + r"(?!\w)", til, t)
    t = re.sub(r"(?<=\d) (?=\d{3}\b)", "", t)                       # 30 000
    t = re.sub(r"(\d),(\d)", r"\1 komma \2", t)
    t = re.sub(r"(?<=\d)[–-](?=\d)", " til ", t)
    t = re.sub(r"(?<![\d.,])(1[1-9]\d\d|20\d\d)(?![\d.,]\d|\d| (kroner|personer|prosent|mennesker|medlemmer))", aar, t)
    t = re.sub(r"[«»“”„\"]", "", t)
    t = re.sub(r"\s*[()]\s*|\s+[–—-]\s+", ", ", t).replace("/", " eller ")
    return re.sub(r"\s+", " ", re.sub(r"(,\s*)+(?=[,.;:?!])|,\s*$", "", t)).strip(" ,")

def setninger(t):
    if t[-1] not in ".?!:": t += "."
    ut, start = [], 0
    for m in re.finditer(r"[.?!]+\s+(?=[A-ZÆØÅ0-9])", t):
        foer = t[start:m.start()]
        # ikke del ved «16. desember», «Albert O. Hirschman» eller «Dr. Hansen»
        if m[0][0] == "." and re.search(r"(^|\s)(\d{1,2}|[A-ZÆØÅ]|[Dd]r|[Pp]rof|nr|kl|ca|St)$", foer): continue
        if m[0][0] == "." and any(n.startswith(foer.split(". ")[-1][-20:].lstrip() + ". ") for n in UTTALE["engelsk"] if ". " in n): continue
        ut.append(t[start:m.end()].strip()); start = m.end()
    return ut + [t[start:].strip()]

_NAVN = re.compile(r"(?<![\w-])(" + "|".join(map(re.escape, sorted(UTTALE["engelsk"], key=len, reverse=True))) + r")(s?)['’]?(?!\w)")
_STUM = set(UTTALE["stum_t"])

def ord_lyd(o, nb):
    """Lydskrift for ett norsk ord, eller None når espeak-ng klarer det selv."""
    from norsk_uttale import regel
    if o in UTTALE["norsk_lyd_store"]: return UTTALE["norsk_lyd_store"][o]
    l = o.lower()
    if l in UTTALE["norsk_lyd"]: return UTTALE["norsk_lyd"][l]
    if l in _STUM: return re.sub(r"[əɛa]t$", "a", nb(l))
    if len(l) < 4: return None
    lyd = regel(l, nb)
    if lyd: return lyd
    # ubetont e i endelser er kort: «ledere», «handelen»
    lyd = nb(l); kort = re.sub(r"(?<![ˈˌ])eː(?=[rln](a|ən|əna|ɛna|əs|əns|ənəs)$)", "ə", lyd)
    return kort if kort != lyd else None

def lydskrift(setning):
    """Hele setningen som lydskrift. Skilletegn beholdes, for de gir pausene."""
    from piper_tts.phonemize_espeak import EspeakPhonemizer
    global _ipa
    _ipa = globals().get("_ipa") or EspeakPhonemizer()
    nb = lambda t: " ".join("".join(x) for x in _ipa.phonemize("nb", t)).strip().replace("ɹ", "r")
    deler, pos = [], 0                     # (tekst, None) eller (None, lydskrift)
    def norsk(t):
        p = 0
        for m in re.finditer(r"[^\W\d_]+", t):
            lyd = ord_lyd(m[0], nb)
            if lyd: deler.append((t[p:m.start()], None)); deler.append((None, lyd)); p = m.end()
        deler.append((t[p:], None))
    for m in _NAVN.finditer(setning):
        norsk(setning[pos:m.start()])
        deler.append((None, UTTALE["engelsk"][m[1]] + ("s" if m[2] else ""))); pos = m.end()
    norsk(setning[pos:])
    ut = ""
    for tekst, lyd in deler:
        if lyd: ut += lyd; continue
        m = re.fullmatch(r"([^\w]*)(.*?)([^\w]*)", tekst, re.S)
        rens = lambda s: re.sub(r"[^ ,.;:?!]", " " if "-" in s else "", s)
        ut += rens(m[1]) + (nb(m[2]) if m[2] else "") + rens(m[3])
    return re.sub(r"\s+([,.;:?!])", r"\1", re.sub(r"\s+", " ", ut)).strip()

def avsnitt(html):
    p = Artikkel(); p.feed(html)
    for type_, t in p.ut:
        if re.fullmatch(r"(kilder?|referanser|litteratur(liste)?|fotnoter|noter)\s*:?", t, re.I): break
        if len(t) < 250 and re.match(r"(kilder?\s*:|foto\s*:|les hele |hele artikkelen|publisert (i|på) )", t, re.I): continue
        if not re.search(r"\w", re.sub(r"https?://\S+", "", t)): continue
        t = tilrettelegg(t)
        if t: yield type_, t

def lag(stemme, slug):
    from piper_tts import PiperVoice, SynthesisConfig
    v = PiperVoice.load(stemme); hz = v.config.sample_rate
    pause = lambda s: np.zeros(int(s * hz), np.int16)
    biter = [pause(.3)]
    for type_, t in avsnitt((ROT / f"_site/{slug}/index.html").read_text("utf8")):
        if type_ == "h": biter.append(pause(.45))
        for s in setninger(t):
            for c in v.synthesize(f"[[ {lydskrift(s)} ]]", SynthesisConfig(length_scale=1.12, noise_scale=.5, noise_w_scale=.6)):
                biter += [c.audio_int16_array, pause(.32)]
        biter.append(pause(.4))
    ut = ROT / f"src/lyd/{slug}.mp3"; ut.parent.mkdir(exist_ok=True)
    with tempfile.NamedTemporaryFile(suffix=".wav") as f:
        with wave.open(f.name, "wb") as w:
            w.setnchannels(1); w.setsampwidth(2); w.setframerate(hz); w.writeframes(np.concatenate(biter).tobytes())
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", f.name, "-af", "loudnorm=I=-16:TP=-1.5",
                        "-ar", "44100", "-ac", "1", "-b:a", "64k", str(ut)], check=True)
    print(ut.relative_to(ROT), f"{sum(map(len, biter)) / hz / 60:.1f} min", flush=True)

if __name__ == "__main__":
    for s in sys.argv[2:]: lag(sys.argv[1], s)
