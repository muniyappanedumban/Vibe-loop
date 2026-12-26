"""RAJI and "why is this closed for me?", and the morning note for staff (owner, 17 Dec: REST_23 section Z). Fixed rules only, no model, so both work with no model and cost nothing.

rajiWhy      (OFF; needs rji + raji01 only inside RAJI itself)  POST /raji/why {text | feature}: the reason and the one next step, read fresh from the parts that decide: the
             account's own state, the switch, the admin's rule (access.py), the plan (entitlements.has) and the person's own choice. POST, so nobody's question ends up in a
             server log. The same answer comes in RAJI's chat, by text or by voice. It also answers while an account waits for payment.
rajiMorning  (OFF; needs rjiAdmin)  GET /admin/rji/morning: came in, failed, waiting, odd, ending soon, for staff who may read the money. Totals only: no name, number or account.
             Each line says which numbers it comes from. The money is finance_close.figures, the one place that adds up a day.

RAJI never pays, refunds, opens, prices or asks for anything here: both only read. A refused part says who to ask, never why another person was refused."""
import re
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session
from . import models as M
from .config_resolver import BASE
from .db import get_db
from .feature_registry import META
from .perms import perm
from .security import current_user

router = APIRouter(tags=["raji-why"])
BASE["features"].setdefault("rajiWhy", False); META["rajiWhy"] = ("rji", "vibeloop3", "low", [])
BASE["features"].setdefault("rajiMorning", False); META["rajiMorning"] = ("core", "vibeloop3", "normal", ["rjiAdmin"])
DAY, IST = 86_400_000, 19_800_000

WHY = re.compile(r"\bwhy\b.{0,60}\b(?:closed|locked|blocked|off|missing|not (?:open|on|working|available|there|allowed)|can(?:'?t|not| not)|won'?t)\b"
                 r"|\bwhy can(?:'?t|not)\b|\bwhat do i need\b.{0,60}|\bhow (?:do|can) i (?:unlock|open up|get access)\b", re.I)
SELF = re.compile(r"\b(?:my|this|the) (?:account|app|loopvib)\b|\bmy home\b|\b(?:is|was) (?:this|it|everything) (?:closed|locked|blocked)\b", re.I)
OPEN_AT = {"help": "ContactSupport", "plans": "Subscription", "birthday": "EditProfile", "access": "MyAccess", "join": "JoinFee"}
SMALL = set("a an and the for of in on to my your our with is it this that by at one new part raji do i need why what closed locked open can cant not".split())
PLAN_WORDS = {"hd_download": "hd download", "uhd_download": "4k download", "watermark_free": "no watermark", "ad_free_glow": "no ads", "business_team": "business team", "extra_storage": "extra storage",
              "watch_party": "party", "auto_edits": "auto edits", "advanced_filters": "advanced filters", "magic_filters": "magic filters", "story_analytics": "story analytics",
              "priority_support": "priority support", "creator_tools_pro": "creator tools pro", "business_updates": "business updates", "studio_video": "studio video", "studio_audio": "studio audio",
              "hd_export": "hd export", "uhd_export": "4k export", "exclusive_access": "exclusive posts", "community_boost": "group boosts"}


def _words(s: str) -> set[str]: return {w for w in re.findall(r"[\w]+", s.lower().replace("'", "")) if w not in SMALL}

def find(q: str) -> str | None:
    """The part the person named: every word of its name is in the question; the longest name wins. Two of the same length: None, so nobody gets the wrong answer."""
    from .feature_center import ids, switch_lines
    said = _words(q); best: dict[int, list[str]] = {}
    for k, name in [*PLAN_WORDS.items(), *((k, v["name"]) for k, v in switch_lines().items() if k in ids())]:
        w = _words(name)
        if w and w <= said: best.setdefault(len(w), []).append(k)
    top = best.get(max(best, default=0), []); return top[0] if len(top) == 1 else None

def _day(ms: int) -> str:
    import datetime as dt
    return dt.datetime.fromtimestamp((ms + IST) / 1000, dt.timezone.utc).strftime("%d-%m-%Y")

def _say(say: str, why: str, go: str | None = None) -> dict: return {"kind": "part", "say": say, "why": why, "open": OPEN_AT.get(go or "")}

