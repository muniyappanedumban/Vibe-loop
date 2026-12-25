"""Owner 26 Dec, LoopVib Chat effects engine (chat_moods): mood emoji, ONE list of 37 send effects, magic words and chat mood. All OFF, each effect
too; an effect is refused out loud (EFFECT_NOT_PERMITTED), never dropped; one effect message per 3 s; tokens are stored as written; the admin page
saves through the layers, audited."""
from app import chat_moods as CM, models as M
from app.config_resolver import BASE
from app.db import SessionLocal
from app.feature_registry import META
from app.ratelimit import limiter
from tests.test_v6 import u


def _on(monkeypatch, *keys):
    from app import config
    monkeypatch.setattr(config, "CONFIG_CACHE_TTL_SEC", 0)
    for k in ("emojiKeyboard", *keys): monkeypatch.setitem(BASE["features"], k, True)


def _send(client, h, **b): return client.post("/conv/cv_u1/messages", headers=h, json={"text": "hello", **b})


def test_off_by_default_and_the_counts():
    assert all(BASE["features"][k] is False for k in CM.SWITCHES) and all(META[k][3] == (["chatSendFx"] if k == "chatMagicWords" else ["emojiKeyboard"]) for k in CM.SWITCHES)
    assert len(CM.EFFECTS) == len(set(CM.EFFECTS)) == 37 and set(CM.HIDE) < set(CM.EFFECTS) and "glow" not in CM.EFFECTS and "hush" not in CM.EFFECTS
    assert CM.DEFAULT["effectsOn"] == [] and CM.DEFAULT["magic"] and not any(r["on"] for r in CM.DEFAULT["magic"])      # every effect and every sample OFF
    assert CM.clean_magic([{"phrase": " Happy  birthday ", "fx": "pop", "on": True}, {"phrase": "x", "fx": "foggy"}, {"phrase": "", "fx": "pop"}, "bad"]) == [{"phrase": "Happy birthday", "lang": "any", "fx": "pop", "on": True}]
    assert CM.MOOD_COUNT == 5376 == 24 * 16 * 14 and CM.ICON_COUNT == 7616 == 34 * 16 * 14
    assert len({f"{m}-{s}-{p}" for m in CM.MOODS for s in CM.SHADES for p in CM.PATTERNS}) == 5376 and len(CM.MOOD_LABELS) == len(CM.MOODS)
    assert CM.clean_gates(BASE["chatMoodSet"]) == CM.DEFAULT and CM.live_count(CM.DEFAULT) == 5376 and sum(CM.STD_GROUPS.values()) == 1906
    assert CM.clean_gates({"moodsOff": ["joy", "nope"], "iconStyle": "x", "sides": {"web": False}}) == {**CM.DEFAULT, "moodsOff": ["joy"], "sides": {"hush": True, "glow": True, "web": False}}
    assert CM.plain("So :angry-tangerine-zigzag: then :calm-mint-waves: :i_reply-ocean-waves: :joy-nope-dots:") == "So Fuming then Calm Reply :joy-nope-dots:"
    assert CM.read_token(":joy-mango-dots:") and not CM.read_token(":joy-mango-dots: ") and not CM.read_token(":i_joy-mango-dots:")


