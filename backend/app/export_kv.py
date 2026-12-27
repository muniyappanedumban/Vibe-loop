"""What "download my data" takes from the KV store: what the person wrote or chose themselves. Every namespace erase_extra deletes with a person is in GIVEN or in LEFT
(tests/test_export_kv.py fails for a new one). Only the named fields are given; who else is in a shared item, and what they answered, never is.
The person's own download only: staff who make one for them don't get private notes or plans."""
import json, logging
from sqlalchemy import select
from sqlalchemy.orm import Session
from . import models as M
from .crypto_store import decrypt

log = logging.getLogger("vibeloop.export")
MOST, OTHERS = 1000, {"shared", "guests", "rsvp", "owner", "by"}


def _own(v):
    """Without the other people, at any depth."""
    if isinstance(v, dict): return {k: _own(x) for k, x in v.items() if k not in OTHERS}
    return [_own(x) for x in v] if isinstance(v, list) else v

def some(*fields): return lambda v: _own({k: v[k] for k in fields if k in v})
def _book(*fields): return lambda v: {**some(*fields)(v), **{k: decrypt(v[k]) for k in ("phone", "email") if v.get(k)}}      # a business's suppliers and places: phone and e-mail are kept encrypted
def each(field, *fields): return lambda v: {field: [some(*fields)(x) for x in v.get(field) or []]}

def _notes(v):
    v = some("items", "folders")(v)
    for n in v.get("items") or []:
        if n.get("private") and n.get("body"): n["body"] = decrypt(n["body"])
    return v

def _answers(v):
    from .staff_fields import exported
    return exported(v)

def _winner(v): return {**some("name", "location", "skills", "profession", "consentAt")(v), **json.loads(decrypt(v.get("private") or "") or "{}")}

