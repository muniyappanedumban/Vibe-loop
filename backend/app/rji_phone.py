"""RAJI phone actions (owner 12 Dec: "Hello RAJI … put tomorrow 6am alarm … open app … pay by GPay"). features.rjiPhone OFF.

What is real here, and what is not:
  * The wake word ("Hello RAJI", also RJ / RJJ / RRJJ as speech-to-text hears it) is recognised in the text of a voice turn and stripped.
    It is heard ONLY while the RAJI screen is open and the person holds or taps the mic. No background or always-on listening is
    claimed or built (iOS forbids it; Android would need a foreground service and the owner's yes).
  * A spoken request becomes a DEVICE INTENT the app opens with the person's tap: set alarm (Android AlarmClock intent; iOS has no
    alarm API, so RAJI offers its own reminder), open an app (deep link), start a call (tel:), compose a message (sms:),
    pay by UPI (upi://pay with payee and amount pre-filled; the UPI app the person picks asks THEIR PIN or biometric).
  * RAJI never pays by itself, never sees a PIN, has no wallet (no real money without the owner). Amounts above the admin cap are refused.
  * Languages: alarms and the emergency number in English and the 12 Indian languages of rji_lang (raji_said reads the time); opening
    apps, calls and messages by rule in English and Hindi (Devanagari and Hinglish). Said honestly in capabilities.
  POST /rji/phone/intent {text}  → the parsed intent and the URL(s) to open, confirmRequired always true; nothing is executed server-side.
  GET  /rji/phone/capabilities   · admin GET/PUT /admin/rji/phone {wakeWords, actions{alarm,openApp,call,message,upiPay}, upiMaxRupees, apps}
"""
import re
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session
from . import models as M, raji_said
from .config_resolver import BASE
from .db import get_db
from .feature_registry import META
from .kvutil import kv_lock
from .perms import perm
from .rji_lang import detect
from .security import audit, current_user

BASE["features"].setdefault("rjiCallVoice", False); META["rjiCallVoice"] = ("core", "vibeloop-rji", "high", ["rji", "rjiPhone", "rjiVoice", "calls"])   # owner 13 Dec: RAJI speaking inside a live call, built OFF; needs a media server the owner approves
BASE["features"].setdefault("rajiPayLang", False); META["rajiPayLang"] = ("core", "vibeloop10", "high", ["rji", "rjiPhone"])   # idea 2 (owner 21 Dec): UPI pay said in Tamil, Telugu, Kannada, Malayalam, Bengali, Marathi, Gujarati
BASE["features"].setdefault("rjiWakeWord", False); META["rjiWakeWord"] = ("core", "vibeloop-rji", "medium", ["rji", "rjiPhone", "rjiVoice"])   # audit row 13: on-phone "Hello RAJI" listener, OFF
router = APIRouter(tags=["rji"])
NS = "rji"
DEFAULTS = {"wakeWords": ["hello raji", "hey raji", "ok raji", "raji", "rajee", "raaji", "राजी", "hello rji", "hey rji", "ok rji", "rji", "rj", "rjj", "rrjj", "r j", "आर जे आई", "आरजेआई"],
            "actions": {"alarm": True, "openApp": True, "call": True, "message": True, "upiPay": False, "sos": True},   # money: admin opts in (owner: LoopVib first)
            "upiMaxRupees": 2000, "emergencyNumber": "112",        # India's single emergency number; the admin may change it
            "apps": {"gpay": "tez://upi/pay", "google pay": "tez://upi/pay", "phonepe": "phonepe://pay", "paytm": "paytmmp://pay",
                     "maps": "geo:0,0?q=", "google maps": "geo:0,0?q=", "camera": "vibeloop://camera",
                     "settings": "vibeloop://settings", "glow": "vibeloop://glow", "hush": "vibeloop://hush", "gmail": "googlegmail://", "chrome": "googlechrome://"}}

def config(db: Session) -> dict:
    row = db.get(M.KV, {"ns": NS, "key": "phone"}); v = dict(row.value or {}) if row else {}
    return {**DEFAULTS, **v, "actions": {**DEFAULTS["actions"], **(v.get("actions") or {})}, "apps": {**DEFAULTS["apps"], **(v.get("apps") or {})}}

