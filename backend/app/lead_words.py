"""What a lead form's own questions may not ask for: Aadhaar, PAN, bank or card details, passwords/OTP, caste, religion, health.

check(...) → ("block" | "hold" | None, why). block: the question clearly asks for it. hold: it only resembles it, or hides it (spaces, digits for
letters); the form waits for a person at /admin/lead-forms. Question labels and their choices decide; name, purpose, consent and thank-you text
can only hold. English, romanised and nine Indian scripts as far as a word list can: a list is never complete, so staff can also close any form."""
import re, unicodedata

W = lambda *xs: re.compile(r"(?<!\w)(?:%s)(?!\w)" % "|".join(xs))  # noqa: E731  whole words; works for Indian scripts too (marks count as letters, see _norm)

KINDS = {   # kind → (clearly asked for, only resembles)
    "Aadhaar": (W(r"aa?dh?aa?r+(?: (?:card|number|no|num|id|details|copy|photo))?", r"uidai", r"uid (?:number|no)", "आधार (?:कार्ड|नंबर|संख्या|नम्बर)", "ஆதார்(?: (?:அட்டை|எண்))?", "ఆధార్(?: (?:కార్డ్|నంబర్|సంఖ్య))?",
                  "ಆಧಾರ್(?: (?:ಕಾರ್ಡ್|ಸಂಖ್ಯೆ))?", "ആധാർ(?: (?:കാർഡ്|നമ്പർ))?", "আধার (?:কার্ড|নম্বর)", "આધાર (?:કાર્ડ|નંબર)", "ਆਧਾਰ (?:ਕਾਰਡ|ਨੰਬਰ)", "ଆଧାର (?:କାର୍ଡ|ନମ୍ବର)"),
                W("आधार", "আধার", "આધાર", "ਆਧਾਰ", "ଆଧାର", r"(?:government|govt|national|identity) (?:id|card|proof)(?: number| no)?", r"id (?:proof|number|no)", r"voter id", r"passport(?: number| no)?", r"driving licen[cs]e(?: number| no)?")),
    "PAN": (W(r"pan (?:card|number|no|num|details|copy)", "permanent account number", "पैन (?:कार्ड|नंबर)", "பான் (?:கார்டு|எண்|அட்டை)", "పాన్ (?:కార్డ్|నంబర్)", "ಪಾನ್ (?:ಕಾರ್ಡ್|ಸಂಖ್ಯೆ)", "പാൻ (?:കാർഡ്|നമ്പർ)", "প্যান (?:কার্ড|নম্বর)", "પાન (?:કાર્ડ|નંબર)"), W("pan", "income tax number", "tax id")),
    "bank or card details": (W(r"(?:bank|savings|salary|current) account (?:number|no|num)", r"bank (?:account|details|a c)", "ifsc(?: code)?", r"(?:credit|debit|atm|bank) card(?: (?:number|no|details))?", "cvv2?", "cvc", r"(?:card )?expiry date of (?:the )?card",
                               "खाता (?:संख्या|नंबर)", "बैंक (?:खाता|विवरण)", "வங்கி (?:கணக்கு|விவரம்|விவரங்கள்)", "కార్డ్ నంబర్", "బ్యాంక్ (?:ఖాతా|వివరాలు)", "ಬ್ಯಾಂಕ್ (?:ಖಾತೆ|ವಿವರ)", "ബാങ്ക് (?:അക്കൗണ്ട്|വിവരങ്ങൾ)", "ব্যাংক (?:অ্যাকাউন্ট|তথ্য)", "બેંક (?:ખાતું|ખાતા|વિગત)"),
                             W("upi(?: id)?", "bank", r"account (?:number|no|num)", r"card (?:number|no|details)", "salary account", "wallet", "expiry date", "iban", "swift code")),
    "passwords or one-time codes": (W("passwords?", "passcode", "pass word", "otp", r"one time (?:password|code|pin)", r"(?:atm|upi|m?pin|card|bank|login|security) pin", "mpin", r"(?:verification|login|security|auth(?:enticator)?) code", "ओटीपी", "पासवर्ड", "ஓடிபி", "கடவுச்சொல்", "ఓటీపీ", "పాస్‌?వర్డ్", "ಒಟಿಪಿ", "ಪಾಸ್‌?ವರ್ಡ್", "ഒടിപി", "പാസ്‌?വേഡ്", "ওটিপি", "পাসওয়ার্ড", "ઓટીપી", "પાસવર્ડ"),
                                    W("pin", "secret code", "security question", "recovery (?:code|phrase)", "seed phrase")),
    "caste": (W("(?:sub )?castes?", "jaat[iy]", "jati", "gotra?m?", "jaathi", "caste category", "(?:sc|st|obc)(?: ?/? ?(?:sc|st|obc|general)){1,3}", "जाति", "गोत्र", "சாதி", "ஜாதி", "కులం", "ಜಾತಿ", "ജാതി", "জাতি", "জাত", "જાતિ", "ਜਾਤ", "ਜਾਤੀ", "ଜାତି"),
              W("community", "kulam", "reservation category", "surname", "sc", "obc", "समाज", "சமூகம்")),
    "religion": (W("religions?", "what is your faith", "dharm", "mazhab", "matham", "hindu ?/? ?muslim(?: ?/? ?christian)?", "धर्म", "मज़?हब", "மதம்", "మతం", "ಧರ್ಮ", "മതം", "ধর্ম", "ધર્મ", "ਧਰਮ", "ଧର୍ମ"),
                 W("religious", "faith", "hindu", "muslim", "christian", "sikh", "jain", "buddhist", "temple", "church", "mosque", "puja", "pooja")),
    "health": (W(r"(?:medical|health) (?:conditions?|history|problems?|issues?|details|records?|reports?)", "diseases?", "illness(?:es)?", "disabilit(?:y|ies)", "pregnan(?:t|cy)", "hiv", "diabet(?:es|ic)", "mental health", "medications?", "covid positive",
                 "बीमारी", "रोग", "நோய்(?:கள்)?", "వ్యాధి", "ರೋಗ", "രോഗം", "রোগ", "રોગ", "ਬਿਮਾਰੀ", "ରୋଗ"),
               W("health", "medical", "blood (?:group|type)", "disabled", "cancer", "रक्त समूह", "இரத்த வகை", "బ్లడ్ గ్రూప్", "ರಕ್ತದ ಗುಂಪು", "doctor", "hospital", "medicine", "therapy", "treatment", "allerg(?:y|ies|ic)", "weight", "periods?", "स्वास्थ्य", "உடல்நலம்", "ఆరోగ్యం", "ಆರೋಗ್ಯ", "ആരോഗ്യം")),
}
HIDDEN = {"Aadhaar": ("aadhaar", "aadhar", "adhaar"), "PAN": ("pancard", "pannumber"), "bank or card details": ("accountnumber", "ifsc", "cardnumber", "cvv"), "passwords or one-time codes": ("password", "onetimepassword"), "caste": ("subcaste",), "religion": ("religion",), "health": ("bloodgroup",)}
LEET = str.maketrans("01345@$7", "oieasast")