# namespace -> (where the person's id is, what is given). "{u}" is the whole key, "x:{u}" a fixed start, "{u}:*" and "*:{u}" a part; "=field" is value[field].
GIVEN = {
    "shopdoor": (["{u}:*"], some("w", "at")), "orderdoor": (["{u}:*"], some("w", "how", "at")),      # where they came from to a store, and what stands on their order
    "contentPlan": (["{u}"], some("start", "weeks")),      # their 12 weeks of posts
    "shopChatMenu": (["=owner"], some("on", "greeting", "products")), "shopChatMenuSent": (["*:{u}"], some("at")),      # the menu of their store in its chats; when a store's menu came to them
    "shoppayout": (["hold:driver:{u}", "fix:driver:{u}:*", "sent:driver:{u}:*"], some("on", "ref", "n", "why", "at", "state", "backAt")),      # their delivery money: what was sent, corrected or held
    "join": (["{u}"], some("state", "why", "kind", "place", "amount", "at", "openAt")),      # the joining fee: what was asked and how the account was opened
    "resume": (["{u}"], lambda v: {"stoppedAt": {k: x[0] for k, x in v.items()}}),      # where they stopped in long videos (seconds, by Drop)
    "servicepay": (["{u}:*", "*:{u}:*"], some("title", "amount", "at")),      # the price of a booked service
    "play_token": (["=user"], some("item", "state", "until", "auto", "at")),      # plans they pay through Google Play (the payments are in their orders)
    "nogift": (["{u}"], some("at")), "creator_rewards_me": (["{u}"], some("on", "since", "level", "months", "seasons", "got")), "income_yes": (["{u}:*"], some("on", "at")),      # income: what they said yes or no to (the amounts are in their report)
    "ownpeople": (["{u}", "{u}:*", "*:{u}"], lambda v: {**some("off", "state", "at")(v), **({"notes": json.loads(decrypt(v["notes"]))} if v.get("notes") else {})}),      # what they want to see, their own notes, and the yes between two people
    "owntogether": (["*:{u}"], lambda v: {**some("app", "at", "ends")(v), **(json.loads(decrypt(v["enc"])) if v.get("enc") else {})}),      # the order they started in a chat, and their own line
    "drivertip": (["{u}:*", "*:{u}:*"], some("amount", "at")),      # thank-yous to delivery people, given or got
    "triptix": (["{u}"], some("tickets", "people")),      # My tickets: their tickets, stays, refunds and travellers
    "col_order": (["{u}"], some("ids")),      # UX lane 1: the order they put their collections in
    "handyme": (["{u}"], some("off", "fav", "ok", "num", "quiet")),      # Handy answers: what they hid, their favourites, what their friends may see, their own numbers, the kinds of notices without a sound
    "plangive": (["=from", "=to"], some("at", "until")),      # a plan they offered to somebody, or were offered
    "billauto": (["{u}"], some("off")),      # Transactions: they turned off the bills in Hush
    "family": (["{u}", "{u}:*", "*:{u}"], some("state", "rel", "share", "at")),      # my family: the yes between two people, and what I share
    "ownbills": (["{u}"], some("office", "shared")),      # My bills: which ones the office pays, and which are on a Tab in a chat
    "sfown": (["{u}"], some("items")),      # their own looks: words and drawings they kept under a name
    "studiomine": (["{u}"], some("off")),      # which parts of the studio they hid for themselves
    "brand_kit": (["{u}"], some("colours", "font", "logo", "words")),      # Studio extras: their brand kit
    "studiobrand": (["{u}"], some("name", "logo", "colours")),      # Video studio: their own logo, name and colours
    "studiostyle": (["{u}"], lambda v: {"items": [{k: x for k, x in s.items() if k != "was"} for s in v.get("items") or []]}),      # their saved styles
    "studiohist": (["=owner"], lambda v: {"rows": [{k: x.get(k) for k in ("version", "at", "body")} for x in v.get("rows") or []]}),      # earlier versions of their films
    "shoppaperask": (["{u}"], lambda v: {"asked": [{k: g.get(k) for k in ("name", "why", "until", "at")} for g in v.values()]}),      # papers the shop asked them for by name
    "shoppaper": (["{u}:*"], some("ok", "why", "at")),      # what RAJI said about a paper of their store
    "shopgiftwrap": (["{u}:*"], some("wrap", "hidePrice", "at")),      # gift wrap asked on their own orders (the note stays sealed)
    "shopguide": (["{u}"], lambda v: {"seen": sorted(k for k in v if "@" not in k)}),      # which guides of the shop they saw
    "mood_keep": (["{u}"], some("on", "at")),      # whether they keep their old Moods (the Moods themselves are in statuses)
    "elder": (["{u}"], some("on", "big", "aloud", "people")),      # Elder Mode: their choices and their four people
    "callsum": (["~people"], some("title", "at", "secs", "points")),      # the summaries of calls they said yes to
    "onetapreq": (["{u}:*"], lambda v: {**some("kind", "state", "at", "updatedAt", "price")(v), "asked": json.loads(decrypt(v.get("text") or "") or "{}")}), "onetapshop": (["{u}"], some("kinds", "town")),      # One Tap: what they asked shops for (a shop's words are the shop's), what their own shop takes
    "ownfont": (["{u}"], lambda v: {"fonts": [some("name", "at")(x) for x in v]}), "magicedit_day": (["{u}"], some("day", "n", "month", "extra")),   # Magic Edit (13 Dec): fonts they added, edits they made
    "myday_ent": (["{u}"], some("plan", "parts", "trial")), "myday_use": (["{u}:*"], lambda v: {"uses": dict(v)}),      # My Day: what they paid for and counts of use; never health data
    "bizapi_me": (["{u}"], some("off", "at")), "bizapi_report": (["*:{u}"], some("name", "reason", "at")),      # Business API: their choice, and what they reported
    "extras_prefs": (["{u}"], some("keepMine", "everyone", "showLikes", "storyComments")), "profile_order": (["{u}"], some("ids")),      # their own choices and the order of their posts (social_extras)
    "storycomment": (["=by"], some("text", "at")), "comment_slide": (["=by"], some("n")), "movingphoto": (["=by"], some("film")),      # their comments under stories; which photo a comment is about (chat_story_extras)
    "ad_about": (["{u}"], some("gender", "readLangs", "at")),      # what they told us for ads
    "vibestage": (["{u}"], lambda v: {"shows": v.get("shows") or []}),   # R167-16 their running orders
    "petcare": (["{u}:*"], some("moods")),
    "videolook": (["{u}:*"], some("name", "at")),      # look files for their own videos: the names; the numbers are the file they brought
    "jarshare": (["{u}:*", "*:{u}"], some("name", "goal", "by", "ok", "moves")),      # savings jars noted with a friend: both see the same amounts
    "petshare": (["{u}:*", "*:{u}"], some("ok", "at")),      # who helps with their pet, and whose pet they help with: only the answer and the time
    "petplan": (["{u}:*"], some("care", "weights")),      # Pet Corner: the care list and weight log they wrote for their pets      # Pet Corner: the feelings they kept for their pets (never health ticks)
    "vibestage_on": (["{u}:*"], some("title", "scenes", "since", "ended")),
    "live_ticket": (["~holders"], lambda v: {"price": v.get("price"), "holder": True}),      # L1659 the lives a person holds a ticket for (key = live id)
    "bizclaim": (["*:{u}"], some("name", "note", "state", "at", "answer")), "bizremove": (["*:{u}"], some("name", "why", "note", "state", "at", "answer")), "bizlists": (["{u}"], some("lists")),
    "sitecheck": (["{u}"], lambda v: {"websites": [{"host": h, "proved": s.get("proved"), "checked": s.get("at"), "report": s.get("report")} for h, s in (v.get("sites") or {}).items()]}),
    "liftwoman": (["{u}"], some("at")),   # when our team saw the papers of a woman who drives
    "townaskme": (["{u}"], some("on")), "townask": (["=by"], some("text", "at", "until")), "townaskr": (["=by"], some("text", "at")),      # Ask my town: their choice, questions and answers
    "carthere": (["{u}"], some("what", "place", "at", "until")), "areacut": (["{u}:*"], some("area", "at", "back")),      # their cart; the cuts they reported
    "blooddonor": (["{u}"], lambda v: {"group": decrypt(v["group"]), "lastGiven": decrypt(v["last"]) if v.get("last") else None}), "bloodyes": (["*:{u}"], some("yes", "at")),
    "bloodreq": (["=by"], lambda v: {**some("group", "units", "hospital", "when", "state", "at")(v), "phone": decrypt(v["phone"])}),
    "eldercare": (["{u}"], lambda v: {"tellLate": bool(v.get("tellLate")), "medicines": [{"name": decrypt(m["name"]), "times": m["times"]} for m in v.get("meds") or []]}), "elderhome": (["{u}"], some("at")),
    "storybook": (["{u}"], some("on", "start")), "storypage": (["{u}:*"], lambda v: {"question": v.get("q"), "text": decrypt(v["text"]) if v.get("text") else "", "audio": v.get("audio"), "at": v.get("at")}),
    "shopwords": (["{u}"], some("on", "words")), "wabutton": (["{u}"], some("text", "last4")), "lead_list": (["=owner"], some("on", "sent")), "crossLink": (["{u}:*"], some("name", "at", "biz", "rivals")),      # which other apps they linked: the name only, never a token
    "famshield": (["{u}", "{u}:*"], some("warn", "tell", "otp", "links", "state", "at")),   # their choices, and whether their trusted person said yes
    "msgplan": (["{u}:*"], some("name", "text", "at", "state", "sentAt")), "msgplan_got": (["{u}"], lambda v: {"times": [x["at"] for x in v.get("items") or []]}), "bizmute": (["{u}:*"], some("until")),      # their business's message plans; when planned messages came; whom they muted
    "winback": (["got:{u}:*", "shop:{u}"], each("items", "percent", "days", "away", "state", "at", "until", "used", "sent")),   # offers they got; their own shop's offers
    "shopvisit": (["code:{u}:*", "n:{u}:*"], some("name", "at", "by")),   # their own shop's codes and counts (no person in them)
    "staffformans": (["{u}:*"], _answers),      # their answers to questions staff added to a form (staff_fields.py), also those kept encrypted
    "bizstamp": (["*:{u}"], some("n", "used", "at", "on", "need", "reward")),   # their stamps at each shop (the key names the shop), and their own shop's card
    "bizorder": (["=owner"], some("id", "shop", "items", "total", "status", "at", "kind", "when", "note", "proofAnswer")),   # a buyer's own orders placed with a business in chat (biz_tools); owner = the buyer. The shop sees them on its business side, which is not a person's own data
    "ordervar": (["{u}:*"], some("product", "name", "hex", "at")),   # R72 the colour they chose
    "phototag": (["*:{u}"], some("status", "x", "y", "at")),   # R72 photo tags of them, without who tagged
    "hypecircle": (["{u}"], some("convId")),   # L731 Hype Circle: the group they chose (not the share times)
    "creator_team": (["{u}:*", "*:{u}"], some("role", "status", "at", "can")),   # L1557 creator team roles
    "rate_card": (["{u}"], some("on", "items", "terms")), "peer_me": (["{u}"], some("on")), "brandquote": (["{u}:*", "*:{u}"], some("brand", "lines", "due", "usage", "terms", "state", "at", "until", "agreedAt", "agreedText")),
    "script": (["{u}:*"], some("title", "text", "version", "at")),   # L1257 their own scripts
    "postpath": (["=by"], some("items")), "hoodsponsor": (["=owner"], some("words", "url", "days", "state", "why", "at", "until", "closed")),      # choices under their posts; Hoods their business asked to sponsor
    "dropseries": (["{u}:*"], some("title", "postIds", "at")),   # L850 series
    "bridge_in": (["{u}"], lambda v: {"askedOnto": sorted(v)}),   # item 30 Creator Bridge: the Drops they are asked onto
    "stickerown": (["{u}:*"], some("orderId", "at")),   # L199 sticker packs owned
    "forge": (["*:{u}"], some("status", "at")), "forge_off": (["{u}"], some("off")),   # R167-06 VibeForge
    "calmtime": (["{u}"], some("until")), "duofeed": (["{u}:*", "*:{u}"], some("on", "at")),      # quiet time from strangers; that they share a video feed (not with whom)
    "shareGroups": (["{u}"], each("items", "name")),   # the names of their saved groups, not who is in them
    "read_hours": (["{u}"], some("h")), "filterhide": (["{u}"], some("ids")), "vibeid": (["{u}"], some("show")), "vibeflow": (["{u}"], some("done", "at")), "echochain": (["*:{u}"], _own), "echoparent": (["=by"], some("parent")), "capsule_drop": (["*:{u}"], _own), "capsule_drop_of": (["{u}:*"], some("post")), "capsule_place": (["{u}:*"], some("placeId", "name", "opened")),
    "moneynext": (["goals:{u}", "limit:{u}", "freeze:{u}", "upiapp:{u}"], some("items", "day", "week", "on", "app", "at")),      # their goals, spending limit, freeze and UPI app
    "rji": (["settings:{u}", "memory:{u}", "reminders:{u}", "sites:{u}", "topiclines:{u}", "plans:{u}"], _own),   # R192 RAJI: their own switches, memory and reminders (conversations: GET /rji/export)
    "questci": (["{u}:*"], some("name", "at")),   # R167.11 the places one checked in at
    "questrun": (["{u}:*"], some("qid", "started", "done")),   # R167.11 the missions one started
    "hushbiz": (["{u}"], some("name", "category", "about", "hours", "settings")),
    "hushbiz_send": (["=owner"], some("text", "at")),
    "plink": (["=by"], some("until", "max", "n", "off")),      # L744: their private share links (never the token: only its hash is kept)
    "invite_of": (["{u}"], some("code", "joined", "at", "real")), "invite_gift": (["{u}"], some("at", "show")), "friend_ask": (["{u}:*"], some("text", "at")),      # L281: their own code and the count
    "invited_by": (["{u}"], some("at")),      # that they said an invite brought them (not whose)   # their offers still going out (the customers left out)
    "voice_intro": (["{u}"], some("url", "sec", "at")), "voice_caption": (["=by"], some("url", "sec", "at")),   # vl4tab-ai: one's own voice clips (the post id is the key)
    "moodsong": (["=owner"], some("sound", "at")),   # R171 the song on their Mood
    "story3d": (["=owner"], some("story", "url", "kind", "at")), "story3d_me": (["{u}"], some("show", "move", "sound")),      # their 3D stories; guests' answers are the guests' own words, shown on the page
    "shopbanners": (["{u}"], some("news", "follow", "picked", "moving", "video", "hidden")),      # which banners of the shop they want
    "shoppartnerme": (["{u}"], some("show", "pick", "hidden", "kinds")),      # which other brands they want to see
    "msgkey": (["{u}"], some("code", "at")), "autorenew": (["=owner"], some("most", "at")), "postalert": (["*:{u}"], some("kinds", "when", "since")), "friendpic": (["=by"], some("url", "at", "state")),      # their key for first messages, whose posts they follow closely, photos they added to friends' posts
    "licence_deal": (["=author", "=buyer"], some("post", "use", "pricePaise", "note", "days", "state", "askedAt", "yesAt", "paidAt", "until", "overAt")),      # permissions to use a post: asked and agreed
    "makeroles": (["{u}"], some("roles", "areas")),      # staff: their part in Make and send
    "trialvid": (["=owner"], some("at", "until", "end", "how")),      # their trial videos
    "board": (["=by"], some("at")), "boardmark": (["=by"], some("at")),      # boards they opened and drew on: when only, the drawing is sealed and never readable here
    "modrules_read": (["{u}:*"], some("v", "at")), "modrules_me": (["{u}"], some("off")),      # which rules they read, sections they switched off
    "fanname": (["{u}:*"], some("at")),      # to whom they may be named as a follower
    "walkhome": (["{u}:*"], some("start", "until", "end", "how", "lat", "lng", "at", "goal")),      # walks home of the last day
    "myplaces": (["{u}"], lambda v: {"places": __import__("app.my_places", fromlist=["opened"]).opened(v)}),      # Home, Work and others
    "liveloc": (["{u}:*"], lambda v: {**some("until", "end", "lat", "lng", "at")(v), **({"openedAt": sorted(v["seen"].values())} if v.get("seen") else {})}),      # live location shares of the last day
    "notes": (["{u}"], _notes), "planner": (["{u}"], some("events", "tasks", "timers", "templates", "goal")),
    "flashcards": (["{u}"], each("cards", "front", "back", "subject", "box", "due", "at")), "study_reminder": (["{u}"], some("hour")), "hood_saved": (["{u}"], some("ids")),
    "pro_profile": (["{u}"], some("headline", "about", "skills", "experience", "education", "portfolio", "location", "workModes", "openToWork", "jobApplicationsOptIn", "visibility")),
    "brief_invites": (["{u}"], some("on")), "ad_picture_drafts": (["{u}"], some("items")), "ad_unmarked": (["{u}"], some("ids")), "maker_pack": (["{u}"], some("clean")), "clean_person": (["{u}"], some("rule")), "comment_rules": (["{u}"], some("mentionsFrom", "slowSec", "tagsFrom")), "enq_open": (["{u}"], some("on", "note")), "trust_profession": (["{u}"], some("id")), "learnRouteSaved": (["{u}"], _own), "learnRoutePlan": (["{u}"], _own), "entSsoLink": (["{u}"], some("at")), "access_pref": (["{u}"], _own),
    "vdub": (["=by"], some("lang", "status", "lines", "at")),   # R49/R125 dubbing: their speech as text and its translation (the .m4a is in their media)
    "flamefreeze": (["{u}:*"], some("at")), "choir": (["*:{u}"], some("sec", "at")), "choirhide": (["*:{u}"], some("ids")), "moment": (["{u}:*"], some("at", "late")), "lantern": (["*:{u}"], some("w", "at")), "stormok": (["{u}"], some("at")), "famphoto": (["{u}"], some("words", "at")), "deckin": (["{u}"], some("at")), "deck": (["{u}:*"], some("hi", "at")), "ghist": (["{u}"], some("g", "last")), "profile_layout": (["{u}"], some("layout")), "worth_ask": (["*:{u}"], some("yes", "at")), "contact_note": (["{u}:*"], some("nick", "note", "color", "at")), "loop_rules": (["=owner"], some("note", "anonymous", "textRequired", "at")), "ext_layout": (["{u}"], _own),
    "r78prof": (["{u}"], _winner), "passkeys": (["{u}"], each("keys", "name", "at")), "usage_split": (["{u}:*"], _own),
    "intapp": (["{u}:*"], lambda v: {**some("status", "at", "consentAt", "profile")(v), **each("history", "status", "at")(v)}),
    "localtalent": (["*:{u}"], some("at")), "hoodrsvp": (["*:{u}"], some("a")), "helpVotes": (["*:{u}"], some("helpful")), "loopx": (["note:*:{u}"], some("text", "at")),
    "ctool": (["research:{u}", "outlines:{u}", "series:{u}", "cal:{u}", "note:{u}:*", "memory:{u}"], _own),
    "assistantConv": (["=user"], some("module", "lang", "at", "messages")), "enq": (["=from"], some("brand", "email", "budget", "message", "status", "at")),
    "org_enquiry": (["=from"], some("subject", "message", "topic", "shareContact", "status", "at")), "biz_page": (["=owner"], some("on", "about")), "biz_web": (["=owner"], some("draft", "live", "state", "reason")), "biz_word": (["=owner"], some("org")), "biz_visits": (["=owner"], some("n")),
    "bizsupply": (["=owner"], _book("name", "person", "gstin", "brings", "note")), "bizplace": (["=owner"], _book("kind", "name", "address", "pin", "person", "open", "note", "stock")), "bizcoming": (["*:{u}"], some("at")),
    "bizrev_reply": (["=owner"], some("text", "at")), "biznum": (["=owner"], some("day", "visit", "call", "directions", "message")), "glowbiz": (["=owner"], lambda v: {k: x for k, x in v.items() if k != "owner"}), "glowbiz_comm": (["=owner"], some("town")), "biz_prof": (["=owner"], some("handle", "about", "live", "hours", "logo", "cover", "showPhone", "showAddress", "at")), "biz_update": (["=by"], some("kind", "text", "validUntil", "link", "at")),
    "b15_settled": (["=by"], some("at", "conv")),   # R72: "Settled" marks this person put on shared payee cards
    "groupNick": (["=uid"], some("n", "at")), "groupBoostOf": (["=uid"], some("cid")), "groupBot": (["=owner"], some("name", "at")),      # R164: own nickname per group, the group one boosts, own bots (never the token's HMAC)
    "acct_mode": (["{u}"], some("mode", "platform", "context", "notifications", "changedAt")), "ent": (["{u}"], lambda v: {k: some("until")(x) for k, x in v.items() if isinstance(x, dict)}),
    "hoodrules": (["*:{u}"], some("at")), "hoodmay": (["*:{u}"], some("post", "invite")), "r78winner": (["{u}:*"], some("competition", "game", "rank", "at")), "r78grant": (["{u}:*"], some("type", "name", "amount", "status", "at")),
    "intcert": (["=uid"], some("pid", "at")), "learndone": (["{u}"], some("slugs", "certs")),      # guides they finished and the certificates (learn_done.py)
    "special": (["{u}:*"], some("no", "levelName", "kind", "state", "start", "end", "paidUntil", "brands", "goal", "terms", "yesAt", "words", "note")), "specialme": (["{u}"], some("hide")), "learncert": (["{u}:*"], some("course", "status", "at", "no", "givenAt", "note")), "feedlog": (["{u}:*"], lambda v: {"shownAt": v.get("at"), "signals": v.get("f")}),      # a small sample of shown posts, kept 7 days
    "ownplanme": (["=by"], some("food", "paid")),      # the food they voted for and "I paid" on a chat's event plan
    "townboardc": (["=by"], some("town", "text", "at")),
    "chanthreadc": (["=by"], some("channel", "text", "at")),   # part 14: their comments under channel posts   # L1025: their comments on Hood boards
    "townspark": (["=by"], some("town", "q", "text", "meet", "at")),      # Community Spark: the answers they gave
    "townpoll": (["=by"], lambda v: {**some("town", "q", "at", "closesAt")(v), "options": [o.get("text") for o in v.get("options") or []]}),   # L1330: the polls they started (not who voted)
    "matchside": (["=by"], some("side", "at")), "matchmsg": (["=by"], some("text", "side", "at")),   # L998: their Match Vibes sides and messages
    "inst_member": (["=by"], some("role", "department", "state", "at")),      # which institution lists them
    "campus_proof": (["=by"], some("college", "domain", "at")),   # L997: which college e-mail domain they proved
    "driverday": (["{u}:*"], some("ms", "costs", "income", "paise", "gave")), "driverhelp": (["{u}:*"], some("kind", "note", "at")), "shoplivetell": (["{u}"], some("at")), "helpset": (["{u}"], some("nearOk", "who")), "helpcall": (["{u}:*"], some("kind", "from", "until", "end")), "shopparcel": (["{u}:*"], some("state", "at", "name", "size", "grams", "fragile", "price", "steps")),     # a driver's hours, costs and calls for help
    "identity": (["{u}"], some("creator", "active")),     # their creator profile (multi_identity)
    "towncover": (["=by"], some("url", "at")), "townmedia": (["=by"], some("town", "url", "kind", "caption", "at")),   # L120: a Hood cover they set, what they shared into Hood media tabs
    "townfile": (["=by"], some("town", "url", "name", "size", "mime", "at")),   # L1246: files they shared into Hood libraries
    "shopbidin": (["*:{u}"], some("most", "at")), "shopbidno": (["{u}"], some("at")),      # live bids: the most they would pay, and wins they did not order
    "shoptrial": (["=by"], some("number", "state", "way", "lines", "total", "note", "at", "steps")),      # test orders they made at a store that was being tested (no order, no money)
    "idea": (["=by"], some("title", "body", "app", "status", "note", "at")), "gifs": (["=owner"], some("url", "tags", "at")), "transfer": (["=owner"], lambda v: {**some("name", "at", "cancelled")(v), **each("files", "path", "size")(v)}),
}
# Not given, and why.
from . import engines26 as _E26
GIVEN |= {k: (p, some(*f)) for k, (p, f) in _E26.GIVEN.items()}      # the engines of 26 Dec
from .avatar_keys import GIVEN as _MA
GIVEN |= {k: (p, some(*f)) for k, (p, f) in _MA.items()}      # their own avatar
from .avatar_use_keys import GIVEN as _MU
GIVEN |= {k: (p, some(*f)) for k, (p, f) in _MU.items()}
BY_THEIR_POST = {"licence_price": some("pricePaise", "note", "days", "at"), "nammaVoice": some("lang", "durationSec")}     # L992: the Namma Voice language of their own audio Drops (key <post id>)