def strip_wake(text: str, cfg: dict | None = None) -> tuple[str, bool]:
    """'Hello RAJI, set an alarm' → ('set an alarm', True). Only at the start, as the wake word is said."""
    words = sorted((cfg or DEFAULTS)["wakeWords"], key=len, reverse=True); t = text.strip()
    for w in words:
        if re.match(rf"^{re.escape(w)}\b[\s,.!:-]*", t, re.I): return re.sub(rf"^{re.escape(w)}\b[\s,.!:-]*", "", t, flags=re.I).strip(), True
    return t, False

NUM = {"one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "eight": 8, "nine": 9, "ten": 10, "eleven": 11, "twelve": 12,
       "ek": 1, "do": 2, "teen": 3, "char": 4, "paanch": 5, "panch": 5, "chhe": 6, "che": 6, "saat": 7, "aath": 8, "nau": 9, "das": 10, "gyarah": 11, "baarah": 12,
       "एक": 1, "दो": 2, "तीन": 3, "चार": 4, "पांच": 5, "पाँच": 5, "छह": 6, "सात": 7, "आठ": 8, "नौ": 9, "दस": 10, "ग्यारह": 11, "बारह": 12}
SOS = re.compile(r"\b(sos|emergency|bachao|bachaao|save me|i am in danger|i'm in danger|call (?:the )?police|police ko (?:call|bulao)|call (?:an? )?ambulance|ambulance bulao)\b|बचाओ|आपातकाल|पुलिस को|वाचवा|காப்பாற்று|காப்பாத்து|కాపాడండి|రక్షించండి|ಕಾಪಾಡಿ|രക്ഷിക്കൂ|വേഗം പോലീസ്|বাঁচাও|বচাওক|બચાવો|ਬਚਾਓ|ବଞ୍ଚାଅ|بچاؤ", re.I)
SAVES = re.compile(r"\bemergency (?:funds?|loans?|leave|lights?|exits?)\b|\b(?:paisa|paise|rupaye|pani|paani|bijli|time|samay|battery|data|petrol|diesel|tax)\s(?:bachao|bachaao)\b|(?:पैसे|पैसा|रुपये|पानी|पाणी|समय|टाइम|वेळ|बिजली|वीज|बैटरी|डेटा|पेट्रोल|टैक्स|টাকা|পয়সা|জল|পানি|সময়|বিদ্যুৎ|পইচা|পানী|સમય|પૈસા|પાણી|વીજળી|ਪੈਸੇ|ਪਾਣੀ|ਸਮਾਂ|ਬਿਜਲੀ|ପଇସା|ପାଣି|ସମୟ|پیسے|پانی|وقت|بجلی)\s(?:बचाओ|वाचवा|বাঁচাও|বচাওক|બચાવો|ਬਚਾਓ|ବଞ୍ଚାଅ|بچاؤ)", re.I)      # "paise bachao": the same word, and nobody is in danger
ALARM = re.compile(r"\b(?:alarm|alaram|wake me|utha|uthana)\b|अलार्म", re.I)      # what raji_said.alarm doesn't read: "alarm 7"
TIME = re.compile(r"\b(\d{1,2}|" + "|".join(NUM) + r")(?:[:.](\d{2}))?\s?(am|pm|a\.m\.|p\.m\.|baje|बजे|o'?clock)?\b(?:\s?(?:ko|को|at|in the)?\s?(morning|subah|सुबह|evening|shaam|शाम|night|raat|रात|afternoon|dopahar|दोपहर))?", re.I)
TOMORROW = re.compile(r"\b(tomorrow|kal|कल)\b", re.I)
OPEN = re.compile(r"\b(?:open|launch|start|kholo|खोलो|खोल|chalu karo|चालू करो)\s(?:the\s)?([a-z][a-z ]{1,24}?)(?:\s(?:app|application|एप|ऐप))?$", re.I)
OPEN_HI = re.compile(r"^([a-z][a-z ]{1,24}?)\s(?:app\s)?(?:kholo|खोलो|खोल|chalu karo|चालू करो)$", re.I)
CALL = re.compile(r"\b(?:call|phone|dial|ring)\s(?:to\s)?(\+?\d[\d\s-]{6,14}\d|[a-z][a-z .']{1,40}?)\s?(?:ko)?\s?(?:karo|lagao|कॉल|करो)?$|^(\+?\d[\d\s-]{6,14}\d|[a-z][a-z .']{1,40}?)\s(?:ko\s)?(?:call|phone)\s(?:karo|lagao|करो|लगाओ)$", re.I)
MSG = re.compile(r"\b(?:message|msg|text|sms)\s(?:to\s)?([a-z][a-z .']{1,40}?|\+?\d[\d\s-]{6,14}\d)\s?(?:[:,-]|that|ki|कि|bolo|saying|likho)\s?(.{1,300})$", re.I)
PAY = re.compile(r"\b(?:pay|send|transfer|bhejo|भेजो|de do|दे दो|pay karo)\s(?:rs\.?|₹|rupees?|rupaye|रुपये)?\s?(\d[\d,]{0,12}(?:\.\d{1,2})?)\s?(?:rs\.?|₹|rupees?|rupaye|रुपये)?\s(?:to|ko|को)\s([a-z0-9._@-]{2,60}(?:@[a-z]{2,20})?|[a-z][a-z .']{1,40}?)(?:\s(?:by|via|se|से|using|through|on)\s([a-z ]{2,20}))?$", re.I)
PAY_HI = re.compile(r"^([a-z][a-z .']{1,40}?|[a-z0-9._-]{1,60}@[a-z]{2,20})\s(?:ko|को)\s(?:₹|rs\.?)?\s?(\d[\d,]{0,12})\s?(?:rupaye|rupees|₹|रुपये)?\s(?:bhejo|bhej do|de do|pay karo|भेजो|दे दो)$", re.I)
BAD_SCHEMES = ("javascript", "data", "file", "content", "intent", "vbscript")   # intent: can start any Android component; the alarm intent is built by the server, not stored
# idea 2 (owner yes 21 Dec, features.rajiPayLang OFF): "pay" said in the person's own language. RAJI only fills the UPI link;
# the person's own UPI app asks their PIN. Pattern: <name or UPI id> [ku/ki/ke/ge/nu/ne/la] <amount> [rupees] <send-verb>.
PAY_VERBS = {"ta": ("anuppu", "anuppunga", "அனுப்பு", "அனுப்புங்க"), "te": ("pampu", "pampandi", "పంపు", "పంపండి"),
             "kn": ("kalisu", "kalsu", "ಕಳುಹಿಸು", "ಕಳಿಸು"), "ml": ("ayakku", "ayakkoo", "അയക്കൂ", "അയക്കു"),
             "bn": ("pathao", "পাঠাও"), "mr": ("pathav", "pathva", "पाठव", "पाठवा"), "gu": ("moklo", "mokli do", "મોકલો")}
