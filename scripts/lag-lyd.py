"""Lager lydfil (src/lyd/<innlegg>.mp3) av innlegg med den åpne norske stemmen «Talesyntese» (Piper, CC0).

Bruk:  npm run build
       pip install piper-tts        (ffmpeg må også være installert)
       python scripts/lag-lyd.py <stemme.onnx> <innlegg> [<innlegg> ...]
Artikler på engelsk: python scripts/lag-lyd.py --engelsk "Title in English" <engelsk stemme.onnx> <innlegg>
       (stemmen som er brukt, er Piper en-us-libritts-high, trent på LibriTTS, CC BY 4.0)
Uttalen styres i scripts/uttale.json. Teksten i artikkelen endres ikke.
  "engelsk": navn og uttrykk som skal uttales på engelsk (verdien er lydskrift, tilpasset lydene stemmen mestrer)
  "norsk_lyd": norske ord der regelsettet legger trykket feil (verdien er lydskrift)
  "norsk":   ord som skal leses som om de var skrevet annerledes på norsk
  "engelsk_auto": engelske navn og uttrykk der lydskriften lages automatisk
  "trykk":   begynnelsen av lånord, og hvilken stavelse (fra 0) som har trykket
  "ere_verb": lånte verb på -ere, der trykket ligger på nest siste stavelse
Hele setninger på engelsk oppdages og leses på engelsk. Bibelhenvisninger skrives ut («1. Kor 14,26»).
"""
import json, re, subprocess, sys, tempfile, wave
from functools import lru_cache
from html.parser import HTMLParser
from pathlib import Path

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

ORDEN = ["", "første", "andre", "tredje", "fjerde", "femte", "sjette", "sjuende", "åttende", "niende", "tiende", "ellevte", "tolvte",
         "trettende", "fjortende", "femtende", "sekstende", "syttende", "attende", "nittende", "tjuende"] + \
        ["tjue" + x for x in "første andre tredje fjerde femte sjette sjuende åttende niende".split()] + ["trettiende", "trettiførste"]
MND = "januar februar mars april mai juni juli august september oktober november desember".split()
BREV = {"Kor": "Korinterbrev", "Tess": "Tessalonikerbrev", "Tim": "Timoteusbrev", "Pet": "Petersbrev", "Peter": "Petersbrev", "Joh": "Johannesbrev",
        "Sam": "Samuelsbok", "Kong": "Kongebok", "Krøn": "Krønikebok", "Mos": "Mosebok", "Mosebok": "Mosebok"}
BOK = {"Matt": "Matteus", "Mark": "Markus", "Luk": "Lukas", "Joh": "Johannes", "Ap.gj": "Apostlenes gjerninger", "Apg": "Apostlenes gjerninger",
       "Rom": "Romerbrevet", "Ef": "Efeserbrevet", "Gal": "Galaterbrevet", "Kol": "Kolosserbrevet", "kol": "Kolosserbrevet", "Fil": "Filipperbrevet",
       "Heb": "Hebreerbrevet", "Hebr": "Hebreerbrevet", "Jak": "Jakobs brev", "Jes": "Jesaja", "Jer": "Jeremia", "Dan": "Daniel", "Ordsp": "Ordspråkene",
       "Åp": "Åpenbaringen", "Sal": "Salme", "Tit": "Titus", "Efeserne": "Efeserne", "Daniel": "Daniel", "Josva": "Josva", "Johannes": "Johannes", "Matteus": "Matteus"}
_VERS = r"\s?(\d{1,3})\s?[,:.]\s?(\d{1,3})(?:\s?[-–]\s?(\d{1,3}))?(?:ff?\b)?(?!\d|[.]\d)"

def _vers(navn, m):
    return f"{navn} {m[1]}, vers {m[2]}" + (f" til {m[3]}" if m[3] else "")

def bibel(t):
    for k, v in BREV.items():
        t = re.sub(rf"(?<!\w)([1-5])\.? ?{k}(?:\.|\b)" + _VERS, lambda m: _vers(ORDEN[int(m[1])].capitalize() + " " + v, (0, m[2], m[3], m[4])), t)
        t = re.sub(rf"(?<!\w)([1-5])\. ?{k}(?:\.|\b)", lambda m: ORDEN[int(m[1])].capitalize() + " " + v, t)
    t = re.sub(r"\b([Kk])ap(?:\.|ittel) ?(\d+)[,:](\d+)", r"\1apittel \2, vers \3", t)
    for k, v in BOK.items():
        t = re.sub(rf"(?<!\w){re.escape(k)}\.?" + _VERS, lambda m: _vers(v, m), t)
    return t

