"""R81 (owner, 2 Dec): no other company's brand or signature feature names in what people see. Scans the user-visible source
(app, admin, web, landing, server messages) for those words in string literals. ALLOWED are places that must name a real provider
(admin integrations, meta tags, link hosts). PENDING are the known spots waiting for the owner's new names
(.coord/R81_BRAND_AUDIT_vibeloop5.md): it may only shrink; a NEW spot fails the test. Comments are ignored."""
import pathlib, re

ROOT = pathlib.Path(__file__).resolve().parents[2]
DIRS = ["mobile/src", "admin/src", "web/src", "site", "backend/app"]
EXT = {".ts", ".tsx", ".py", ".html", ".json"}
WORDS = r"Instagram|WhatsApp|Snapchat|TikTok|YouTube|Facebook|Messenger|Telegram|Spotify|Netflix|Discord|Twitter|Pinterest|LinkedIn|ShareChat|Reels"
# Signature FEATURE names (Duet, Spaces, Highlights, Remix, Streaks, Snap…) are R81 part A: they wait for the owner's new names, then join this list.
STR = re.compile(r"""(['"`])((?:(?!\1).){0,400}?\b(?:""" + WORDS + r""")\b(?:(?!\1).){0,400}?)\1""", re.I)
SKIP_FILES = {"mobile/src/lib/lexicon.ts"}     # the map FROM borrowed words TO ours
ALLOWED = {                                     # file → why a provider must be named there
    **{f"{a}/src/handy/lib/{f}": "reads the words a person pastes (a job offer, an ad) and knows a chat app in them; never shown as a feature" for a in ("mobile", "admin") for f in ("work.ts", "money.ts")},
    "backend/app/rji_shield.py": "RAJI Shield scam patterns quote the apps scammers name (e.g. 'pay on WhatsApp'); never shown as a feature",
    "admin/src/store.ts": "admin integrations list (real providers staff connect)",
    "admin/src/App.tsx": "admin integrations / keys",
    "backend/app/routes_keys.py": "provider key slots",
    "backend/app/routes_integrations.py": "provider tests",
    "backend/app/ads_outside.py": "names of the outside ad services staff may connect (the same slots as routes_keys.py); shown to staff only",
    "backend/app/link_preview.py": "reads other sites' meta tags",
    "backend/app/site_check.py": "Check my website: the marks of measuring tags on the person's own site, named so they can find them, and link kinds that are skipped",
    "backend/app/public_site.py": "twitter:* meta tags (web standard)",
    "backend/app/alert_sink.py": "webhook formats",
    "mobile/src/lib/linkSafety.ts": "lookalike-domain check: the real hosts it protects people from imitations of",
    "backend/app/web_views.py": "tells link-preview robots (by their user-agent) from people, to send them a small page; never shown",
    "backend/app/rji_zero.py": "RAJI 1.0 question patterns: words people type (matched against the question, never shown)",
    "backend/app/data/raji_care.json": "sentences about danger in the words people type (matched, never shown)", "mobile/src/lib/rajiCareList.ts": "the same list in the app (matched, never shown)",
    "backend/app/data/raji_topics.json": "the word parts RAJI's topic sorter knows from what people type (numbers only, never shown)",
    "backend/app/ads_links.py": "link kinds of an ad (owner's ads text 26 Dec, part 8): the advertiser must see which kind of page the button opens; the words come from the server only",
    "backend/app/ai_spam.py": "spam/scam DETECTION patterns (chat-link hosts like t.me / wa.me), matched against comments, never shown to people",
}
IMPORT = ("WhatsApp", "the approved chat import (features.waImport, owner 16 Dec) must say which app the file comes from")
ONLY = {                                        # file -> (the one word it may use, why); any other word there still fails
    "mobile/src/chat/screens/OldChats.tsx": IMPORT, "backend/app/raji_basics.py": IMPORT, "backend/app/user_app.py": IMPORT,
    "backend/app/i18n_packs/_app_strings.json": IMPORT, "backend/app/data/switch_lines.json": IMPORT, "backend/app/data/app_buttons.json": IMPORT,
    "backend/app/studio_smart.py": ("youtube", "a word people type to ask for a wide film (matched, never shown)"),
    "backend/app/raji_topics.py": ("reels", "a word people type when something of theirs should go away (matched, never shown)"),
    "backend/app/raji_why.py": ("reels", "a word people type to say what doesn't work (matched, never shown)"),
    "backend/app/share_page.py": ("twitter", "twitter:* meta tags (web standard)"),
}
# Owner's yes, 26 Dec: a person connects their OWN account in these apps, or shows a button to their own chat there. The app has to be named, or nobody knows which account it is.
OWN_ACCOUNT = {f: ("telegram", "instagram", "facebook", "youtube", "whatsapp") for f in ("mobile/src/ideas/Post.tsx", "mobile/src/ideas/Hooks.tsx", "admin/src/pages/OtherApps.tsx", "backend/app/post_tools.py", "backend/app/ideas26.py",
    "backend/app/cross_post.py", "backend/app/cross_more.py", "backend/app/cross_net.py", "backend/app/erase_extra.py", "backend/app/data/switch_lines.json", "backend/app/data/feature_inventory.json", "backend/app/i18n_packs/_app_strings.json")}