PAY_SAY = {"ta": "{app} திறந்து {to}க்கு ₹{amt} அனுப்பவா? PIN உங்கள் UPI app-ல் மட்டும்; RAJI தானாக பணம் அனுப்பாது.",
           "te": "{to}కి ₹{amt} పంపడానికి {app} తెరవనా? PIN మీ UPI app లోనే; RAJI స్వయంగా చెల్లించదు.",
           "kn": "{to}ಗೆ ₹{amt} ಕಳುಹಿಸಲು {app} ತೆರೆಯಲೇ? PIN ನಿಮ್ಮ UPI app ನಲ್ಲಿ ಮಾತ್ರ; RAJI ತಾನಾಗಿ ಪಾವತಿಸುವುದಿಲ್ಲ.",
           "ml": "{to}ന് ₹{amt} അയക്കാൻ {app} തുറക്കട്ടെ? PIN നിങ്ങളുടെ UPI app-ൽ മാത്രം; RAJI സ്വയം പണം അയക്കില്ല.",
           "bn": "{to}-কে ₹{amt} পাঠাতে {app} খুলব? PIN শুধু আপনার UPI app-এ; RAJI নিজে টাকা পাঠায় না।",
           "mr": "{to} ला ₹{amt} पाठवण्यासाठी {app} उघडू? PIN फक्त तुमच्या UPI app मध्ये; RAJI स्वतः पैसे पाठवत नाही.",
           "gu": "{to} ને ₹{amt} મોકલવા {app} ખોલું? PIN ફક્ત તમારી UPI app માં; RAJI જાતે પૈસા મોકલતું નથી."}