def test_effects_are_checked_on_the_server(client, riya, monkeypatch):
    limiter.reset()
    r = _send(client, riya, effect="ember")
    assert r.status_code == 403 and r.json()["detail"]["code"] == "EFFECT_NOT_PERMITTED"            # switch off: refused, not dropped
    _on(monkeypatch, "chatSendFx")
    r = _send(client, riya, effect="sparkle"); assert r.status_code == 400 and r.json()["detail"]["code"] == "EFFECT_NOT_PERMITTED"   # unknown
    r = _send(client, riya, effect="glow"); assert r.status_code == 400                                                            # the old name is not an id
    r = _send(client, riya, effect="ember"); assert r.status_code == 403 and r.json()["detail"]["code"] == "EFFECT_NOT_PERMITTED"    # each effect is OFF until switched on
    monkeypatch.setitem(BASE["chatMoodSet"], "effectsOn", ["ember", "pop", "scratch_ticket", "ripple"])
    r = _send(client, riya, effect="ember", kind="poll", poll={"q": "x", "options": ["a", "b"]}); assert r.status_code == 400   # written messages only
    r = _send(client, riya, effect="slam"); assert r.status_code == 403 and r.json()["detail"]["code"] == "EFFECT_NOT_PERMITTED"     # the admin's gate
    monkeypatch.setitem(BASE["chatMoodSet"], "sides", {"hush": False, "glow": True, "web": True})
    r = _send(client, riya, effect="ember"); assert r.status_code == 403                                                           # this side is off
    monkeypatch.setitem(BASE["chatMoodSet"], "sides", {"hush": True, "glow": True, "web": True})
    me = client.get("/me", headers=riya).json()["id"]
    from app import config_resolver as R
    from app.cache import cache
    with SessionLocal() as db: db.merge(M.KV(ns=R.USER_NS, key=me, value={"features": {"chatSendFx": False}})); db.commit()      # a person's own layer
    cache.clear()
    r = _send(client, riya, effect="ember"); assert r.status_code == 403 and r.json()["detail"]["code"] == "EFFECT_NOT_PERMITTED"    # off for this one person
    with SessionLocal() as db: db.delete(db.get(M.KV, (R.USER_NS, me))); db.commit()
    cache.clear()
    r = _send(client, riya, effect="scratch_ticket", text="ship it :party-bubblegum-confetti:"); assert r.status_code == 200, r.text      # the longest id fits
    assert r.json()["effect"] == "scratch_ticket" and r.json()["text"] == "ship it :party-bubblegum-confetti:"
    r = _send(client, riya, effect="pop"); assert r.status_code == 429 and r.json()["detail"]["code"] == "EFFECT_TOO_FAST"          # one per 3 s
    assert _send(client, riya).status_code == 200                                                                                    # a plain message is not held
    got = next(m for m in client.get("/conv/cv_u1/messages", headers=u(client, "u1")).json() if m["text"] == "ship it :party-bubblegum-confetti:")
    assert got["effect"] == "scratch_ticket"                                                                                         # the other side sees it
    plain = next(m for m in client.get("/conv/cv_u1/messages", headers=riya).json() if m["text"] == "hello")
    assert "effect" not in plain                                                                                                     # nothing new on a message without one


def test_tokens_are_kept_as_written_and_notices_read_names(client, riya):
    text = "Morning :joy-tangerine-stripes: ready? :i_reply-ocean-waves: :joy-nope-dots:"
    r = _send(client, riya, text=text); assert r.status_code == 200 and r.json()["text"] == text      # switch off too: it is only text
    assert any(m["text"] == text for m in client.get("/conv/cv_u1/messages", headers=u(client, "u1")).json())
    from app.routes_chat import notice_words
    assert notice_words(text) == "Morning Sunny ready? Reply :joy-nope-dots:"


def test_mood_reactions(client, riya, monkeypatch):
    mid = _send(client, riya).json()["id"]; a1 = u(client, "u1")
    assert client.post(f"/messages/{mid}/react", headers=a1, json={"moji": 3, "tok": ":love-rose-stars:"}).status_code == 403   # off
    _on(monkeypatch, "chatMoodSet")
    assert client.post(f"/messages/{mid}/react", headers=a1, json={"moji": 3, "tok": ":love-nope-stars:"}).status_code == 400
    r = client.post(f"/messages/{mid}/react", headers=a1, json={"moji": 3, "tok": ":love-rose-stars:"}); assert r.status_code == 200
    assert r.json()["reactions"] == [{"moji": 3, "tok": ":love-rose-stars:", "by": "me"}]
    r = client.post(f"/messages/{mid}/react", headers=a1, json={"moji": 3, "tok": ":love-rose-stars:"})
    assert r.json()["reactions"] == []                                                                                       # the same one again takes it off
    client.post(f"/messages/{mid}/react", headers=a1, json={"moji": 3, "tok": ":love-rose-stars:"})
    r = client.post(f"/messages/{mid}/react", headers=a1, json={"moji": 3}); assert r.json()["reactions"] == [{"moji": 3, "by": "me"}]   # a plain one replaces it, shape as before


def test_room_mood(client, riya, monkeypatch):
    assert client.put("/conv/cv_u1/room-mood", headers=riya, json={"mood": "calm"}).status_code == 404
    _on(monkeypatch, "chatRoomMood")
    assert client.put("/conv/cv_u1/room-mood", headers=riya, json={"mood": "nope"}).status_code == 400
    assert client.put("/conv/cv_u1/room-mood", headers=riya, json={"mood": "calm"}).json() == {"mood": "calm"}
    conv = lambda h: next(c for c in client.get("/conv", headers=h).json() if c["id"] == "cv_u1")
    assert conv(riya)["roomMood"] == "calm" and "roomMood" not in conv(u(client, "u1"))                                       # my view only
    monkeypatch.setitem(BASE["features"], "chatRoomMood", False)
    assert "roomMood" not in conv(riya)                                                                                        # off: the chat looks as today
    monkeypatch.setitem(BASE["features"], "chatRoomMood", True)
    assert client.put("/conv/cv_u1/room-mood", headers=riya, json={"mood": None}).json() == {"mood": None} and "roomMood" not in conv(riya)