def tilrettelegg(t):
    """Rydder teksten for opplesning: lenker, tall, forkortelser og løse bindestreker."""
    t = re.sub(r"https?://\S+", "", t).replace("\u00ad", "").replace("\u00a0", " ")
    t = re.sub(r"\[(?:[ivxlc]+|\d+)\]", "", t)                         # fotnotetegn
    t = re.sub(r"\s*\*+\s*", " ", t).replace(" · ", ", ").strip()
    t = bibel(t)
    t = re.sub(r"\b(\d{1,2})\.(\d{1,2})\.((?:19|20)\d\d)", lambda m: f"{ORDEN[int(m[1])]} {MND[int(m[2]) - 1]} {m[3]}" if 0 < int(m[1]) < 32 and 0 < int(m[2]) < 13 else m[0], t)
    t = re.sub(r"\b([Kk])l\. ?(\d{1,2})[.:](\d\d)\b", lambda m: f"{m[1]}lokken {m[2]}" + (f" {m[3]}" if m[3] != "00" else ""), t)
    # forkortelser som avslutter setningen beholder punktumet
    t = re.sub(r"(?<!\w)(osv|etc|m\.fl|m\.m|o\.l|e\.l|mv|m\.v)\.(?=\s+[A-ZÆØÅ]|$)", r"\1..", t)
    t = re.sub(r"(?<!\w)s\. ?(?=\d)", "side ", t)
    t = re.sub(r"\b[A-ZÆØÅ]{2,}\b", lambda m: m[0] if m[0] in UTTALE["forbokstaver"] else m[0].lower() if m.start() else m[0].capitalize(), t)
    for fra, til in UTTALE["rett_tekst"].items():
        t = re.sub(r"(?<!\w)" + re.escape(fra) + r"(?!\w)", til, t)
    for fra, til in UTTALE["norsk"].items():
        t = re.sub(r"(?<!\w)" + re.escape(fra) + r"(?!\w)", til, t)
    t = re.sub(r"(?<=\d) (?=\d{3}\b)", "", t)                       # 30 000
    t = re.sub(r"(\d),(\d)", r"\1 komma \2", t)
    t = re.sub(r"(?<=\d)[–-](?=\d)", " til ", t)
    # årstall: «i 1814», «20. mai 1814», men ikke «bare 1283 migranter»
    er_aar = lambda m: int(m[0]) >= 1900 or re.search(r"(?:\b(?:i|år|året|årene|fra|siden|før|etter|rundt|ca\.?|cirka|omkring|mellom|til|og|innen|(?:janu|febru|mars|april|mai|juni|juli|august|septem|okto|novem|desem)\w*) |\(|^)$", m.string[:m.start()], re.I)
    t = re.sub(r"(?<![\d.,])(1[1-9]\d\d|20\d\d)(?![\d.,]\d|\d| (kroner|personer|prosent|mennesker|medlemmer|migranter|dollar|euro))", lambda m: aar(m) if er_aar(m) else m[0], t)
    t = re.sub(r"[«»“”„\"]", "", t)
    t = re.sub(r"\s*[()]\s*|\s+[–—-]\s+", ", ", t).replace("/", " eller ")
    t = re.sub(r"(?<!\.)\.\s*,", ",", t)                              # «frelst ved.» (Apg 4,12)
    t = re.sub(r"\s+([.,;:?!])", r"\1", re.sub(r"(,\s*)+(?=[,.;:?!])|,\s*$", "", t))
    t = re.sub(r"(?<!\.)\.\.(?!\.)", ".", t)
    return re.sub(r"\s+", " ", t).strip(" ,")

