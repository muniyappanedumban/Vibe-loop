"""RAJI languages (R192, owner 12 Dec: Indian users first). Rule-based, no AI, no network.

detect(text, fallback): the language a message is written in. Script first (text_script), then words: Devanagari splits into Hindi and
Marathi by function words; Latin letters split into English and Hinglish (romanised Hindi, code-mixed) by common Hindi words. Hinglish
is reported as "hi-Latn": the reply is in Hindi words with Latin letters, as the person wrote. Unknown → the fallback (their setting).
inr(minor): Indian grouping and lakh/crore words. DISCLOSURE: RAJI says it is an AI assistant, in the other side's language, at the
start of every call or chat with somebody other than its user (owner rule). All switches that use this are OFF by default."""
import re
from .text_script import script_lang

# code: (name, native name, BCP-47 for device speech)
LANGS = {"en": ("English", "English", "en-IN"), "hi": ("Hindi", "हिन्दी", "hi-IN"), "ta": ("Tamil", "தமிழ்", "ta-IN"), "te": ("Telugu", "తెలుగు", "te-IN"),
         "kn": ("Kannada", "ಕನ್ನಡ", "kn-IN"), "ml": ("Malayalam", "മലയാളം", "ml-IN"), "mr": ("Marathi", "मराठी", "mr-IN"), "bn": ("Bengali", "বাংলা", "bn-IN"),
         "gu": ("Gujarati", "ગુજરાતી", "gu-IN"), "pa": ("Punjabi", "ਪੰਜਾਬੀ", "pa-IN"), "or": ("Odia", "ଓଡ଼ିଆ", "or-IN"),
         "as": ("Assamese", "অসমীয়া", "as-IN"), "ur": ("Urdu", "اردو", "ur-IN")}
# Written work only (drafts, plans, translations, captions): the other languages the app's packs cover. Not in LANGS on purpose:
# LANGS is also the list of voices and of rule-based detection, and neither exists for these. The person picks them; nothing detects them.
MORE = {"ne": ("Nepali", "नेपाली", "ne-IN"), "mai": ("Maithili", "मैथिली", "mai-IN"), "kok": ("Konkani", "कोंकणी", "kok-IN"), "doi": ("Dogri", "डोगरी", "doi-IN"),
        "sa": ("Sanskrit", "संस्कृतम्", "sa-IN"), "ks": ("Kashmiri", "کٲشُر", "ks-IN"), "sd": ("Sindhi", "سنڌي", "sd-IN"), "brx": ("Bodo", "बड़ो", "brx-IN")}
WRITE = {**LANGS, **MORE}
HINGLISH = {"hai", "hain", "nahi", "nahin", "kya", "kaise", "kaisa", "kyu", "kyun", "aap", "aapka", "mujhe", "mera", "meri", "hum", "tum", "karo", "karna", "kar", "raha", "rahi",
            "tha", "thi", "bhai", "acha", "accha", "theek", "thik", "haan", "ji", "kal", "aaj", "abhi", "bata", "batao", "chahiye", "matlab", "yaar", "bahut", "bohot", "sab", "kuch",
            "kab", "kahan", "kaun", "wala", "wali", "lekin", "aur", "toh", "bhi", "mein", "se", "ko", "ke", "ki", "ka", "par", "liye", "dena", "lena", "paisa", "paise", "rupaye",
            "subah", "shaam", "raat", "dopahar", "baje", "ghante", "baad", "pehle", "yaad", "dila", "dilana", "dilao", "rakhna", "rakho", "karwa", "karwana", "mujhko", "dedo", "dijiye", "kijiye", "batana",
            "dikhao", "dikha", "kholo", "agar", "phir", "jaldi", "zaroor", "kitna", "kitne", "kitni", "yeh", "woh", "unko", "usko", "isko", "hoga", "hogi", "kyunki", "parso", "hamara", "tumhara", "apna", "apni", "rehne"}