LEFT = {
    "what our staff noted on a request in a work queue: priority, who has it, when it is due (work of the company; it goes with the account)": "work_meta",
    "the code Google Play knows them by, and which plan belongs to which Google purchase (the plan is in the download)": "play_acct play_sub",
    "how often they did something today (Ask my town, cuts, blood help, posts to other apps) and how many notices wait for their evening list": "townaskday areacutday bloodday bloodtold crossday buzzwait",
    "marks that point at other people's words or carts, and the ticks behind the medicine list": "townaskh cartfollow shopwordsent eldertook",
    "their saved ways to pay (the app shows them), which of their posts friends may add photos to, when their next summary of posts goes out, the list behind it, who used their key, and who is hidden from their stories (ids of other people)": "savedpay friendpic_on postalert_due postalert_me msgkey_try storyhide",
    "ids of their photo stickers (the files are in their media) and how often they tried a secret code in the last hour": "photostick codetry",
    "the open link of a 3D invitation (its story is in the download), what guests answered and what guests reported (other people's words)": "story3d_card story3d_reply story3d_report",
    "a marker that an old Mood is kept (the Mood itself is in the download)": "mood_kept",
    "which quotations a brand got (the quotations are in the download)": "brandquote_in",
    "a code for each paper file they sent (the file can't be read out of it) and the name a staff member signs paper decisions with": "trust_file reviewer_name",
    "a prepared UPI app link of an order (the order and its bill are in the download)": "upi_intent",
    "how many gift cards they sent today (the cards are in the download)": "shop_gift_sent",
    "when their waiting cart was last reminded": "shop_cart_remind",
    "the words of each verification amount (company text, not about a person)": "verify_text",
    "which keys of the platform a staff member looks after (work of the company, shown in admin)": "keyperson",
    "an order that rings on their phones now (gone within 15 minutes)": "ring",
    "how often a helper called off a visit, for the people who check (the visits themselves are in the bookings)": "homeoff",
    "a marker that a driver was told a paper ends": "driverpaper",
    "when the shop last told them that it is busy or ready again near them (times of one day)": "shoplivetold",
    "a reminder to call back and who asked to be told when they are free (gone within a day)": "callpart",
    "Magic Edit: a font file they added (its name is in their fonts; the file is the one they uploaded) and a limit staff set for them": "ownfont_file magicedit_person",
    "chat history on its way to their new phone, locked with a code we never get; deleted on arrival or after 15 minutes": "chatmove",
    "items in transit between the person's own devices, deleted on delivery or after 10 minutes (owner 12 Dec (e))": "handoff",
    "R72: a marker that a notice was sent; the seller's product colours (in the store listing already); L1567 a marker that a Flame reminder was sent": "phototold prodvar flamewarn",
    "L1514 sealed sender: a hash of their access key and sealed envelopes waiting for them (only they can open these, on their phone)": "ssaccess ssbox ssshare",
    "R187 s21: which Blink a repost points at (the repost Blink itself is exported with their Blinks; the original is someone else's)": "blinkrepost",
    "which comment a video of theirs answers, or whose comment it was (the comment itself is in the download of whoever wrote it)": "answer_post",
    "codes, proofs and locks: giving them would weaken the account": "invite_code pwreset campus_code campus_email matchban matchreacted totpUsed email_change email_own late_proof recovered recovery_cooldown signup_from trust_subject short_id_reissue vibeid_link vibeid_link_of phone_key phone_ticket friendcode_of friendcode vibelink_of vibelink hushbiz_day e2eesign e2eevouch e2eeroot",
    "a game question waiting for its answer (seconds; gone once answered)": "gameRounds",
    "Learn Route categories and listings: staff content; who added one is a one-way tag, never a person": "learnRoute",
    "a business's campaign QR codes and their scans per day (no person)": "adqr adqr_n",
    "the shop's money papers, kept under an order or a plan, never under a person: the bill without the buyer's name and address, what went back, what a plan cost, bill numbers, banner days used, our monthly invoice to a store (orders, plans and wallet lines are in the download)": "shop_bill shop_back shop_paid shop_bill_no shop_told shop_benefit shop_fee_bill shop_fee_run",
    "a keyed hash that holds one shop visit a day, deleted the day after (can't be read back to a person)": "shopvisit_d",
    "staff's experiment log: findings, never a person": "expLog",
    "a business's own reminder date on an answer it received (the answer is the business's, not the person's download)": "leadFollow",
    "a business's own tags and tasks on an answer it received": "leadmore",
    "in the download already, from elsewhere": "guardian worth_post worth_review phone_also phone_also_of biz_handle",
    "what others wrote or shared, or work between two people": "bizinbox hushbiz_ok groupHeld groupBoost notes_in planner_in col_shared cheer leadinv org_invite gmatchq gmatched sa_raise sa_told",
    "kept by the service to do its work (counters, timers, waiting pushes, job states)": "access_uses access_caps convMembers group_notice app_feedback_last app_feedback_any post_failed backup_reminder notif_digest quiet_held shield_dismiss thumbs thumbs_busy wmcopy editcopy cutroom studiofx studiodoc studiolook lifereel trust_views contact_find idea_vote",
    "staff decisions and records": "copyrightFlag taken_down taken_rows biz_taken signupReview audienceReview access_groups acadone themereport frankproof mood_held suspend_until device_block",
    "its keys are other people's accounts (who was suggested to them)": "suggestlog",
    **_E26.LEFT,
}