def setninger(t):
    if t[-1] not in ".?!:": t += "."
    ut, start = [], 0
    for m in re.finditer(r"[.?!]+\s+(?=[A-ZÆØÅ0-9])", t):
        foer = t[start:m.start()]
        # ikke del ved «16. desember», «Albert O. Hirschman» eller «Dr. Hansen»
        if m[0][0] == "." and re.search(r"(^\d{1,2}|(^|\s)([A-ZÆØÅ]|[Dd]r|[Pp]rof|nr|kl|ca|St))$", foer): continue
        if m[0][0] == "." and any(n.startswith(foer.split(". ")[-1][-20:].lstrip() + ". ") for n in UTTALE["engelsk"] if ". " in n): continue
        ut.append(t[start:m.end()].strip()); start = m.end()
    return ut + [t[start:].strip()]

NORSKE_NAVN = {"Jan Inge": "jˈɑːn ˈɪŋa", "Oasenkirka": "uˈaːsənxˌɪrkɑ", "Hauge": "hˈaʊɡa"}

def eng(t):
    """Engelsk lydskrift, tilpasset lydene den norske stemmen mestrer."""
    d = re.split(r"\b(" + "|".join(NORSKE_NAVN) + r")\b", t)          # norske navn i engelsk tekst
    if len(d) > 1: return re.sub(r" +([,.;:?!])", r"\1", " ".join(NORSKE_NAVN.get(x) or eng(x) for x in d if x.strip())).strip()
    if not re.search(r"\w", t): return t.strip()
    s = " ".join("".join(x) for x in _espeak().phonemize("en-us", t)).strip().replace("ʔn̩", "tən").replace("̩", "")
    for a, b in (("tʃ", "\1"), ("dʒ", "dj"), ("oʊ", "ɔʊ"), ("eɪ", "ɛɪ"), ("aɪ", "ɑɪ"), ("aʊ", "aʊ"), ("ɜː", "øː"), ("ɚ", "ər"), ("ɔː", "oː"), ("ʌ", "a"), ("ɐ", "ə"),
                 ("ᵻ", "ɪ"), ("ɹ", "r"), ("ɾ", "t"), ("ð", "d"), ("θ", "t"), ("w", "v"), ("z", "s"), ("ʒ", "ʃ"), ("æ", "æ"), ("\1", "tʃ")):
        s = s.replace(a, b)
    return re.sub(r"([aæɛɪiʌ])(?=\b)", lambda m: "ɪ" if m[1] == "i" else m[1], s)

def _espeak():
    from piper_tts.phonemize_espeak import EspeakPhonemizer
    global _ipa
    _ipa = globals().get("_ipa") or EspeakPhonemizer()
    return _ipa

try:
    for _n in UTTALE["engelsk_auto"]:
        UTTALE["engelsk"].setdefault(_n, eng(_n))
except ImportError: pass                    # lag-lyd-google.py bruker bare teksten, ikke lydskriften
_ENGORD = set("""the and of is was that you your with from are we our this by who what how his her my there it were have had which when their them
been will would should could does did but if than then into about he she they to a i""".split())
_NORSKORD = set("""og er det som på av til en et ikke vi har om de den med at ut han hun der dette synger finnes sier skal kan ble blir var fra ved også eller seg sin""".split())

def er_engelsk(t):
    o = re.findall(r"[^\W\d_]+(?:'\w+)?", t.lower().replace("’", "'"))
    if len(o) < 3 or re.search("[æøå]", t.lower()) or any(x in _NORSKORD for x in o): return False
    e = sum(x in _ENGORD for x in o)
    return e >= 2 and e / len(o) >= .22

_NAVN = re.compile(r"(?<![\w-])(" + "|".join(map(re.escape, sorted(UTTALE["engelsk"], key=len, reverse=True))) + r")(s?)['’]?(?!\w)")
_STUM = set(UTTALE["stum_t"])
_ERE = set(UTTALE["ere_verb"])
_TRYKK = sorted(UTTALE["trykk"].items(), key=lambda x: -len(x[0]))