MARATHI = {"आहे", "आहेत", "नाही", "मी", "तुम्ही", "आणि", "काय", "कसे", "माझा", "माझी", "तू", "होते", "झाले", "पाहिजे", "करा", "मला", "माझे", "माझ्या", "तुमचा", "तुमची", "तुमचे", "आम्ही", "आपण", "उद्या", "सकाळी", "दुपारी", "संध्याकाळी",
           "वाजता", "आठवण", "दररोज", "करून", "करायची", "करायचे", "करायचं", "कधी", "कुठे", "कसा", "कशी", "कसं", "नको", "सांग", "सांगा", "दाखव", "दाखवा", "लक्षात", "ठेव", "ठेवा", "झाला", "झाली", "होता", "होती", "म्हणजे", "मध्ये", "नंतर", "तासात", "तासाने", "तासांनी", "मिनिटांनी"}
NUM_WORDS = {"hi": ("लाख", "करोड़"), "mr": ("लाख", "कोटी"), "gu": ("લાખ", "કરોડ"), "bn": ("লাখ", "কোটি"), "ta": ("லட்சம்", "கோடி"), "te": ("లక్ష", "కోటి"), "kn": ("ಲಕ್ಷ", "ಕೋಟಿ"),
             "ml": ("ലക്ഷം", "കോടി"), "pa": ("ਲੱਖ", "ਕਰੋੜ"), "or": ("ଲକ୍ଷ", "କୋଟି"), "en": ("lakh", "crore")}
DISCLOSURE = {"en": "Hello, I am RAJI, an AI assistant speaking for {name}. {name} can take over at any time.", "hi": "नमस्ते, मैं RAJI हूँ, {name} के लिए बोलने वाला एक AI सहायक। {name} कभी भी बातचीत संभाल सकते हैं।",
              "hi-Latn": "Namaste, main RAJI hoon, {name} ke liye bolne wala ek AI assistant. {name} kabhi bhi baat sambhal sakte hain.",
              "ta": "வணக்கம், நான் RAJI, {name} சார்பாகப் பேசும் ஒரு AI உதவியாளர். {name} எப்போதும் பேச்சை ஏற்றுக்கொள்ளலாம்.", "te": "నమస్కారం, నేను RAJI, {name} తరపున మాట్లాడే AI సహాయకుడు. {name} ఎప్పుడైనా సంభాషణను చేపట్టవచ్చు.",
              "kn": "ನಮಸ್ಕಾರ, ನಾನು RAJI, {name} ಪರವಾಗಿ ಮಾತನಾಡುವ AI ಸಹಾಯಕ. {name} ಯಾವಾಗಲಾದರೂ ಮಾತುಕತೆ ವಹಿಸಿಕೊಳ್ಳಬಹುದು.", "ml": "നമസ്കാരം, ഞാൻ RAJI, {name}-ന് വേണ്ടി സംസാരിക്കുന്ന AI സഹായി. {name} എപ്പോൾ വേണമെങ്കിലും സംഭാഷണം ഏറ്റെടുക്കാം.",
              "mr": "नमस्कार, मी RAJI, {name} साठी बोलणारा AI सहाय्यक. {name} कधीही संवाद हाती घेऊ शकतात.", "bn": "নমস্কার, আমি RAJI, {name}-এর পক্ষে কথা বলা একটি AI সহকারী। {name} যেকোনো সময় কথা বলা শুরু করতে পারেন।",
              "gu": "નમસ્તે, હું RAJI છું, {name} માટે બોલતો AI સહાયક. {name} ગમે ત્યારે વાતચીત સંભાળી શકે છે.", "pa": "ਸਤਿ ਸ੍ਰੀ ਅਕਾਲ, ਮੈਂ RAJI ਹਾਂ, {name} ਲਈ ਬੋਲਣ ਵਾਲਾ AI ਸਹਾਇਕ। {name} ਕਿਸੇ ਵੀ ਸਮੇਂ ਗੱਲ ਸੰਭਾਲ ਸਕਦੇ ਹਨ।",
              "or": "ନମସ୍କାର, ମୁଁ RAJI, {name} ପାଇଁ କହୁଥିବା ଏକ AI ସହାୟକ। {name} ଯେକୌଣସି ସମୟରେ କଥା ନେଇପାରିବେ।"}
