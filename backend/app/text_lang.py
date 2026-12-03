"""R71: the language of a post, worked out from its own words when it is ranked: nothing is stored, no AI, nothing to download.
The writing system decides for most Indian languages. Hindi and Marathi share one, and people write Hindi, Tamil and Telugu in English letters too: common small words decide there.
"" means nobody can say (a photo without words, one word, a name)."""
import re
from functools import lru_cache
from .text_script import script_lang

LANGS = {"en": "English", "hi": "Hindi", "ta": "Tamil", "te": "Telugu", "ml": "Malayalam", "kn": "Kannada", "bn": "Bengali", "mr": "Marathi", "gu": "Gujarati", "pa": "Punjabi", "or": "Odia", "ur": "Urdu"}
_W = lambda s: frozenset(s.split())   # noqa: E731
MARATHI = _W("आहे आहेत नाही मी आम्ही तुम्ही माझा माझी माझे आणि काय होते झाले झाला करा पण मला तुला")
LATIN = {"hi": _W("hai hain nahi nahin kya kyu kyun mera meri mere tera teri aur bhi yaar bhai acha accha achha kaise kaisa kar karo raha rahi rahe tum aap hum mein toh bahut kuch abhi wala wali sab"),
         "ta": _W("enna illa irukku iruku iruken naan nee neenga enga epdi eppadi romba nalla machan machi panna panren pannunga vanakkam da dei ipo ippo athu ithu unga enaku enakku sollu paaru vaanga"),
         "te": _W("nenu nuvvu meeru emi enti ela undi unnaru ledu kaadu chala bagundi cheppu chesthunna ra anna kada nuvu naku neeku emaindi vachindi"),
         "en": _W("the is are was were and you your my this that with for have has not what how when from they we it of to in on just so very good")}
_WORD = re.compile(r"[^\W\d_]+", re.UNICODE); _SKIP = re.compile(r"https?://\S+|[@#]\S+")


def language(text: str | None) -> str: return _language(text[:200]) if text else ""


@lru_cache(maxsize=20_000)      # the same posts are ranked for many people
def _language(text: str) -> str:
    t = _SKIP.sub(" ", text); s = "latin" if t.isascii() else script_lang(t)
    if s == "none": return ""
    if s == "hi": return "mr" if len(MARATHI & set(t.split())) >= 1 else "hi"
    if s != "latin": return s
    words = [w.lower() for w in _WORD.findall(t)]
    if len(words) < 3: return ""
    n = {k: sum(w in v for w in words) for k, v in LATIN.items()}; best = max(n, key=n.get)
    if n[best] < 2 and n[best] * 5 < len(words): return ""                       # no small word of any language: could be names
    return best if list(n.values()).count(n[best]) == 1 else ""