_VERB_LANG = {v: k for k, vs in PAY_VERBS.items() for v in vs}
PAY_IN = re.compile(r"^([a-z][a-z .']{1,40}?|[a-z0-9._-]{1,60}@[a-z]{2,20})\s(?:(?:ku|kku|ki|ke|ge|ke|nu|ne|la|ला|ને|কে|க்கு|కి|ಗೆ|ന്)\s)?(?:₹|rs\.?)?\s?(\d[\d,]{0,12})\s?(?:rupaye|rupees?|roopai|rupai|₹)?\s(" + "|".join(sorted(map(re.escape, _VERB_LANG), key=len, reverse=True)) + r")$", re.I)
UPI_ID = re.compile(r"^[a-z0-9._-]{2,50}@[a-z]{2,20}$", re.I)

def _hour(m) -> tuple[int, int] | None:
    h = m.group(1).lower(); h = int(h) if h.isdigit() else NUM.get(h)
    if h is None or not 0 <= h <= 24: return None
    mins = int(m.group(2) or 0); ap = (m.group(3) or "").lower().replace(".", ""); part = (m.group(4) or "").lower()
    if ap == "pm" or part in ("evening", "shaam", "शाम", "night", "raat", "रात", "afternoon", "dopahar", "दोपहर"):
        if h < 12: h += 12
    elif (ap == "am" or part in ("morning", "subah", "सुबह")) and h == 12: h = 0
    return (h % 24, min(mins, 59))

def danger(t: str) -> bool:
    """Somebody calls for help, in any of the languages."""
    return bool(SOS.search(t) and not SAVES.search(t))

def _alarm(t: str) -> tuple[int, int, bool] | None:
    """(hour, minute, tomorrow) of an alarm: raji_said reads it in every language; "alarm 7", a bare number, stays with the older rule."""
    if (got := raji_said.alarm(t, M.now_ms())) is not None: return got or None
    m = next((m for m in TIME.finditer(t) if m[1].isdigit() or m[3] or m[4]), None) if ALARM.search(t) else None      # "how do I set an alarm": "do" is 2 in Hindi, only with "baje"
    return (*hm, bool(TOMORROW.search(t))) if m and (hm := _hour(m)) else None

