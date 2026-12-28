"""RAJI's answers that need no model at all: what RAJI is, how reach and ads work in plain words, and simple sums (percent, GST, + - x /).
On a server without our own free model these are what people get instead of "I don't know". Exact arithmetic only: nothing is guessed,
and a sum this cannot read for certain is left alone."""
import re
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP

ABOUT = [      # (question, answer, screen to open). Only what the app really does; no promise of reach or results.
    (re.compile(r"\b(what|who) (is|are|r) (raji|you)\b|\bwhat can (you|raji) do\b|\bhelp me\W*$", re.I),
     "I'm RAJI, your assistant in LoopVib. I can answer questions about the app, do simple sums, give emergency numbers and open the right page for you. When I don't know something, I say so.", None),
    (re.compile(r"\b(my (post|drop|reel|video|story|page|account)s?\b.{0,30}\breach|reach more|more (people|views|followers)|go viral|get (views|followers))\b", re.I),
     "Post to everyone, not only your circle. Add a clear first line, the right tags and your place, and answer the comments you get. Nobody can promise you a number of views, and I don't either.", None),
    (re.compile(r"\b(run|make|create|start|place|put|give)\b.{0,20}\b(ads?|advert\w*|campaign|promot\w+)\b|\badvertis\w+\b.{0,30}\b(shop|business|store)\b", re.I),
     "Open Ads Manager, create a campaign, choose the place and the budget, and send it for review. Our team checks every ad before it can be shown.", None),
    (re.compile(r"\bwatch\b.{0,40}\b(together|with (a |my |the )?(friends?|family|group|someone))\b|\b(watch|start|join|make)\b.{0,15}\bparty\b", re.I),
     "Open Videos, find a video and tap Party. Pick a chat, and everyone in it sees the same moment. If you don't see Party there, it isn't switched on for you yet.", None),
    (re.compile(r"\b(old|past|ended|expired|previous) moods?\b|\b(keep|save|see|find|get back)\b.{0,20}\bmy moods?\b", re.I),
     "Open Mood settings and turn on Keep my old Moods. Moods you post after that stay in your Archive when they end, and only you can open them. Moods that are already gone can't come back. If you don't see it there, it isn't switched on for you yet.", "MoodSettings"),
    (re.compile(r"\b(bring|import|move|copy|transfer|add)\b.{0,40}\bwhats ?app\b|\bwhats ?app\b.{0,30}\b(import|old chats?|history|backup)\b", re.I),
     "In your other chat app, open the chat and choose Export chat. Then in Hush open Settings, Chats, Bring a chat from another app, and pick that file. It stays on your device, read only, and the other person is not told. If you don't see it, it isn't switched on for you yet.", None),
    (re.compile(r"\binvit\w+\b.{0,40}\b(gift|reward|ring|friends?|bonus)\b|\b(gift|reward|ring)\b.{0,30}\binvit\w+", re.I),
     "Share your invite link from Invite friends. When enough friends join and really use LoopVib, you get a ring around your profile photo as a thank-you. It is never money. If you don't see the gift there, it isn't switched on for you yet.", None),
    (re.compile(r"\b(who can|who could|stop people|how do people)\b.{0,20}\b(find|finding|search(ing)?( for)?) me\b", re.I),
     "In Hush settings open Who can find me. There you choose how people may reach you. If you don't see it, it isn't switched on for you yet.", None),
    (re.compile(r"\bcatch me up\b|\bsum(?:marise|marize| up)\b.{0,30}\b(group|unread|chats?)\b|\bwhat did i miss\b", re.I),
     "Open a group with many unread messages and tap Catch me up. Your phone picks out what sounds decided, who asked you and what is still open. I can't read your chats from here. If you don't see the button, it isn't switched on for you yet.", None),
    (re.compile(r"\bfestival (planner|plans?|offers?|posts?|ads?)\b|\b(plan|post|advertis\w+|ad)\b.{0,25}\bfor (diwali|deepavali|pongal|onam|holi|eid|christmas|navratri|ugadi|the festival)\b", re.I),
     "In Ads Manager open Festival planner and choose your state. It shows checked dates and when to post before each one. You decide what is posted. If you don't see it, it isn't switched on for you yet.", "FestivalPlanner"),
    (re.compile(r"\b(make|create|design)\b.{0,20}\b(an? )?(offer|price) (poster|card|post|ad)\b|\bmake an offer\b", re.I),
     "In Ads Manager open Make an offer. Add a photo, your words and the price, and choose a poster look. It can become a post, a story or an ad draft, and nothing is spent until you approve the ad. If you don't see it, it isn't switched on for you yet.", "OfferMaker"),
    (re.compile(r"\bhow many people\b.{0,30}\b(my|an|the) ad\b|\b(reach|budget)\b.{0,20}\b(estimate|of my ad|for my ad)\b", re.I),
     "When you make an ad in Ads Manager, it shows about how many people it may reach for your budget. It is an estimate, never a promise. If you don't see it, it isn't switched on for you yet.", "Business"),
    (re.compile(r"\b(two|2) (versions|ads)\b.{0,30}\b(test|try|compare|better)\b|\b(test|try|compare)\b.{0,20}\b(two|2) (versions|ads)\b|\bwhich ad is better\b", re.I),
     "Open your campaign in Ads Manager and choose Try two versions. Both ads are shown, the results are counted side by side, and you pick which one to keep. If you don't see it, it isn't switched on for you yet.", "Business"),
    (re.compile(r"\bideas?\b.{0,30}\b(market\w*|sell\w*|my shop)\b|\bhelp\b.{0,20}\b(marketing|sell more)\b|\bmarketing\b.{0,20}\b(ideas?|help\w*)\b", re.I),
     "Open RAJI for business. There you get ideas from your own last 30 days and words for an ad. Nothing is posted or spent until you approve it. If you don't see it, it isn't switched on for you yet.", None),
]
_N = r"(?:₹|rs\.?|inr)?\s?(\d[\d,]{0,15}(?:\.\d{1,4})?)"
PERCENT = re.compile(r"(\d{1,3}(?:\.\d{1,3})?)\s?(?:%|percent|per cent)\s?(gst|tax|discount|off)?\s?(?:of|on|for|from)?\s+" + _N + r" ?(?:rupees|/-)? ?[=?.]*$", re.I)      # the number ends the question: "12% for 5 years" is no sum
SUM = re.compile(r"^(?:what(?:'s| is)|how much is|calculate|solve)?\s*" + _N + r"\s*(\+|-|−|\*|x|×|/|÷|plus|minus|times|into|divided by)\s*" + _N + r"\s*[=?. ]*$", re.I)

