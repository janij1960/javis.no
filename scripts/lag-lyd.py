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
    for fra, til in UTTALE["norsk"].items():
        t = re.sub(r"(?<!\w)" + re.escape(fra) + r"(?!\w)", til, t)
    t = re.sub(r"(?<![\d.,])(1[1-9]\d\d|20\d\d)(?![\d.,]\d|\d| (kroner|personer|prosent|mennesker|medlemmer))", aar, t)
    t = re.sub(r"[«»“”\"]", "", t).replace(" – ", ", ")
    navn = sorted(UTTALE["engelsk"], key=len, reverse=True)  # lengste først, ett gjennomløp
    t = re.sub(r"(?<!\w)(" + "|".join(map(re.escape, navn)) + r")(s?)(?!\w)", engelsk, t)
    ord_ = lambda m: f"[[ {UTTALE['norsk_lyd'][m[0].lower()]} ]]" if m[0].lower() in UTTALE["norsk_lyd"] else m[0]
    return "".join(d if d.startswith("[[") else re.sub(r"[^\W\d_]+", ord_, d) for d in re.split(r"(\[\[.*?\]\])", t))

def engelsk(m):
    """Bytter navnet ut med engelsk lydskrift, som Piper leser med samme stemme."""
    return f"[[ {UTTALE['engelsk'][m[1]]}{'s' if m[2] else ''} ]]"

def avsnitt(html):
    p = Artikkel(); p.feed(html)
    for type_, t in p.ut:
        if re.fullmatch(r"(kilder?|referanser|litteratur(liste)?|fotnoter|noter)\s*:?", t, re.I): break
        if len(t) < 250 and re.match(r"(kilder?\s*:|foto\s*:|les hele |publisert (i|på) )", t, re.I): continue
        yield type_, tilrettelegg(t)

def lag(stemme, slug):
    from piper_tts import PiperVoice, SynthesisConfig
    v = PiperVoice.load(stemme); hz = v.config.sample_rate
    biter = [np.zeros(int(.3 * hz), np.int16)]
    for type_, t in avsnitt((ROT / f"_site/{slug}/index.html").read_text("utf8")):
        if type_ == "h":
            biter.append(np.zeros(int(.45 * hz), np.int16))
            if t[-1] not in ".?!": t += "."
        for c in v.synthesize(t, SynthesisConfig(length_scale=1.12, noise_scale=.6, noise_w_scale=.75)):
            biter += [c.audio_int16_array, np.zeros(int(.32 * hz), np.int16)]
        biter.append(np.zeros(int(.4 * hz), np.int16))
    ut = ROT / f"src/lyd/{slug}.mp3"; ut.parent.mkdir(exist_ok=True)
    with tempfile.NamedTemporaryFile(suffix=".wav") as f:
        with wave.open(f.name, "wb") as w:
            w.setnchannels(1); w.setsampwidth(2); w.setframerate(hz); w.writeframes(np.concatenate(biter).tobytes())
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", f.name, "-af", "loudnorm=I=-16:TP=-1.5",
                        "-ar", "44100", "-ac", "1", "-b:a", "80k", str(ut)], check=True)
    print(ut.relative_to(ROT), f"{ut.stat().st_size / 1e6:.1f} MB")

if __name__ == "__main__":
    for s in sys.argv[2:]: lag(sys.argv[1], s)