def account(db: Session, u: M.User) -> dict | None:
    """What closes the whole account, or None when nothing does."""
    if u.suspended: return _say("Our team has stopped this account. Open Help to ask why, or to ask for another look.", "stopped", "help")
    j = _join(db, u)
    if not j or j.get("state") != "wait": return None
    if j.get("need") == "birthDate": return _say("Your account waits for your date of birth. Open the joining page and add it.", "join_birth", "join")
    if j.get("need") == "idProof": return _say("Your account waits for a paper that shows who you are. Open the joining page to send it.", "join_paper", "join")
    cost = f" The verification amount is {_rs(j['amount'])}, once." if j.get("amount") else ""
    if j.get("payment") == "checking": return _say("Your payment isn't confirmed yet. If you have paid, please don't pay again: your account opens by itself when the payment is confirmed. If you haven't finished, go on from the joining page.", "join_checking", "join")
    if j.get("payment") == "failed": return _say(f"Your last payment didn't go through, so your account isn't open yet.{cost} You can try again on the joining page, or open Help if money was taken.", "join_failed", "join")
    return _say(f"Your account is made, but it isn't open yet.{cost} Help, your data, deleting the account and emergency help work before you pay.", "join_fee", "join")

def _join(db: Session, u: M.User) -> dict | None:
    """The joining fee's own answer for this person (join_fee.py, vibeloop5); None where that part isn't there."""
    from .raji_paywords import part
    f = part("join_fee", "facts"); return f(db, u) if f else None

def reason(db: Session, u: M.User, key: str) -> dict:
    from .access import ADULT_ONLY, access, _switch
    from .adult import is_known_adult
    from .entitlements import has, keys
    from .realtime import feature
    if not _switch(db, u, key, "glow") and not _switch(db, u, key, "hush"): return _say("This part isn't switched on for you yet. There is nothing you need to do or pay.", "switch_off")
    if key in ADULT_ONLY and not is_known_adult(u): return _say("This part is only for people of 18 and over. If you are, check the date of birth in your profile.", "age", "birthday")
    if feature(db, u, "access_v2") is not True:      # the admin's rules decide nothing while that switch is off, so they are no reason either
        if key in keys() and not has(db, u, key): return _say("This part comes with a plan. Open Plans to see which one has it and what it costs.", "plan", "plans")
        return _say("This part is open for you. If it doesn't work, close the page and open it again, or ask our team in Help.", "open", "help")
    a = access(db, u, key)
    if not a["allowed"] and (h := access(db, u, key, "hush"))["allowed"]: a = h
    if a["allowed"]: return _say("This part is open for you. If it doesn't work, close the page and open it again, or ask our team in Help.", "open", "help")
    if a["why"] == "pref_off": return _say("You switched this part off yourself. You can switch it on again in your settings.", "own_choice", "access")
    if a["why"] == "denied":
        return _say("Our team has closed this part for your account" + (f" until {_day(a['endsAt'])}" if a["endsAt"] else "") + ". Open Help to ask about it.", "denied", "help")
    if a["why"] == "not_entitled":
        if feature(db, u, "accessRequests") is True:
            from .access_requests import missing
            need = {"adult": "to be 18 or over", "mobile": "a checked mobile number", "verification": "a checked account"}
            if m := missing(db, u, key): return _say("For this part you still need " + ", ".join(dict.fromkeys(need.get(x, "an accepted paper") for x in m)) + ".", "needs", "access")
        return _say("This part comes with a plan. Open Plans to see which one has it and what it costs.", "plan", "plans")
    return _say("This part is closed for you. Open Help and our team will look.", "closed", "help")

def _out(db: Session, u: M.User, a: dict) -> dict:
    """No plan, price or pay page whose kind of payment is off (raji_paywords)."""
    from .raji_paywords import CLOSED, answer
    r = answer(db, u, a); return {**r, "why": "not_open"} if r["say"] == CLOSED else r

def why_answer(db: Session, u: M.User, q: str) -> dict | None:
    """For RAJI's chat and voice: None when this isn't such a question or the part is off, so nothing else changes."""
    from .realtime import feature
    if not WHY.search(q) or feature(db, u, "rajiWhy") is not True: return None
    key = find(q)
    if got := account(db, u): return _out(db, u, got)
    if key: return _out(db, u, reason(db, u, key))
    return _say("Your account is open. Tell me which part you mean, by its name.", "which") if SELF.search(q) else None


class WhyIn(BaseModel):
    text: str = Field(default="", max_length=400); feature: str | None = Field(default=None, max_length=60, pattern=r"^[A-Za-z0-9_.]+$")

