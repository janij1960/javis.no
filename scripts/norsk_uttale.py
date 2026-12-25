"""Regler for trykk i norske ord. espeak-ng legger nesten alltid trykket på første stavelse;
her flyttes det til riktig stavelse i lånord og i ord på for-. Unntak står i uttale.json («norsk_lyd»)."""
import re

VOK = "aɑeɛiɪoɔuʊyʏøœʉəæ"
KJERNE = re.compile(rf"ɛːɪ|øy|aʊ|ɑɪ|ɛɪ|eʉ|[{VOK}]ː?")
E = {"": "", "e": "a", "en": "ən", "er": "ər", "ene": "əna", "ens": "əns", "enes": "ənəs", "ers": "ərs", "s": "s", "t": "t", "es": "əs", "et": "a", "ets": "əts", "ende": "ənna"}

# (ending, lydskrift for endelsen, tillatte bøyninger, minste antall vokaler foran)
ENDELSER = [
    ("sjon", "ʃˈuːn", ["ene", "ens", "en", "er", "s", ""], 1),
    ("itet", "ɪtˈeːt", ["ene", "ens", "en", "er", "s", ""], 1),
    ("isering", "ɪsˈeːrɪŋ", ["ene", "ens", "en", "er", "s", ""], 1),
    ("ering", "ˈeːrɪŋ", ["ene", "ens", "en", "er", "s", ""], 1),
    ("erer", "ˈeːrər", [""], 1), ("eres", "ˈeːrəs", [""], 1), ("erende", "ˈeːrənna", [""], 1),
    ("ert", "ˈeːrt", ["e", ""], 1),
    ("isme", "ˈɪsm", ["n", ""], 1),
    ("istisk", "ˈɪstɪsk", ["e", ""], 1),
    ("logi", "lʊɡˈiː", ["ene", "en", "er", "s", ""], 1),
    ("logisk", "lˈuːɡɪsk", ["e", ""], 1),
    ("grafisk", "ɡrˈaːfɪsk", ["e", ""], 1),
    ("matisk", "mˈaːtɪsk", ["e", ""], 1),
    ("kratisk", "krˈaːtɪsk", ["e", ""], 1),
    ("ell", "ˈɛl", ["e", ""], 2), ("elt", "ˈɛlt", [""], 2),
    ("ens", "ˈɛns", ["ene", "en", "er", ""], 2),
    ("ans", "ˈɑns", ["ene", "en", "er", "e", ""], 2),
    ("al", "ˈaːl", ["e", ""], 1), ("alt", "ˈaːlt", [""], 1),
    ("ist", "ˈɪst", ["ene", "en", "er", ""], 1),
    ("ultur", "ʉltˈʉːr", ["ene", "en", "er", ""], 0), ("uktur", "ʉktˈʉːr", ["ene", "en", "er", ""], 0),
    ("eratur", "ərɑtˈʉːr", ["en", ""], 1),
    ("itikk", "ɪtˈɪkː", ["en", ""], 0), ("etikk", "ətˈɪkː", ["en", ""], 0), ("orikk", "ʊrˈɪkː", ["en", ""], 0),
    ("ument", "ʉmˈɛnt", ["ene", "er", "et", ""], 0),
]
ERE = re.compile(r"(is|ept|pekt|ys|ng|ang|si|okus|nt|ifis|ort|lud|gr|vit|ust|bin|lud|urr|ntr|oll|oordin|ior|dus|ent|for?m|toler|pt|iv|ks|r[iu]m|ekt|ys|in)ere$")
IKKE = set("""ingensinne finalt antall samtale samtaler avtale avtaler dagligtale omtale omtalt omtalte betale betalt betaler totalt overalt framfor
undervist underviste overbevist påvist avvist bevist vist sist leverandør midtøsten øst vest hvert svært lært lærte hjerte smerte sperret forklart erklært
konsert overlevert utsultet mens grensens samtidens annens siste lengst balanse sans dans sjans finans skål egen alene fortalt hentelt fjelltelt tekstens avhengigheten nestekjærlighet
materiell verbal journal materiellagre våpenarsenal ideal arsenal inderst enhvert eldre bedre lignende eventuelt landbruk bekjent herrens kvinnens kundens elevens
lederens mottakerens grunnleggeren forgjengerens statens verdens gudens mannens dommens delstatens tidens etterkrigstiden avdelingens artikkelens barnens ansvarlige mestringstro moralen""".split())
# ord på for- med trykk på første stavelse
FOR1 = re.compile(r"^for(delt|del|hold|skjell|mål(?!ig)|slag|trinn|rige|tsatt|tset|eldre|bilde|kant|side|um|ut|mann|mat|tid|retningsm|an|arb|ord|ansk|utsetn|m$|men|mer|bund|skning|sker|rang|gjenger|bered|tau|t$|rest|bi|sprang|e$|løper|gård|tell?ing?s?løs|manns|fylke|legg|bønn|rett$|tjeneste|en$)")


def _flytt(ipa, nr):
    """Flytter hovedtrykket til vokal nummer nr (fra 0) og korter ned ubetonte vokaler foran."""
    s = re.sub("[ˈˌ]", "", ipa)
    v = list(KJERNE.finditer(s))
    if nr >= len(v): return ipa
    p = v[nr].start()
    return s[:p].replace("ː", "") + "ˈ" + s[p:]


def regel(ord_, ipa):
    """ipa(tekst) er espeak-ngs lydskrift. Gir ny lydskrift, eller None når espeak skal bestemme."""
    if ord_ in IKKE: return None
    n = lambda s: len(re.findall("[aeiouyæøå]+", s))
    if ERE.search(ord_) and n(ord_) >= 3 and not re.search(r"(isninger|nsere|lettere|enklere|kortere|sterkere|viktigere|svartere|høyere|større|fortere)$", ord_):
        st = ord_[:-3]
        return re.sub("[ˈˌː]", "", ipa(st)) + "ˈeːra"
    for end, lyd, boy, minst in ENDELSER:
        for b in boy:
            if not ord_.endswith(end + b): continue
            st = ord_[: len(ord_) - len(end + b)]
            if n(st) < minst: continue
            bl = {"isme": {"n": "ən", "": "a"}}.get(end, E)[b]
            if end == "itet" and b == "" and False: continue
            f = re.sub("[ˈˌː]", "", ipa(st)) if st else ""
            if end in ("al", "ell", "ist", "ert") and re.search(r"[aeiou]$", st) is None and len(st) < 2: continue
            return f + lyd + bl
    if ord_.startswith("for") and len(ord_) > 6 and not FOR1.match(ord_):
        s = ipa(ord_)
        s = re.sub(r"^ˈ?(ʊ|uː|ɔ)", "ɔ", s[1:]) if s[0] == "f" else s
        return _flytt("f" + s, 1)
    if re.search(r"(?<!en)(?<!n)isk[et]?$", ord_) and n(ord_) >= 3:
        s = ipa(ord_); v = len(KJERNE.findall(re.sub("[ˈˌ]", "", s)))
        r = _flytt(s, v - (3 if ord_.endswith("e") else 2))
        return re.sub(rf"ˈ([aɑeɛiɪoɔuʊyøʉ])(?=[^ː{VOK}][ɪi])", lambda m: "ˈ" + {"ɪ": "i", "ɛ": "e", "ɔ": "u", "ʊ": "u", "ɑ": "a"}.get(m[1], m[1]) + "ː", r)
    return None