def _num(t: str) -> Decimal | None:
    try: return Decimal(t.replace(",", ""))
    except InvalidOperation: return None

def show(n: Decimal) -> str:
    """Indian grouping, two decimals at most, no trailing zeros."""
    n = n.quantize(Decimal("0.01"), ROUND_HALF_UP); sign = "-" if n < 0 else ""; whole, _, part = f"{abs(n):.2f}".partition(".")
    head, tail = whole[:-3], whole[-3:]
    while len(head) > 2: tail = head[-2:] + "," + tail; head = head[:-2]
    part = part.rstrip("0"); return sign + (head + "," if head else "") + tail + ("." + part if part else "")

def sums(q: str) -> str | None:
    q = " ".join(q.split())      # single spaces: the patterns never try the same run of spaces twice
    if m := PERCENT.search(q):
        p, base = _num(m[1]), _num(m[3])
        if p is None or base is None: return None
        part = base * p / 100; what = (m[2] or "").lower()
        if what in ("gst", "tax"): return f"{show(p)}% on ₹{show(base)} is ₹{show(part)}. With it, the total is ₹{show(base + part)}."
        if what in ("discount", "off"): return f"{show(p)}% off ₹{show(base)} is ₹{show(part)}. You pay ₹{show(base - part)}."
        return f"{show(p)}% of {show(base)} is {show(part)}."
    if m := SUM.match(q.strip()):
        a, b, op = _num(m[1]), _num(m[3]), m[2].lower()
        if a is None or b is None: return None
        if op in ("/", "÷", "divided by"):
            if b == 0: return "A number can't be divided by zero."
            r = a / b; about = "" if r == r.quantize(Decimal("0.01")) else "about "
            return f"That is {about}{show(r)}."
        r = a + b if op in ("+", "plus") else a - b if op in ("-", "−", "minus") else a * b
        return f"That is {show(r)}."
    return None