LABEL = {"en": "RAJI · automated", "hi": "RAJI · स्वचालित", "hi-Latn": "RAJI · automated", "ta": "RAJI · தானியங்கி", "te": "RAJI · స్వయంచాలక", "kn": "RAJI · ಸ್ವಯಂಚಾಲಿತ", "ml": "RAJI · ഓട്ടോമേറ്റഡ്",
         "mr": "RAJI · स्वयंचलित", "bn": "RAJI · স্বয়ংক্রিয়", "gu": "RAJI · સ્વચાલિત", "pa": "RAJI · ਸਵੈਚਲਿਤ", "or": "RAJI · ସ୍ୱୟଂଚାଳିତ"}
WORD = re.compile(r"[a-z]+")


def base(code: str | None) -> str:
    """'hi-Latn' → 'hi', 'ta-IN' → 'ta'; unknown → 'en'."""
    c = (code or "en").split("-")[0].lower(); return c if c in LANGS else "en"

def wbase(code: str | None) -> str:
    """Like base(), for written work: also the languages in MORE."""
    c = (code or "en").split("-")[0].lower(); return c if c in WRITE else "en"

def detect(text: str | None, fallback: str = "en") -> str:
    t = text or ""
    k = script_lang(t)
    if k == "hi": return "mr" if sum(w in MARATHI for w in t.split()) >= 1 else "hi"
    if k == "bn" and ("ৰ" in t or "ৱ" in t): return "as"      # the two letters only Assamese has
    if k in LANGS: return k
    if k == "latin":
        words = WORD.findall(t.lower())
        if words and sum(w in HINGLISH for w in words) / len(words) >= 0.25 and len(words) >= 2: return "hi-Latn"
        return "en" if len(words) >= 1 else base(fallback)
    return fallback if fallback in LANGS or fallback == "hi-Latn" else "en"

SAME_LETTERS = ({"hi", "mr"}, {"bn", "as"})
def voice_lang(text: str, lang: str) -> str:
    """The language a text is really written in, for the voice that reads it: a Tamil voice can't read an English answer. Languages that share their letters keep the one that was asked for."""
    d = detect(text, lang); b = base(lang)
    if d == b or lang in ("en", "hi-Latn") and d in ("en", "hi-Latn") or any({d, b} <= g for g in SAME_LETTERS): return lang
    return d

def device_tag(code: str) -> str: return LANGS[base(code)][2]

def inr(minor: int, lang: str = "en", words: bool = False) -> str:
    """Rupees in Indian grouping: 1,23,45,678. words=True: 1.2 lakh / 2.5 crore in the language's own word."""
    r = abs(int(minor)) // 100; sign = "-" if minor < 0 else ""
    if words and r >= 100_000:
        lakh, crore = NUM_WORDS.get(base(lang), NUM_WORDS["en"])
        return f"{sign}₹{r / 10_000_000:.2f}".rstrip("0").rstrip(".") + f" {crore}" if r >= 10_000_000 else f"{sign}₹{r / 100_000:.2f}".rstrip("0").rstrip(".") + f" {lakh}"
    s = str(r)
    if len(s) <= 3: return f"{sign}₹{s}"
    head, tail = s[:-3], s[-3:]
    parts = []
    while len(head) > 2: parts.insert(0, head[-2:]); head = head[:-2]
    if head: parts.insert(0, head)
    return f"{sign}₹{','.join(parts)},{tail}"

def disclosure(code: str, name: str) -> str: return DISCLOSURE.get(code, DISCLOSURE.get(base(code), DISCLOSURE["en"])).format(name=name)
def label(code: str) -> str: return LABEL.get(code, LABEL.get(base(code), LABEL["en"]))