def parse(text: str, cfg: dict, langs: bool = False, db: Session | None = None) -> dict | None:
    """The device intent in a sentence, or None. Each has `kind`, `say` (what RAJI confirms), `android` / `ios` URLs (None when the platform has none)."""
    t = " ".join(text.split())[:300].rstrip(".!?").rstrip(); a = cfg["actions"]      # one space between words and a length cap: every pattern below then runs in linear time (CodeQL py/polynomial-redos)
    lang = detect(t)
    from .raji_care import told
    if a.get("sos", True) and danger(t):                         # first, before anything else: the dialler opens with the emergency number; the person presses call
        n = str(cfg.get("emergencyNumber") or "112")
        return {"kind": "sos", "number": n, "say": f"Call {n} now? Your phone's dialler opens; you press call. RAJI cannot call for you or send your location." if lang in ("en", "hi-Latn") else told(db, "sos", lang, n),
                "android": f"tel:{n}", "ios": f"tel:{n}", "route": "EmergencyInfo"}
    if a.get("alarm") and (hm := _alarm(t)):
        h, mi, tomorrow = hm; when = f"{h % 12 or 12}:{mi:02d} {'am' if h < 12 else 'pm'}"; when = when + (" tomorrow" if tomorrow else "") if lang == "en" else (raji_said.DAY_WORDS[lang][1] + ", " if tomorrow else "") + when
        return {"kind": "alarm", "hour": h, "minute": mi, "tomorrow": tomorrow, "say": raji_said.say("alarm", lang, when=when),
                "android": f"intent:#Intent;action=android.intent.action.SET_ALARM;i.android.intent.extra.alarm.HOUR={h};i.android.intent.extra.alarm.MINUTES={mi};B.android.intent.extra.alarm.SKIP_UI=false;S.android.intent.extra.alarm.MESSAGE=RAJI;end",
                "ios": None, "iosNote": "iPhone does not let apps set alarms. I can set a RAJI reminder at that time instead.", "fallback": {"reminder": f"Alarm {h % 12 or 12}:{mi:02d} {'am' if h < 12 else 'pm'}{' tomorrow' if tomorrow else ''}", "when": f"{'tomorrow ' if tomorrow else ''}at {h % 12 or 12}{':' + f'{mi:02d}' if mi else ''} {'am' if h < 12 else 'pm'}"}}
    if a.get("openApp") and ((m := OPEN.search(t)) or (m := OPEN_HI.match(t))):
        name = m.group(1).strip().lower(); url = cfg["apps"].get(name)
        if url: return {"kind": "openApp", "app": name, "say": f"Open {name.title()}?", "android": url, "ios": url}
        return {"kind": "openApp", "app": name, "say": f"I do not have a link for “{name}”. Ask the admin to add it, or open it from your home screen.", "android": None, "ios": None}
    if a.get("upiPay") and ((m := PAY.search(t)) or (m := PAY_HI.match(t)) or (langs and (m := PAY_IN.match(t)))):
        lang = _VERB_LANG.get(m.group(3).lower()) if m.re is PAY_IN else None
        if m.re is PAY: amount, to, via = m.group(1), m.group(2).strip(), (m.group(3) or "").strip().lower()
        else: to, amount, via = m.group(1).strip(), m.group(2), ""
        rupees = float(amount.replace(",", ""))
        if rupees <= 0 or rupees > float(cfg["upiMaxRupees"]): return {"kind": "upiPay", "refused": True, "say": f"RAJI opens UPI payments only up to ₹{int(cfg['upiMaxRupees'])}. For more, pay directly in your UPI app.", "android": None, "ios": None}
        pa = to if UPI_ID.match(to) else None
        q = f"pa={pa}&pn={to}&am={rupees:.2f}&cu=INR&tn=RAJI" if pa else None
        url = (cfg["apps"].get(via) or "upi://pay").split("?")[0] + ("?" + q if q else "")
        say = (PAY_SAY[lang].format(app="UPI app", to=to, amt=f"{rupees:g}") if pa and lang else f"Open {via.title() if via else 'your UPI app'} to pay ₹{rupees:g} to {to}? You will enter your UPI PIN there; RAJI never pays on its own."
               if pa else f"“{to}” is not a UPI id. Say the UPI id (name@bank) or pick the contact in your UPI app and type ₹{rupees:g} there.")
        return {"kind": "upiPay", "to": to, "upiId": pa, "rupees": rupees, "via": via or None, "say": say, "android": url if pa else (cfg["apps"].get(via) or "upi://pay"), "ios": url if pa else (cfg["apps"].get(via) or "upi://pay"), "pinInApp": True}
    if a.get("message") and (m := MSG.search(t)):
        to, body = m.group(1).strip(), m.group(2).strip(); num = re.sub(r"[\s-]", "", to) if re.match(r"^\+?\d", to) else None
        url = (f"sms:{num}?body=" if num else "sms:?body=") + _q(body)
        return {"kind": "message", "to": to, "text": body, "via": "sms", "say": f"Open Messages with “{body}” for {to}? You press send.", "android": url, "ios": url}
    if a.get("call") and (m := CALL.search(t)):
        to = (m.group(1) or m.group(2) or "").strip(); num = re.sub(r"[\s-]", "", to) if re.match(r"^\+?\d", to) else None
        return {"kind": "call", "to": to, "say": f"Call {to}? Your phone's dialler opens; you press call.", "android": f"tel:{num}" if num else "vibeloop://contacts?q=" + _q(to), "ios": f"tel:{num}" if num else "vibeloop://contacts?q=" + _q(to)}
    return None

OWN = {"openApp": ("externalApps", "Opening other apps"), "message": ("sms", "Writing text messages")}      # the person's own smaller switches under "phone"
def own(s: dict, it: dict | None) -> dict | None:
    """The same action, or a refusal that names the person's own switch for it (the app offers to turn it on)."""
    from .ai_stop import switch_off
    sw, name = OWN.get((it or {}).get("kind"), (None, None))
    if sw and not s["switches"].get(sw, True): raise switch_off(sw, f"{name} is off in your RAJI settings")
    return it

def _q(s: str) -> str:
    from urllib.parse import quote
    return quote(s, safe="")

