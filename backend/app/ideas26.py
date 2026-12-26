"""The 21 features the owner approved on 26 Dec 2026 (canvas VRkTYsnaTniWf7VGGJoGZP), tab vibeloop4. Pure data, no imports, so config_resolver and
feature_registry can both read it. Every switch is OFF. Admin control is the existing Feature Center (on/off, per person, per state/zone/city, % rollout, holds,
rollback); RAJI 1.0 may only SUGGEST one, never switch it on.
(n, key, module, kind, needs, name, line). `needs` are switches that must be on too: the part extends them and builds no second copy."""
IDEAS = [
    (1, "askTown", "hush", "safety", [], "Ask my town", "Ask a question and people of the same town who joined answer it. No place is sent, only the town name."),
    (2, "voiceMode", "both", "normal", ["voiceSearch"], "Voice mode", "Speak to post, search, call or message. RAJI reads the screen aloud and always asks before it does something."),
    (3, "nearNow", "glow", "safety", [], "Right now nearby", "Public posts of the last hours in the person's own town, grouped by place name. Never a home, and gone after a day."),
    (4, "chatPlan", "hush", "normal", ["rji"], "Plan in one chat", "A group calls RAJI and gets one plan with route, costs and tasks. Nothing counts as agreed until everybody says yes."),
    (5, "dubTracks", "glow", "normal", ["autoDub"], "Hear it in my language", "A checked translated voice beside the original sound of a video, always labelled. The original is one tap away."),
    (6, "videoBuy", "glow", "normal", [], "Buy from the video", "Products of a video under it, and a question to the shop in Hush while it plays. Ordering stays hidden until payments are on."),
    (7, "elderCare", "both", "safety", ["elderMode"], "Medicine and home check", "Medicine reminders, I took it, and I reached home, in Elder Mode. The person picks who is told. No medical advice."),
    (8, "shieldMore", "hush", "safety", ["rji", "rjiShield"], "Scam help buttons", "A clearer scam warning with block, ask someone I trust, I know this person, and the helpline number."),
    (9, "skillPairs", "glow", "normal", ["skillSwap"], "Skill swap pairs", "Shows only people who teach what I want and want what I teach. Adults only."),
    (10, "capsulePair", "glow", "normal", ["vibeCapsule"], "Memory capsule for two", "Two friends close a memory and open it together, on its date, with both on the page."),
    (11, "crossPost", "glow", "high", [], "Post once everywhere", "A post also goes to the person's own Instagram, Facebook Page, Threads, YouTube or Telegram, chosen each time."),
    (12, "crossInbox", "hush", "high", ["crossPost"], "One inbox for all apps", "Comments and messages of the linked apps on one page. RAJI drafts, the person presses Send. Hush chats stay apart."),
    (13, "captionCheck", "glow", "normal", ["captionLangs"], "Captions in six languages", "A caption in more languages shows only after the author checked that language."),
    (14, "bestTime", "glow", "normal", [], "Best time to post", "The hours when a whole town or language is most active, as counts only. With too few people it says so."),
    (15, "shopWords", "glow", "normal", ["commentLink"], "Comment opens a chat", "A shop's own word list. A comment with one of the words opens one Hush chat with the shop's answer."),
    (16, "creditRepost", "glow", "normal", ["reposts"], "Repost with credit", "Our official accounts ask first, then repost with the author's name. The author can take the yes back at any time."),
    (17, "waTaps", "links", "normal", ["shortLinks", "linkStats"], "WhatsApp button with counts", "A person's own WhatsApp button that counts taps. Only taps are counted, never who or what was written."),
    (18, "cartHere", "map", "safety", [], "My cart is here", "A moving seller shows the street they are in while they keep it on. The seller never sees where buyers are."),
    (19, "areaCuts", "hush", "safety", [], "Is it only my house?", "Power, water or network gone: how many in the same area say so. Only numbers, never which home."),
    (20, "bloodHelp", "hush", "safety", [], "Blood help nearby", "People who joined are asked when a named checker has phoned and approved a request. Never money, and numbers stay hidden until a yes."),
    (21, "storyBook", "hush", "safety", [], "Grandparents' story book", "One question a week, the answer in their own voice, only for the family they pick, kept as a book."),
]
# Post once everywhere: one switch for each outside app, so the admin can stop one without the others.
PLATFORMS = [("crossTelegram", "Telegram"), ("crossInstagram", "Instagram"), ("crossFacebook", "Facebook Page"), ("crossThreads", "Threads"), ("crossYoutube", "YouTube")]
# Sharing a link or words out of LoopVib (owner 26 Dec): with shareApps on, people see only the apps the admin switched on, not every app of the phone.
SHARE = [("shareWhatsapp", "WhatsApp"), ("shareInstagram", "Instagram"), ("shareFacebook", "Facebook"), ("shareYoutube", "YouTube"), ("shareTelegram", "Telegram"), ("shareX", "X"),
         ("shareSms", "SMS"), ("shareMail", "e-mail"), ("shareOther", "all other apps of the phone")]
NEW_KEYS = [i[1] for i in IDEAS] + [k for k, _ in PLATFORMS] + ["shareApps"] + [k for k, _ in SHARE]
META_ROWS = {**{i[1]: (i[2], "vibeloop4", i[3], i[4]) for i in IDEAS}, **{k: ("glow", "vibeloop4", "high", ["crossPost"]) for k, _ in PLATFORMS}, "shareApps": ("both", "vibeloop2", "normal", []), **{k: ("both", "vibeloop2", "normal", ["shareApps"]) for k, _ in SHARE}}
LINES = {**{i[1]: {"name": i[5], "line": i[6]} for i in IDEAS}, **{k: {"name": f"Post to {n}", "line": f"The person may link their own {n} and send a post there too. Needs the app keys the admin enters."} for k, n in PLATFORMS},
         "shareApps": {"name": "Choose the apps for sharing", "line": "Share shows our own short list: a chat in Hush, copy, and only the apps switched on here. Off: the phone shows its own list of every app."},
         **{k: {"name": f"Share to {n}", "line": f"{n[0].upper() + n[1:]} is in the Share list. " + ("The words are copied first, because that app takes none from outside." if k in ("shareInstagram", "shareYoutube") else "The person sees the message and sends it there.")} for k, n in SHARE}}