def ord_lyd(o, nb):
    """Lydskrift for ett norsk ord, eller None når espeak-ng klarer det selv."""
    from norsk_uttale import regel, _flytt
    if o in UTTALE["norsk_lyd_store"]: return UTTALE["norsk_lyd_store"][o]
    l = o.lower()
    if l in UTTALE["norsk_lyd"]: return UTTALE["norsk_lyd"][l]
    if l in _STUM: return re.sub(r"[əɛa]t$", "a", nb(l))
    if len(l) < 4: return None
    if l.startswith("bedehus"): return "bˈeːdəhʉːs" + (re.sub("ˈ", "ˌ", nb(l[7:])) if len(l) > 9 else {"et": "a"}.get(l[7:], l[7:]))
    if l in _ERE: return re.sub("[ˈˌː]", "", nb(l[:-3])) + "ˈeːra"
    lyd = regel(l, nb)
    if lyd: return lyd
    for st, nr in _TRYKK:
        if not l.startswith(st): continue
        lyd = _flytt(nb(l), nr).replace("ˈə", "ˈɛ").replace("apˈʊst", "apˈɔst")
        if l.startswith("for"): lyd = re.sub("^fu", "fɔ", lyd)
        return lyd.replace("j", "ɡ") if re.match("strategi|religi|legitim", l) else lyd
    # ubetont e i endelser er kort: «ledere», «handelen»
    lyd = nb(l); kort = re.sub(r"(?<![ˈˌ])eː(?=[rln](a|ən|əna|ɛna|əs|əns|ənəs)$)", "ə", lyd)
    return kort if kort != lyd else None

@lru_cache(None)
def _nb(t):
    return " ".join("".join(x) for x in _espeak().phonemize("nb", t)).strip().replace("ɹ", "r")

def lydskrift(setning):
    """Hele setningen som lydskrift. Skilletegn beholdes, for de gir pausene."""
    if ": " in setning: return " ".join(lydskrift(x) for x in re.split(r"(?<=:) ", setning) if re.search(r"\w", x))
    if er_engelsk(setning): return eng(setning)
    nb = _nb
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
    html = re.split(r'<div lang="en" id="english"', html)[0]         # engelsk oversettelse nederst i artikkelen leses ikke
    p = Artikkel(); p.feed(html)
    for type_, t in p.ut:
        if re.fullmatch(r"(kilder?|referanser|litteratur(liste)?|fotnoter|noter)\s*:?", t, re.I): break
        if len(t) < 250 and re.match(r"(kilder?\s*:|foto\s*:|les hele |les også|les del |hele artikkelen|(dagen\. )?publisert (i|på) )", t, re.I): continue
        if re.fullmatch(r"read this article in english\.?", t, re.I): continue
        if not re.search(r"\w", re.sub(r"https?://\S+", "", t)): continue
        if re.match(r"\[(?:[ivxlc]+|\d+)\]", t): continue              # fotnoter
        t = tilrettelegg(t)
        if t: yield type_, t

def lag(stemme, slug, engelsk=None):
    import numpy as np
    from piper_tts import PiperVoice, SynthesisConfig
    v = PiperVoice.load(stemme); hz = v.config.sample_rate
    pause = lambda s: np.zeros(int(s * hz), np.int16)
    biter = [pause(.3)]
    deler = list(avsnitt((ROT / f"_site/{slug}/index.html").read_text("utf8")))
    if engelsk: deler[0] = ("h", engelsk)
    for type_, t in deler:
        if type_ == "h": biter.append(pause(.45))
        for s in setninger(t):
            for c in v.synthesize(s if engelsk else f"[[ {lydskrift(s)} ]]", SynthesisConfig(length_scale=1.12, noise_scale=.5, noise_w_scale=.6)):
                biter += [c.audio_int16_array, pause(.32)]
        biter.append(pause(.4))
    ut = ROT / f"src/lyd/{slug}.mp3"; ut.parent.mkdir(exist_ok=True)
    with tempfile.NamedTemporaryFile(suffix=".wav") as f:
        with wave.open(f.name, "wb") as w:
            w.setnchannels(1); w.setsampwidth(2); w.setframerate(hz); w.writeframes(np.concatenate(biter).tobytes())
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", f.name, "-af", "loudnorm=I=-16:TP=-1.5",
                        "-ar", "22050", "-ac", "1", "-b:a", "32k", str(ut)], check=True)
    print(ut.relative_to(ROT), f"{sum(map(len, biter)) / hz / 60:.1f} min", flush=True)

if __name__ == "__main__":
    a = sys.argv[1:]
    tittel = a.pop(1) if a[0] == "--engelsk" else None
    if tittel: a.pop(0)
    for s in a[1:]: lag(a[0], s, tittel)