OWN_ACCOUNT["backend/app/cross_net.py"] += ("reels", "messenger")      # words of the other side's interface, never shown
# Owner's own words, 26 Dec 2026, about 21:10, to vibeloop2: "also  other platform based share and post also admin control based admin on off based only ..now its showing dfalult
# instagram whatsapp and youtube we need admin control base users only add this also completly ..with RAJI 1.0 also". Asked on 27 Dec whether Facebook, Telegram and X
# come into that list too, each with its own switch that starts OFF: "yes admin control on and off based". Only these apps, only where sharing and RAJI name them.
SHARE_LIST = dict.fromkeys(("mobile/src/lib/shareApps.ts", "backend/app/rji_chat.py"), ("instagram", "whatsapp", "youtube", "facebook", "telegram", "twitter"))
PENDING = {  # R81 part B, routed by vibeloop1 (vibeloop2 server message, vibeloop4 app text); remove a line when it's made generic
    "mobile/src/navigation/routes.ts",                  # vibeloop4: screenshot folder name 21-motion-reels
}


def hits() -> dict[str, list[str]]:
    out: dict[str, list[str]] = {}
    for d in DIRS:
        base = ROOT / d
        if not base.exists(): continue
        for p in base.rglob("*"):
            rel = p.relative_to(ROOT).as_posix()
            if p.suffix not in EXT or "node_modules" in rel or ".test." in rel or rel in SKIP_FILES or rel in ALLOWED: continue
            for ln in p.read_text(encoding="utf-8", errors="ignore").splitlines():
                s = ln.strip()
                if s.startswith(("//", "#", "*", "/*")): continue
                for m in STR.finditer(ln):
                    v = m.group(2)
                    if rel in OWN_ACCOUNT and {w.lower() for w in re.findall(r"\b(?:" + WORDS + r")\b", v, re.I)} <= set(OWN_ACCOUNT[rel]): continue
                    if rel in SHARE_LIST and {w.lower() for w in re.findall(r"\b(?:" + WORDS + r")\b", v, re.I)} <= set(SHARE_LIST[rel]): continue
                    if rel in ONLY and {w.lower() for w in re.findall(r"\b(?:" + WORDS + r")\b", v, re.I)} <= {ONLY[rel][0].lower()}: continue
                    if not re.search(r"\s", v) and ("://" in v or re.fullmatch(r"[\w.-]+\.[a-z]{2,}(/\S*)?", v)): continue   # a URL or host in code (link allow-lists)
                    out.setdefault(rel, []).append(m.group(2)[:80])
    return out


def test_no_new_brand_words_in_what_people_see():
    new = {f: v for f, v in hits().items() if f not in PENDING}
    assert not new, f"brand words outside the allow-list (R81): {new}"


def test_pending_list_only_shrinks():
    found = set(hits())
    stale = PENDING - found
    assert not stale, f"renamed already: remove from PENDING {sorted(stale)}"