def test_admin_page(client, admin, riya, monkeypatch):
    from app import config
    monkeypatch.setattr(config, "CONFIG_CACHE_TTL_SEC", 0)
    assert client.get("/admin/chat-moods", headers=riya).status_code == 403
    assert client.put("/admin/chat-moods", headers=riya, json={"gates": {"moodsOff": ["joy"]}}).status_code == 403
    g = client.get("/admin/chat-moods", headers=admin).json()
    assert g["counts"] == {"moods": 5376, "icons": 7616, "live": 5376, "standard": 1906} and g["switches"] == {k: False for k in CM.SWITCHES}
    assert set(g["usage"]) == set(CM.EFFECTS) and len(g["lists"]["moods"]) == 24
    assert client.put("/admin/chat-moods", headers=admin, json={"gates": {"moodsOff": ["nope"]}}).status_code == 400
    assert client.put("/admin/chat-moods", headers=admin, json={"switches": {"other": True}}).status_code == 400
    assert client.put("/admin/chat-moods", headers=admin, json={"gates": {"magic": [{"phrase": "hi", "fx": "foggy", "on": True}]}}).status_code == 400     # hidden effects never play as magic words
    assert client.put("/admin/chat-moods", headers=admin, json={"gates": {"magic": [{"phrase": "x" * 41, "fx": "pop"}]}}).status_code == 400
    r = client.put("/admin/chat-moods", headers=admin, json={"gates": {"moodsOff": ["joy", "sad"], "shadesOff": ["slate"], "effectsOn": ["slam"], "iconStyle": "room",
                                                                        "magic": [{"phrase": " Congrats ", "lang": "en", "fx": "pop", "on": True}, {"phrase": "", "fx": "pop"}]}, "switches": {"chatSendFx": True, "chatMagicWords": True}})
    assert r.status_code == 200, r.text
    assert r.json()["live"] == 22 * 15 * 14
    g = client.get("/admin/chat-moods", headers=admin).json()
    assert g["gates"]["moodsOff"] == ["joy", "sad"] and g["gates"]["iconStyle"] == "room" and g["switches"]["chatSendFx"] is True and g["counts"]["live"] == 4620
    with SessionLocal() as db:
        rows = db.query(M.Audit).filter(M.Audit.action == "chatmoods.save").all()
        assert rows and "moodsOff" in rows[-1].detail and "4620 of 5376" in rows[-1].detail
        assert db.query(M.Audit).filter(M.Audit.action == "config.layer_put").count() >= 1                                        # and the layer save's own entry
    assert g["gates"]["magic"] == [{"phrase": "Congrats", "lang": "en", "fx": "pop", "on": True}] and g["switches"]["chatMagicWords"] is True   # the empty row is dropped
    blk = client.get("/app-config", headers=riya).json()["chatMoodSet"]
    assert blk["effectsOn"] == ["slam"] and blk["magic"][0]["phrase"] == "Congrats"                                             # the app reads the block


def test_effect_use_is_counted_from_messages(client, admin, riya, monkeypatch):
    limiter.reset(); _on(monkeypatch, "chatSendFx"); monkeypatch.setitem(BASE["chatMoodSet"], "effectsOn", ["ripple"])
    before = client.get("/admin/chat-moods", headers=admin).json()["usage"]["ripple"]
    assert _send(client, riya, effect="ripple").status_code == 200
    assert client.get("/admin/chat-moods", headers=admin).json()["usage"]["ripple"] == before + 1


def test_hidden_effects_are_named_never_shown_in_the_list_and_notices(client, riya, monkeypatch):
    limiter.reset(); _on(monkeypatch, "chatSendFx"); monkeypatch.setitem(BASE["chatMoodSet"], "effectsOn", ["foggy"])
    r = _send(client, riya, effect="foggy", text="the surprise is at 7"); assert r.status_code == 200, r.text
    a1 = u(client, "u1"); me1 = client.get("/me", headers=a1).json()["id"]
    last = next(c for c in client.get("/conv", headers=a1).json() if c["id"] == "cv_u1")["last"]
    assert last["effect"] == "foggy" and last["text"] == "the surprise is at 7"      # kept like any message; the app shows "Hidden message"
    with SessionLocal() as db:
        n = db.query(M.Notice).filter(M.Notice.user_id == me1, M.Notice.kind == "message").order_by(M.Notice.at.desc()).first()
        assert n is not None and n.body == "Hidden message" and "surprise" not in n.body
    limiter.reset(); assert _send(client, riya, text="plain one").status_code == 200
    assert "effect" not in next(c for c in client.get("/conv", headers=a1).json() if c["id"] == "cv_u1")["last"]