def _where(p: str, uid: str):
    k = M.KV.key
    if p[0] == "=": return M.KV.value[p[1:]].as_string() == uid
    if p[0] == "~":      # the person is one of a list field (e.g. a live's ticket holders)
        from sqlalchemy import cast
        from sqlalchemy.dialects.postgresql import JSONB
        return cast(M.KV.value, JSONB).contains({p[1:]: [uid]})
    head, star, tail = p.replace("{u}", uid).partition("*")
    if not star: return k == head
    w = k.startswith(head, autoescape=True) if head else k.endswith(tail, autoescape=True)
    return w & k.endswith(tail, autoescape=True) if head and tail else w

def export(db: Session, uid: str) -> tuple[dict, list]:
    """(records by namespace, what is missing). One that can't be read is named, and the rest still comes."""
    out: dict = {}; missing: list = []
    for ns, (places, give) in GIVEN.items():
        sp = db.begin_nested()
        try:
            rows = [r for p in places for r in db.execute(select(M.KV.key, M.KV.value).where(M.KV.ns == ns, _where(p, uid)).order_by(M.KV.key).limit(MOST + 1)).all()]
            got = [{"id": r.key, **give(r.value)} for r in rows[:MOST] if isinstance(r.value, dict)]; sp.commit()
        except Exception as e: sp.rollback(); missing.append(ns); log.warning("export: %s missing (%s)", ns, type(e).__name__); continue
        if len(rows) > MOST: missing.append(f"{ns}: first {MOST} only")
        if got: out[ns] = got
    for ns, give in BY_THEIR_POST.items():      # keyed by a post id: the person's own posts
        sp = db.begin_nested()
        try:
            ids = select(M.Post.id).where(M.Post.author_id == uid)
            rows = db.execute(select(M.KV.key, M.KV.value).where(M.KV.ns == ns, M.KV.key.in_(ids)).order_by(M.KV.key).limit(MOST + 1)).all()
            got = [{"id": r.key, **give(r.value)} for r in rows[:MOST] if isinstance(r.value, dict)]; sp.commit()
        except Exception as e: sp.rollback(); missing.append(ns); log.warning("export: %s missing (%s)", ns, type(e).__name__); continue
        if len(rows) > MOST: missing.append(f"{ns}: first {MOST} only")
        if got: out[ns] = got
    return out, missing