@router.post("/raji/why")
def why(b: WhyIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """For the page of a closed part ("ask RAJI why") and for an account that waits. Without RAJI's other switches: a person who can't get in must still be told why."""
    from .feature_center import ids
    from .entitlements import keys
    from .realtime import feature
    if feature(db, u, "rajiWhy") is not True: raise HTTPException(404, "Not available")
    if got := account(db, u): return _out(db, u, got)
    key = b.feature or find(b.text)
    if key and key not in ids() and key not in keys(): key = None
    return _out(db, u, reason(db, u, key)) if key else _say("Tell me which part you mean, by its name.", "which")


# ---------------------------------------------------------------- help with a payment (Z6, the owner's text, section 12)
PAY = re.compile(r"\b(?:payments?|paid|pay(?:ing)?|money|amount|charged?|deducted|debited|refunds?|upi|transaction)\b", re.I)
TWICE = re.compile(r"\b(?:twice|two times|2 times|double|doubly|again by mistake)\b.{0,30}\b(?:paid|charged?|payments?|deducted|debited|money)\b|\b(?:paid|charged?|payments?|deducted|debited|money)\b.{0,30}\b(?:twice|two times|2 times|double)\b", re.I)
BACK = re.compile(r"\b(?:where|when|what|status|did|has|is|show|check|not)\b.{0,30}\brefund(?:ed)?\b|\brefund\b.{0,20}\b(?:status|come|arrive|late|pending)\b|\bmoney back\b", re.I)
AGAIN = re.compile(r"\b(?:can'?t|cannot|can ?not|why|when can i|not able to)\b.{0,30}\b(?:pay|try|payment)\b.{0,12}\bagain\b|\bretry\b.{0,20}\bpayment\b|\bpayment\b.{0,20}\b(?:blocked|retry)\b", re.I)
STATE = re.compile(r"\b(?:status|where|what happened|did|has|is|was|why|check|show|went|go(?:ne)? through|not)\b.{0,40}\b(?:my|the|last|this) (?:last |latest )?payment\b|\bmy (?:last |latest )?payment\b.{0,30}\b(?:status|fail\w*|pending|stuck|success\w*|go through|gone|waiting|done)\b"
                   r"|\b(?:money|amount)\b.{0,20}\b(?:taken|deducted|debited|gone|cut|left my account)\b", re.I)
HOW = [(re.compile(r"\bhow\b.{0,30}\b(?:pay|payment|use)\b.{0,20}\b(?:with |by |using |through )?(?:a )?qr\b", re.I), "On the payment page choose QR, scan it with any UPI app and approve it there. Then come back: the payment shows as paid when the payment company confirms it."),
       (re.compile(r"\bhow\b.{0,30}\b(?:pay|payment|use)\b.{0,20}\bupi\b", re.I), "On the payment page choose UPI, pick your UPI app and approve it there. You type your UPI PIN only inside your UPI app, never in LoopVib and never to me."),
       (re.compile(r"\bhow\b.{0,30}\b(?:pay|payment|use)\b.{0,20}\bcard\b", re.I), "On the payment company's own page choose Card and type the details there. LoopVib never sees your card number, and you should never send it in a chat."),
       (re.compile(r"\bhow (?:do|can|to)\b.{0,12}\b(?:i )?(?:pay|check ?out)\b|\bwhich (?:payment methods?|ways? (?:can i|to) pay)\b", re.I), "Tap the Pay button on what you are buying. The payment page shows the ways to pay that work for it. It counts as paid only when the payment company confirms it, not when a page says so.")]
SECRET = re.compile(r"\b(?:cvv|upi ?pin|m?pin(?!\s?code)|otp|net ?banking password|bank password)\b\s{0,9}(?:(?:is|:|=|-)\s{0,9})?\d{3,8}\b|\b(?:\d[ -]?){13,19}\b", re.I)
NEVER = "Please don't send me a card number, CVV, UPI PIN, bank password or code. I never ask for them and I don't use them. If somebody asks you for one, it is a fraud."

def _line(o: dict) -> str:
    from .raji_bills import IST as ZONE
    import datetime as dt
    return f"{o['label']}, {_rs(o['amount'])}, {dt.datetime.fromtimestamp(o['at'] / 1000, ZONE).strftime('%d-%m-%Y')}"

def pay_answer(db: Session, u: M.User, q: str) -> dict | None:
    """Status, a second try, a refund, a double charge: only what the server has recorded (the same as GET /me/orders and /me/refund-requests), never what the person or a picture says.
    It changes nothing: checking again, trying again and asking for money back are the person's own taps on those pages."""
    from .realtime import feature
    if feature(db, u, "rajiWhy") is not True: return None
    if SECRET.search(q): return {"kind": "part", "say": NEVER, "why": "secret", "open": None}
    if not (TWICE.search(q) or BACK.search(q) or AGAIN.search(q) or STATE.search(q) or any(rx.search(q) for rx, _ in HOW)): return None
    from .raji_paywords import shown
    if got := next((say for rx, say in HOW if rx.search(q)), None):
        from .money_pauses import KINDS
        return _say(got, "how") if any(shown(db, u, k) for k in KINDS) else _say("Paying isn't open right now. There is nothing you need to pay.", "not_open")
    from .routes_my_orders import order_json
    out = lambda say, why, oid=None, go="PaymentResult": {"kind": "part", "say": say, "why": why, "open": go if oid else "Purchases", **({"params": {"orderId": oid}} if oid else {})}
    rows = list(db.scalars(select(M.Order).where(M.Order.user_id == u.id).order_by(M.Order.at.desc()).limit(50))); seen = [(o, order_json(o, db)) for o in rows]
    if BACK.search(q) and not TWICE.search(q):
        from .refund_requests import mine
        from . import models_recon as R
        asked = mine(u, db); said = {"requested": "Our team is looking at it.", "approved": "Our team said yes. The money is on its way; the bank can need some days.", "refunded": "It was sent back.", "rejected": "Our team said no. The reason is in the request.", "failed": "Sending it back didn't work. Our team is on it."}
        if asked:
            r = asked[0]; amount = (r["refund"] or {}).get("amount") or r["orderAmount"]
            return {"kind": "part", "say": f"Your newest refund request{f' for {_rs(amount)}' if amount else ''}: {said.get(r['status'], 'Open it to see where it stands.')}", "why": "refund", "open": "RefundRequests"}
        r = db.scalar(select(R.Refund).join(M.Order, M.Order.id == R.Refund.order_id).where(M.Order.user_id == u.id).order_by(R.Refund.at.desc()).limit(1))
        if r: return out(f"Your newest refund, {_rs(r.amount)}: " + {"processed": "it was sent back.", "failed": "sending it back didn't work. Our team is on it."}.get(r.status, "it is on its way; the bank can need some days."), "refund", r.order_id)
        return _say("I see no refund in your account. To ask for one, open the payment in My payments.", "no_refund") | {"open": "Purchases"}
    if TWICE.search(q):
        paid = [(o, d) for o, d in seen if d["status"] == "paid" and not d["testMode"]]
        pair = next((a for i, a in enumerate(paid) for b in paid[i + 1:] if (a[0].kind, a[0].ref_id, a[0].amount) == (b[0].kind, b[0].ref_id, b[0].amount) and abs((a[0].paid_at or a[0].at) - (b[0].paid_at or b[0].at)) < DAY), None)
        if pair: return out(f"I see two confirmed payments for the same thing: {_line(pair[1])}. Open this one and ask for the money back with the reason Charged twice. Our team decides; I can't give money back.", "double", pair[0].id)
        wait = next((x for x in seen if x[1]["status"] == "pending"), None)
        if wait: return out(f"I see one payment that isn't confirmed yet: {_line(wait[1])}. Please don't pay again. If it was taken twice, it goes back or our team sends it back. Open Help to report it.", "double_waiting", wait[0].id)
        return _say("I see no second payment in LoopVib's records. If your bank shows two, open Help and send the two bank lines. A person will check with the payment company.", "double_none", "help")
    real = [x for x in seen if x[1]["status"] != "cancelled"]
    if not real: return _say("I see no payment in your account.", "no_payment")
    o, d = next((x for x in real if x[1]["status"] == "pending"), real[0]) if AGAIN.search(q) else real[0]; st = d["status"]
    from .pay_words import of
    w = of(db, o); say = f"{_line(d)}. {w['title']}. {w['say']}"      # the payment page's own words, so RAJI and that page say one thing
    if st == "pending": return out(say, "waiting", o.id)
    if st == "paid": return out(say + (" It was a test, no real money." if d["testMode"] else ""), "paid", o.id)
    if st == "refunded": return out(say, "refunded", o.id)
    return out(say + ("" if shown(db, u, o.kind) else " This kind of payment isn't open right now."), "failed", o.id)


# ---------------------------------------------------------------- something doesn't work (page 99: Find the fault, Technical help)
# rajiFindFault  (OFF)  POST /raji/fault: three short questions with buttons, then ONE next step. Fixed table, nothing is guessed and nothing is stored.
# rajiTechHelp   (OFF)  "the camera is not working" in RAJI's chat or voice: the steps for that part, and whether our own error page has the same fault from others today (error_desk.py:
#                       a count for a part, never who).
for _k, _need in (("rajiFindFault", ["rji"]), ("rajiTechHelp", ["rji", "rjiChat"])): BASE["features"].setdefault(_k, False); META[_k] = ("rji", "vibeloop15", "low", _need)
# id: (name, the words people use, the first word of the server addresses it stands on (error_desk.module), steps)
FAULTS = {"signin": ("Signing in", r"sign ?in|log ?in|login|sign ?up", ("auth",), ["Check that the number or e-mail is the one of this account.", "Ask for a new code and use only the newest one.", "Check that the phone's date and time are set by themselves."]),
          "messages": ("Messages", r"messages?|chats?|hush", ("chats", "messages"), ["Check that you are online.", "Close the chat and open it again.", "If one person never answers, look whether one of you blocked the other."]),
          "calls": ("Calls", r"calls?|calling", ("calls",), ["Allow the microphone and camera for LoopVib in the phone's settings.", "Try once with Wi-Fi off, on mobile data.", "Close other apps that use the microphone."]),
          "camera": ("Camera and pictures", r"camera|photos?|pictures?", ("media", "uploads"), ["Allow the camera and photos for LoopVib in the phone's settings.", "Close other apps that use the camera.", "Look whether the phone has free space."]),
          "upload": ("Posting", r"upload(?:ing)?|post(?:ing)?|story|stories|reels?", ("posts", "media", "uploads"), ["Check that you are online. Wi-Fi is better for a long video.", "Try a shorter video or a smaller photo.", "Look in your drafts: what you made is often still there."]),
          "video": ("Videos and sound", r"videos?|sound|audio|play(?:ing)?", ("feed", "media"), ["Turn the sound up and look at the silent button of the phone.", "Choose a lower picture quality on a slow line.", "Close the app and open it again."]),
          "notices": ("Notifications", r"notifications?|notices?|alerts?", ("notices", "push"), ["Allow notifications for LoopVib in the phone's settings.", "Look at the quiet hours in LoopVib's settings.", "Take LoopVib off the phone's battery saver list."]),
          "app": ("The app itself", r"app|loopvib|screen|phone", (), ["Close the app and open it again.", "Install the newest version from your app store.", "Start the phone again."])}
FAULT_ASK = [("part", "What doesn't work?", [(k, v[0]) for k, v in FAULTS.items()]), ("how", "What do you see?", [("closed", "It closes or stops"), ("nothing", "Nothing happens"), ("words", "It shows a message"), ("slow", "It is slow")]),
             ("tried", "Did you close the app and open it again?", [("no", "Not yet"), ("yes", "Yes, still the same"), ("before", "It worked before the last update")])]
BROKEN = re.compile(r"\b(?:not work(?:ing)?|does ?n[o']?t (?:work|open|load|play|send)|won'?t (?:open|load|play|send|work)|stopped working|crash(?:es|ed|ing)?|stuck|freez(?:es|ing)|frozen|too slow|very slow|keeps closing|nahi chal|kaam nahi|velai seiyala|work agala|work aagala|varala)\b|काम नहीं|नहीं चल|नहीं खुल|बंद हो जा|अटक|नहीं जा रह|नहीं आ रह|वर्क नहीं|வேலை செய்யமாட்|திறக்கவில்லை|திறக்கல|போகவில்லை|வரவில்லை|ஒர்க் ஆகல|நின்றுவிடு|வேலை செய்யவில்லை|வேலை செய்யல", re.I)
INDIC = {"signin": r"लॉग ?इन|साइन ?इन|ओटीपी|உள்நுழை|லாகின்|சைன் ?இன்", "messages": r"मैसेज|संदेश|चैट|செய்தி|மெசேஜ்|சாட்", "calls": r"कॉल|அழைப்பு|கால்(?= )", "camera": r"कैमरा|कैमरे|फ़?ोटो|फोटो|तस्वीर|கேமரா|போட்டோ|புகைப்பட|படம்", "upload": r"अपलोड|पोस्ट|स्टोरी|रील|பதிவேற்ற|அப்லோட்|போஸ்ட்|பதிவு|ஸ்டோரி|ரீல்",
         "video": r"वीडियो|विडियो|आवाज़?|साउंड|வீடியோ|காணொளி|சத்தம்|ஒலி|ஆடியோ", "notices": r"नोटिफ़?िकेशन|सूचना|அறிவிப்பு|நோட்டிஃ?பிகேஷன்", "app": r"ऐप|एप|फ़?ोन|स्क्रीन|ஆப்|செயலி|போன்|ஸ்கிரீன்"}
WISH = re.compile(r"\b(?:write|draw|make|create|design|compose|draft|translate|suggest|imagine|(?:post|story|stories|poem|song|video|film|reel|caption|script|joke|essay|article|letter|picture|idea|ideas) (?:about|on|of|for)|likh\w*|bana(?:o|do|na|de|iye)|kavita|kahani|ezhuth\w*|ezhudh\w*|kathai|kavithai)\b|लिख|बनाओ|बना दो|बनाइए|कहानी|कविता|எழுது|எழுதி|கதை|கவிதை|உருவாக்கு", re.I)
SITUATION = re.compile(r"\bstuck (?:at|in|on|between|with|behind)\b|\b(?:car|bike|plane|train|bus|market|stock|truck|flight) crash\w*|\bfrozen (?:food|lake|peas|fish|chicken|shoulder|river|dessert|yogh?urt)\b", re.I)      # not about the app
NEAR_BY = 28      # letters between the part and the fault
SEEN_FROM = 10      # the page of faults counts faults, not people: one person trying again and again must not look like everybody

OURS = "{x}: our own page of faults counted this part {n} times since yesterday, so it may be on our side. Look at the status page, or try again later."
def seen_by_others(db: Session, part: str) -> int:
    """How often our own error page counted an open fault in this part today and yesterday, without the staff pages. It counts faults, not people. 0: nothing there, or it can't be read."""
    from . import observability as O
    from .error_desk import NS
    mods = FAULTS[part][2]; days = {O._ist_day(M.now_ms()), O._ist_day(M.now_ms() - DAY)}
    if not mods: return 0
    return sum(int(n) for v in db.scalars(select(M.KV.value).where(M.KV.ns == NS, M.KV.value["module"].as_string().in_(mods))) if not v.get("solved") and not str(v.get("where") or "").lstrip("#").startswith("/admin") and v.get("source") in ("api", "job", "service") for d, n in (v.get("days") or {}).items() if d in days)

def fault_step(db: Session, part: str, how: str, tried: str, lang: str = "en") -> dict:
    from .raji_mind_words import tr
    x = _fault_step(db, part, how, tried, lang); says = x.pop("_say", [x["say"]]); return {**x, "say": x["say"] if x["why"] == "ours" else " ".join(tr(lang, i) for i in says)}

def _fault_step(db: Session, part: str, how: str, tried: str, lang: str) -> dict:
    from .raji_mind_words import tr
    """One next step. Others have it too: nothing to do for the person. Closing and opening again comes first when nobody tried it."""
    name, _, _, steps = FAULTS[part]
    if (n := seen_by_others(db, part)) >= SEEN_FROM: return {"say": tr(lang, OURS, x=tr(lang, name), n=n), "why": "ours", "open": "ServiceStatus"}
    if tried == "no": return {"say": "Close the app fully and open it again. Most small faults go away with this. Come back here if it stays.", "why": "restart", "open": None}
    if tried == "before": return {"say": "Look in your app store for a newer version first. If you have the newest one, tell our team: write which phone you have.", "why": "update", "open": "ContactSupport"}
    if how == "words": return {"say": "Take a picture of the message and send it to our team. The words in it tell us what is wrong. Leave out codes and passwords.", "why": "message", "open": "ContactSupport"}
    if how == "slow": return {"say": "Try once on another network, for example mobile data in place of Wi-Fi. If it is still slow, tell our team the time and the place.", "why": "slow", "open": None}
    return {"say": "", "_say": [steps[0], steps[1] if how == "nothing" else steps[-1]], "why": "steps", "open": "ContactSupport" if how == "closed" else None}

class FaultIn(BaseModel): part: str | None = Field(default=None, max_length=12); how: str | None = Field(default=None, max_length=12); tried: str | None = Field(default=None, max_length=12)

@router.post("/raji/fault")
def fault(b: FaultIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .realtime import feature
    from .rji_ai import on_for
    if not on_for(db, u) or feature(db, u, "rajiFindFault") is not True: raise HTTPException(404, "Not available")
    from .raji_mind_words import mine, tr
    got = b.model_dump(); g = mine(db, u)
    for i, (key, ask, choices) in enumerate(FAULT_ASK, 1):
        if got[key] is None: return {"ask": key, "n": i, "of": len(FAULT_ASK), "say": tr(g, ask), "choices": [{"id": c, "name": tr(g, n)} for c, n in choices]}
        if got[key] not in dict(choices): raise HTTPException(422, "Pick one of the answers")
    return {"done": True, "part": b.part, "partName": tr(g, FAULTS[b.part][0]), **fault_step(db, b.part, b.how, b.tried, g)}

def broken_part(q: str) -> str | None:
    """The part of the app a sentence says is broken, or None: a wish to write or make something, or a fault that is far from the part, is not that."""
    if WISH.search(q) or SITUATION.search(q): return None
    best = None
    for k, v in FAULTS.items():
        for m in re.finditer(rf"\b(?:{v[1]})\b|{INDIC[k]}", q, re.I):
            for f in BROKEN.finditer(q):
                far = max(f.start() - m.end(), m.start() - f.end(), 0)
                if far <= NEAR_BY and not re.search(r"[.!?।]", q[min(m.end(), f.end()):max(m.start(), f.start())]) and (best is None or (k == "app", far) < best[0]): best = ((k == "app", far), k)      # the nearest one; "the app" only when nothing else is named
    return best[1] if best else None

def tech_answer(db: Session, u: M.User, q: str, lang: str | None = None) -> dict | None:
    from .raji_mind_words import mine, tr
    from .realtime import feature
    if not BROKEN.search(q) or feature(db, u, "rajiTechHelp") is not True: return None
    if not (part := broken_part(q)): return None
    g = lang or mine(db, u, q); name = tr(g, FAULTS[part][0])
    if (n := seen_by_others(db, part)) >= SEEN_FROM: return _say(tr(g, OURS, x=name, n=n), "ours") | {"open": "ServiceStatus"}
    return _say(tr(g, "{x}. Try this, one after the other:", x=name) + "\n" + "\n".join(f"{i}. {tr(g, s)}" for i, s in enumerate(FAULTS[part][3], 1)) + "\n" + tr(g, "If it stays, our team helps you."), "steps", "help")


def chat(db: Session, u: M.User, q: str) -> dict | None:
    """For RAJI's chat, voice and the RAJI 1.0 page: a secret first, then bills, payments and what is closed. None: not such a question, RAJI goes on as before."""
    from .raji_bills import bill_answer
    from .raji_ads import chat as ad_answer
    return pay_answer(db, u, q) or bill_answer(db, u, q) or ad_answer(db, u, q) or why_answer(db, u, q) or tech_answer(db, u, q)


# ---------------------------------------------------------------- the morning note for staff
def _rs(p: int) -> str:
    from .raji_bills import rs
    return rs(p)

def _many(n: int, w: str) -> str: return f"{n:,} {w}{'' if n == 1 else 's'}"

def _n(db: Session, *where) -> int: return int(db.scalar(select(func.count()).where(*where)) or 0)

def _joined(db: Session, a: int, b: int) -> dict | None:
    from .raji_paywords import part
    f = part("join_fee", "totals"); return f(db, a, b) if f else None

def note(db: Session, now: int | None = None) -> dict:
    """Yesterday (India time), next to the seven days before it. Only counted facts; a part that can't be read says so instead of 0."""
    import datetime as dt
    from . import finance_close as F, models_recon as R
    from .rji_plans import RjiSub
    from .trust_models import TrustCheck, TrustDoc
    now = now or M.now_ms(); O = M.Order; today = dt.datetime.fromtimestamp((now + IST) / 1000, dt.timezone.utc).date(); day = lambda i: (today - dt.timedelta(days=i)).isoformat()
    real = (O.test_mode.is_(False), ~O.note.startswith("demo")); s, e = F._span(day(1)); y = F.figures(db, day(1), book=False); before = [F.figures(db, day(i), book=False)["gross"] for i in range(2, 9)]
    failed, tried = _n(db, O.status.in_(("failed", "expired")), O.at >= s, O.at < e, *real), _n(db, O.at >= s, O.at < e, *real)
    out = [{"id": "in", "say": (f"{_rs(y['gross'])} came in yesterday from {_many(sum(x['orders'] for x in y['paid'].values()), 'payment')}." if y["gross"] else "Nothing came in yesterday.") + (f" {_rs(y['refunded'])} went back." if y["refunded"] else ""),
            "from": [{"what": k, "n": x["orders"], "paise": x["amount"]} for k, x in sorted(y["paid"].items())], "page": "finance"},
           {"id": "failed", "say": f"{failed} of {tried} payments started yesterday failed or ran out of time." if tried else "No payment was started yesterday.", "from": [{"what": "Started", "n": tried}, {"what": "Failed or ran out", "n": failed}], "page": "money"}]
    unknown, refunds = _n(db, O.status.in_(("creating", "unknown")), *real), _n(db, R.Refund.status.in_(("requested", "processing")), R.Refund.order_id == O.id, *real)
    from .models_shop import ShopStore
    from .models_shop_drivers import ShopDriver      # papers: a check that waits, and what somebody added whose account, store or driving can't start without it
    needs = or_(TrustDoc.user_id.in_(select(M.User.id).where(M.User.profile["idPending"].as_boolean() == True)), TrustDoc.user_id.in_(select(ShopStore.owner_id)), TrustDoc.user_id.in_(select(ShopDriver.user_id)))      # noqa: E712
    papers = _n(db, TrustCheck.status == "in_review") + _n(db, TrustDoc.status.in_(("added", "in_review")), needs); wait = [{"what": "Payments without a clear answer", "n": unknown}, {"what": "Refunds not finished", "n": refunds}, {"what": "Papers to check", "n": papers}]
    out.append({"id": "waiting", "say": "Waiting for a person: " + ", ".join(f"{x['what'].lower()} {x['n']}" for x in wait if x["n"]) + "." if any(x["n"] for x in wait) else "Nothing waits for a person.", "from": wait, "page": "refunds" if refunds else "txmon" if unknown else "trustdesk"})
    if j := _joined(db, s, e):
        names = {"join": "Verification amounts", "second": "Verification for another account", "creator": "Creator editions", "brand": "Brand editions"}; rows = [{"what": w, "n": j[k]["paid"], "paise": j[k]["amount"]} for k, w in names.items() if k in j]
        out.insert(1, {"id": "joining", "say": f"Joining and edition fees yesterday: {_many(sum(x['n'] for x in rows), 'payment')}, {_rs(sum(x['paise'] for x in rows))}. Accounts waiting for payment: {j.get('waiting', 0)}.", "from": [*rows, {"what": "Accounts waiting", "n": j.get("waiting", 0)}], "page": "finance"})
    odd, ex = [], F.exceptions(db, day(1)); mid = sorted(before)[3]
    if tried >= 10 and failed * 2 > tried: odd.append({"say": "More than half of yesterday's payments failed.", "from": [{"what": "Started", "n": tried}, {"what": "Failed or ran out", "n": failed}]})
    if over := sum(1 for x in ex if x["kind"] == "over_refunded"): odd.append({"say": "More was given back than was paid.", "from": [{"what": "Orders", "n": over}]})
    if none := sum(1 for x in ex if x["kind"] == "paid_without_time"): odd.append({"say": "Paid, but without a time.", "from": [{"what": "Orders", "n": none}]})
    if mid and (y["gross"] > 3 * mid or y["gross"] * 3 < mid): odd.append({"say": f"Much {'more' if y['gross'] > mid else 'less'} came in than on a usual day.", "from": [{"what": "Yesterday", "paise": y["gross"]}, {"what": "Middle of the 7 days before", "paise": mid}]})
    out.append({"id": "odd", "say": " ".join(x["say"] for x in odd) or "Nothing looks unusual.", "from": [z for x in odd for z in x["from"]], "page": "money"})
    S = M.Subscription; plans = _n(db, S.status == "active", S.renews_at >= now, S.renews_at < now + 7 * DAY); raji = _n(db, RjiSub.status == "active", RjiSub.ends_at >= now, RjiSub.ends_at < now + 7 * DAY)
    out.append({"id": "ending", "say": f"{_many(plans + raji, 'plan')} will end or renew in the next 7 days." if plans + raji else "No plan ends in the next 7 days.", "from": [{"what": "LoopVib plans", "n": plans}, {"what": "RAJI plans", "n": raji}], "page": "subsdesk"})
    out.append(_checks(db, s, e))   # merged from the money brief (vibeloop10, 21 Dec): ledger, GST and UPI references, read only
    return {"day": day(1), "lines": out, "rule": "RAJI only reads totals. It never changes a price, gives money back or opens an account."}

@router.get("/admin/rji/morning")
def morning(a: M.User = Depends(perm("finance.read")), db: Session = Depends(get_db)):
    from .realtime import feature
    if feature(db, None, "rjiAdmin") is not True or feature(db, None, "rajiMorning") is not True: raise HTTPException(404, "The morning note is off (switch rajiMorning)")
    return note(db)


def _checks(db: Session, s: int, e: int) -> dict:
    """Ledger mismatches now, GST on yesterday's bills, UPI references waiting for a person. A part that can't be read says so."""
    frm, parts = [], []
    try:
        from .routes_recon import ledger_check; n = len(ledger_check(db)[1]); frm.append({"what": "Ledger mismatches", "n": n}); parts.append(f"{n} ledger mismatches" if n else "the ledger matches")
    except Exception: parts.append("the ledger check could not be read")
    try:
        from .gst import report; g = report(db, s, e)["totals"]; tax = g["cgst"] + g["sgst"] + g["igst"]
        frm.append({"what": "GST on yesterday's bills", "paise": tax}); parts.append(f"GST {_rs(tax)} on {_many(g['count'], 'bill')}")
    except Exception: parts.append("GST could not be read")
    w = db.scalar(select(func.count()).select_from(M.KV).where(M.KV.ns == "utr_check", M.KV.value["state"].as_string() == "waiting")) or 0
    frm.append({"what": "UPI references waiting", "n": w}); parts.append(f"{w} UPI references wait for a person" if w else "no UPI reference waits")
    return {"id": "checks", "say": "Checks: " + ", ".join(parts) + ".", "from": frm, "page": "recon"}