# The first things people ask. Asked before the cards of the single parts: "How do I post a video?" was answered with the card of a small part that has the same words.
_Q = r"^(?:hi |hey |please |raji[, ]*)*(?:how (?:do|can|could|to|should)\b(?: i| we)?|where (?:do|can) i|i (?:want|need) to|can i|help me(?: to)?)\s(?:please )?"
HOW = [(re.compile(_Q + rx + r"(?: (?:on|in|to|from|of) (?:loop ?vib|glow|the app|my (?:profile|page|account)|here))?\W*$", re.I), say, screen) for rx, say, screen in (
    (r"(?:post|share|upload|add|put(?: up)?|make)(?: a| my| an| some| new| the)* (?:post|photo|picture|image|video|reel|clip)s?", "Tap + at the bottom, choose Post or Video, pick your photo or video, write a few words and tap Share.", "Create"),
    (r"(?:post|share|upload|add|put(?: up)?|make|create)(?: a| my| an| new| the)* stor(?:y|ies)", "Tap + at the bottom, choose Story, pick a photo or video and tap Share.", "Create"),
    (r"(?:edit|change|update)(?: my| the)* (?:profile|name|display name|bio|(?:profile |dp )?(?:photo|picture)|dp)", "Open your profile and tap Edit. Change what you like and tap Save.", "EditProfile"),
    (r"(?:change|reset|set|forgot|update)(?: my| the| a)* password", "You sign in to LoopVib with a code by SMS or email, so most accounts have no password. If yours has one, you change it in Settings, Security centre.", "Settings"),
    (r"(?:sign|log) ?out", "Open Settings and go to the end of the page. Sign out is the last button.", "SettingsHub"),
    (r"(?:delete|close|remove)(?: my| the)* account", "Open Settings and tap Delete account. The page says what is deleted and when, before you decide.", "SettingsHub"),
    # The person's own switches of the mood set (vibeloop8, 28 Dec): shown in the app only while the admin's switch is on; the answer says where they are.
    (r"(?:turn off|stop|switch off|hide|disable|mute)(?: the| these| those| all)* (?:message |chat |send )?effects?(?: (?:people|others|friends) send(?: me)?| on messages| in chats?)?", "Open Hush settings, Chats, and turn off Play effects sent to me. A message with an effect then arrives as plain text on your phone. You can still send effects.", "HushChats"),
    (r"(?:turn off|stop|switch off|hide|disable)(?: the| these| those| all)* mood (?:emoji|emojis|set|tabs?)(?: in (?:chats?|the picker|messages))?", "Open Hush settings, Chats, and turn off Mood emoji. The mood tabs, big mood emoji and mood reactions go on your phone. What people send still shows as plain emoji.", "HushChats"),
)]


def how_to(q: str) -> dict | None:
    return next(({"kind": "part", "say": say, "open": screen} for rx, say, screen in HOW if rx.match(q)), None)


def basic(q: str) -> dict | None:
    if s := sums(q): return {"kind": "app", "say": s}
    for rx, say, screen in ABOUT:
        if rx.search(q): return {"kind": "app", "say": say, **({"open": screen} if screen else {})}
    return None