def _norm(s: str) -> str:
    """One way of writing: no invisible letters, accents on Latin letters dropped, everything that is no letter, mark or digit is one space."""
    s = unicodedata.normalize("NFKC", s or "").casefold()
    s = "".join(ch for ch in s if unicodedata.category(ch) != "Cf")
    s = "".join(ch for ch in unicodedata.normalize("NFD", s) if not ("̀" <= ch <= "ͯ"))
    s = unicodedata.normalize("NFC", s)
    return " ".join("".join(ch if unicodedata.category(ch)[0] in "LMN" else " " for ch in s).split())

# Python's \w leaves out many Indian vowel signs, so a word boundary would fall inside a word: letters and marks are told apart by category instead.
def _hits(rx: re.Pattern, text: str) -> bool:
    for m in rx.finditer(text):
        a, b = m.start(), m.end()
        before, after = text[a - 1:a], text[b:b + 1]
        if (not before or before == " ") and (not after or after == " "): return True
    return False

def look(text: str) -> tuple[str | None, str]:
    t = _norm(text)
    for kind, (clear, _) in KINDS.items():
        if _hits(clear, t): return "block", kind
    for kind, (_, near) in KINDS.items():
        if _hits(near, t): return "hold", kind
    words = t.translate(LEET)
    glued = words.replace(" ", "")
    for kind, forms in HIDDEN.items():
        for f in forms:
            if f in words.split(): return "hold", kind                       # p4ssword
            if len(f) > 4 and f in glued and re.search(r"(?<!\S)(?:\S{1,2} ){%d}" % max(2, len(f) // 2 - 1), words + " "): return "hold", kind      # a a d h a a r
    return None, ""

def check(questions: list[dict], other: list[str]) -> tuple[str | None, str]:
    """The worst answer over every question with its choices; then the other texts, which can only hold."""
    held = ""
    for q in questions:
        parts = [q.get("label") or "", *[str(o) for o in q.get("options") or []]]
        for text in [*parts, f"{parts[0]} {' / '.join(parts[1:])}"]:
            v, why = look(text)
            if v == "block": return "block", why
            if v == "hold": held = held or why
    for text in other:
        v, why = look(text)
        if v == "block": held = held or why
    return ("hold", held) if held else (None, "")