class IntentIn(BaseModel): text: str = Field(min_length=1, max_length=500)

def bridge_url(db: Session) -> str:
    """The call voice server: typed in admin (callBridgeUrl) or, failing that, RJI_CALL_BRIDGE_URL on the server. Empty = none, and RAJI says waiting."""
    import os
    return (config(db).get("callBridgeUrl") or os.environ.get("RJI_CALL_BRIDGE_URL", "")).strip()

def _call_voice(db: Session, u: M.User, s: dict) -> dict:
    """RAJI speaking inside a live call: three yeses are needed (admin switch, the person's own opt-in, a media bridge that is really configured). Until all three, it says waiting."""
    from .realtime import feature
    admin_on = feature(db, u, "rjiCallVoice") is True; bridge = bool(bridge_url(db))
    return {"adminOn": admin_on, "yours": bool(s.get("callVoice")), "bridge": bridge, "ready": admin_on and bridge and bool(s.get("callVoice")),
            "note": "RAJI speaks in a call only when you turn this on, and it first tells the other person that an automated assistant is speaking. Calls are never recorded by RAJI."
                    + ("" if bridge else " Waiting: the call voice server is not set up yet.")}

@router.get("/rji/phone/capabilities")
def capabilities(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .rji_ai import gate, settings_of
    g = gate(db, u, "phone", count=False, switches=False); cfg = config(db); s = settings_of(db, u)
    from .realtime import feature
    wake = feature(db, u, "rjiWakeWord") is True
    return {"tier": g["tier"], "on": bool(s["switches"].get("phone")), "wakeWords": cfg["wakeWords"],
            "wake": {"adminOn": wake, "yours": bool(s.get("wakeWord")), "listening": wake and bool(s.get("wakeWord")) and bool(s["switches"].get("microphone")),
                     "note": "Listens on this phone only, with the phone's own speech engine, while LoopVib is open and the listening sign shows. It stops on low battery and when you leave the app. Nothing is recorded or sent until you say the wake word."}, "actions": cfg["actions"], "upiMaxRupees": cfg["upiMaxRupees"], "apps": sorted(cfg["apps"]),
            "callVoice": _call_voice(db, u, s),
            "limits": ["Wake word works only while the RAJI screen is open and the mic is on; no always-on listening.",
                       "Every action opens on your screen for your tap; nothing runs by itself.", "UPI: your UPI app asks your PIN; RAJI never pays, never sees the PIN, has no wallet.",
                       "iPhone does not let apps set alarms: RAJI sets a reminder instead.", "Alarms are understood in English and 12 Indian languages; opening apps, calls and messages in English and Hindi."]}

@router.post("/rji/phone/intent")
def intent(b: IntentIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .ai_stop import switch_off
    from .rji_ai import gate, settings_of
    g = gate(db, u, "phone", risk="medium"); s = settings_of(db, u)
    if not s["switches"].get("phone"): raise switch_off("phone", "Phone actions are off in your RAJI settings")
    cfg = config(db); text, woke = strip_wake(b.text, cfg)
    from .realtime import feature as _ft
    it = own(s, parse(text, cfg, langs=_ft(db, u, "rajiPayLang"), db=db))
    if not it: return {"intent": None, "woke": woke, "say": "I did not find a phone action in that. Try: “set alarm 6 am tomorrow”, “open Maps”, “call Amma”, “pay 200 to name@upi”."}
    db.commit()      # the use gate() counted is saved only when the answer is there
    return {"intent": it, "woke": woke, "confirmRequired": True, "tier": g["tier"]}

class CfgIn(BaseModel):
    wakeWords: list[str] | None = Field(default=None, max_length=30); actions: dict[str, bool] | None = None
    upiMaxRupees: int | None = Field(default=None, ge=1, le=100000); apps: dict[str, str] | None = None
    emergencyNumber: str | None = Field(default=None, pattern=r"^\d{3,5}$")
    callBridgeUrl: str | None = Field(default=None, max_length=300, pattern=r"^(https://[^\s/]+(/\S*)?)?$")      # owner 28 Dec: the call voice server typed here (empty = none); RJI_CALL_BRIDGE_URL still counts

@router.get("/admin/rji/phone")
def admin_get(db: Session = Depends(get_db), _=Depends(perm("config"))):
    import os
    c = config(db); typed = bool((c.get("callBridgeUrl") or "").strip()); env = bool(os.environ.get("RJI_CALL_BRIDGE_URL", "").strip())
    return {**c, "callBridge": {"set": typed or env, "from": "admin" if typed else "server" if env else None,
                                "waits": None if typed or env else "The call voice server's https address, typed here or set as RJI_CALL_BRIDGE_URL. Until then RAJI in calls says waiting, whatever the switches say."},
            "note": "Device intents the person taps to confirm. No background listening, no server-side payment, no wallet."}

@router.put("/admin/rji/phone")
def admin_put(b: CfgIn, db: Session = Depends(get_db), staff=Depends(perm("config"))):
    row = kv_lock(db, NS, "phone", {}); v = dict(row.value or {})
    if b.wakeWords is not None: v["wakeWords"] = [w.strip().lower()[:30] for w in b.wakeWords if w.strip()][:30] or DEFAULTS["wakeWords"]
    if b.actions is not None: v["actions"] = {k: bool(x) for k, x in b.actions.items() if k in DEFAULTS["actions"]}
    if b.upiMaxRupees is not None: v["upiMaxRupees"] = b.upiMaxRupees
    if b.emergencyNumber is not None: v["emergencyNumber"] = b.emergencyNumber
    if b.callBridgeUrl is not None:
        from .rji_models import _cloud_internal
        if b.callBridgeUrl and _cloud_internal(b.callBridgeUrl): raise HTTPException(422, "That address is a hosting provider's internal service, not a call voice server")
        v["callBridgeUrl"] = b.callBridgeUrl.strip()
    if b.apps is not None:
        if len(b.apps) > 40: raise HTTPException(422, "At most 40 app links")
        bad = [k for k, x in b.apps.items() if not re.match(r"^[a-z][a-z0-9+.-]{1,30}:", x) or x.split(":")[0].lower() in BAD_SCHEMES]
        if bad: raise HTTPException(422, f"Not an allowed link scheme: {', '.join(bad)}")
        v["apps"] = {k.strip().lower()[:30]: x.strip()[:120] for k, x in b.apps.items()}
    row.value = v; audit(db, staff.handle, "rji.phone.config", ",".join(k for k in ("wakeWords", "actions", "upiMaxRupees", "apps") if getattr(b, k) is not None)); db.commit(); return admin_get(db)


# ---- auto call accept (owner: "auto call accept and message … AI voice call speaking") -------------------------------------------------------
# LoopVib calls are WebRTC between two phones; the server carries no audio, so RAJI cannot "pick up" and talk inside the call without a media
# server (not built, needs the owner's yes). What is real: when a call to the person is MISSED or they are on do-not-disturb and their
# "calls" switch (autoAnswer) is on, RAJI replies in the caller's chat at once, in the caller's language, with the disclosure, the person's
# away text and, where a Piper voice exists, a spoken voice note of it; the caller's answer lands in the inbox like any auto-reply. Pro+.
AWAY = {"en": "{name} cannot take the call right now. Tell me what it is about and I will pass it on.", "hi": "{name} अभी कॉल नहीं ले सकते। बताइए किस बारे में है, मैं उन्हें बता दूँगा।",
        "hi-Latn": "{name} abhi call nahi le sakte. Bataiye kis baare mein hai, main unhe bata dunga.", "ta": "{name} இப்போது அழைப்பை எடுக்க முடியாது. என்ன விஷயம் என்று சொல்லுங்கள், நான் தெரிவிக்கிறேன்.",
        "te": "{name} ఇప్పుడు కాల్ తీసుకోలేరు. విషయం చెప్పండి, నేను తెలియజేస్తాను.", "kn": "{name} ಈಗ ಕರೆ ಸ್ವೀಕರಿಸಲು ಸಾಧ್ಯವಿಲ್ಲ. ವಿಷಯ ಹೇಳಿ, ನಾನು ತಿಳಿಸುತ್ತೇನೆ.", "ml": "{name} ഇപ്പോൾ കോൾ എടുക്കാൻ കഴിയില്ല. കാര്യം പറയൂ, ഞാൻ അറിയിക്കാം.",
        "mr": "{name} आता कॉल घेऊ शकत नाहीत. काय विषय आहे सांगा, मी कळवतो.", "bn": "{name} এখন কল ধরতে পারছেন না। কী বিষয়ে বলুন, আমি জানিয়ে দেব।", "gu": "{name} હમણાં કૉલ લઈ શકતા નથી. શું વિષય છે કહો, હું જણાવી દઈશ.",
        "pa": "{name} ਹੁਣ ਕਾਲ ਨਹੀਂ ਲੈ ਸਕਦੇ। ਦੱਸੋ ਕਿਸ ਬਾਰੇ ਹੈ, ਮੈਂ ਦੱਸ ਦਿਆਂਗਾ।", "or": "{name} ଏବେ କଲ୍ ନେଇପାରିବେ ନାହିଁ। କଣ ବିଷୟ କୁହନ୍ତୁ, ମୁଁ ଜଣାଇଦେବି।"}

def on_missed(db, c) -> bool:
    """From calls.missed, after the row says missed: write a small pending note for the rji loop (the caller's request never waits on TTS;
    vibeloop8 MED). Checks only what is cheap here. Never raises. True when a note was written."""
    try:
        from . import models as M
        from .realtime import feature
        from .rji_ai import settings_of
        from .rji_auto import _enqueue
        callee = db.get(M.User, c.callee_id)
        if not callee or callee.suspended or feature(db, callee, "rjiPhone") is not True: return False
        s = settings_of(db, callee)
        if not s["switches"].get("calls") or s.get("paused"): return False
        _enqueue(db, callee.id, {"kind": "call", "callId": c.id, "callerId": c.caller_id}); db.commit(); return True
    except Exception:
        db.rollback(); import logging; logging.getLogger("vibeloop.rji").exception("rji auto-answer note"); return False

def work_call(db, callee, n: dict) -> None:
    """From rji_auto._work_one in the loop: the gate, the text in the caller's language, the Piper voice note, the publish. Raises on a real fault."""
    from . import models as M
    from .rji_ai import gate, settings_of
    from .rji_lang import base, disclosure
    from .routes_chat import add_message, open_dm, publish_msg
    from .security import audit
    from .v2common import blocked_between
    from .vault_privacy import hides
    caller = db.get(M.User, n.get("callerId")); s = settings_of(db, callee)
    if not caller or not s["switches"].get("calls") or s.get("paused"): return
    try: g = gate(db, callee, "autoAnswer", risk="medium", count=False, switches=False)      # the "calls" switch and the pause were checked
    except Exception: return
    if blocked_between(db, callee.id, caller.id) or hides(db, callee.id, caller.id): return
    conv = open_dm(db, callee, caller)
    last = db.scalar(select(M.ChatMsg.at).where(M.ChatMsg.conv_id == conv.id, M.ChatMsg.sender == callee.id, M.ChatMsg.meta["auto"].as_string() == "rji-call").order_by(M.ChatMsg.at.desc()).limit(1))
    if last and M.now_ms() - last < 1_800_000: return        # once per half hour per caller
    lang = base(((caller.settings or {}).get("lang")) or (caller.profile or {}).get("lang") or s.get("lang") or "en")
    text = disclosure(lang, callee.name or callee.handle) + " " + (s.get("awayText") or AWAY.get(lang, AWAY["en"]).format(name=callee.name or callee.handle))
    with db.begin_nested(): m = add_message(db, conv, callee, "text", text, meta={"auto": "rji-call", "lang": lang, "callId": n.get("callId")})
    spoken = None
    if s["switches"].get("voiceReplies", True):
        from .rji_voice import _piper
        if url := _piper(db, callee, text, lang):
            mid = url.split("?")[0].split("/")[-1].split(".")[0]
            with db.begin_nested(): spoken = add_message(db, conv, callee, "audio", "", attachment={"url": f"/media/{mid}.wav", "mime": "audio/wav", "kind": "audio", "name": "rji-ai.wav"}, meta={"auto": "rji-call", "lang": lang})
    audit(db, callee.handle, "rji.act", f"autoAnswer call {n.get('callId')} lang={lang} tier={g['tier']}"); db.commit()
    publish_msg(db, conv, m)
    if spoken: publish_msg(db, conv, spoken)
