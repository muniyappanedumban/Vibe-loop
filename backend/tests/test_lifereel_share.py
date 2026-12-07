"""A shared LifeReel: it lists no friends and shows no @ID but its owner's, its only Drop text is a public top Drop's as it is today, isn't there when its owner is gone, and un-sharing empties the cards it may touch and says what stays."""
import threading, time
import pytest
from fastapi import HTTPException
from sqlalchemy import event, text, update
from app import models as M, realtime as RT, routes_chat as RC, routes_lifereel as LR

O, F, X = "lr_owner", "lr_friend", "lr_other"
def world(S):
    with S() as db:
        for m in db.query(M.ChatMsg).filter(M.ChatMsg.conv_id.in_(("lr_c", "lr_d"))): db.delete(m)
        for k in db.query(M.KV).filter(M.KV.ns == "lifereel"): db.delete(k)
        for m, k in ((M.Edge, (X, "follow", O)), (M.Post, "lr_p1"), (M.Post, "lr_p2")):
            if x := db.get(m, k): db.delete(x)
        db.flush()
        for i in (O, F, X):
            if not db.get(M.User, i): db.add(M.User(id=i, handle="@" + i, name="Name " + i, email=i + "@t.test", password_hash="x"))
        db.flush()
        for i in (O, F, X): u = db.get(M.User, i); u.suspended, u.settings, u.profile = False, {}, {"who_can_message": "everyone"}
        for a, b in ((O, F), (F, O)):
            if not db.get(M.Friend, (a, b)): db.add(M.Friend(user_id=a, friend_id=b))
        for c, who in (("lr_c", [O, F]), ("lr_d", [O, X])):
            if not db.get(M.Conv, c): db.add(M.Conv(id=c, members=who, created_by=O))
        db.flush()
        for c in ("lr_c", "lr_d"): db.get(M.Conv, c).fade_sec = None; db.get(M.Conv, c).members = [O, F if c == "lr_c" else X]
        db.commit()
def run(S, who, f):
    keep = LR._on, RT.publish; LR._on = lambda *a: None; RT.publish = lambda *a, **k: None
    try:
        with S() as db:
            try: return f(db.get(M.User, who), db)
            except HTTPException as e: db.rollback(); return e.status_code
    finally: LR._on, RT.publish = keep
def share(S, audience="link", sections=("glow", "friends")): return run(S, O, lambda u, db: LR.share(LR.ShareIn(sections=list(sections), audience=audience), u, db))
def send(S, sid, conv="lr_c", who=O): return run(S, who, lambda u, db: LR.send_to_chat(sid, LR.SendIn(convId=conv, note="my note"), u, db))
def view(S, sid, who=X): return run(S, who, lambda u, db: LR.view(sid, u, db))
def unshare(S, sid, who=O): return run(S, who, lambda u, db: LR.unshare(sid, u, db))
def listed(S): return run(S, O, lambda u, db: LR.my_shares(u, db))
def change(S, model, key, **kw):
    with S() as db:
        x = db.get(model, key)
        for k, v in kw.items(): setattr(x, k, v)
        db.commit()
def drop(S, i="lr_p1", **kw):
    with S() as db: db.add(M.Post(**{**dict(id=i, author_id=O, kind="thought", text="Chai with @lr_friend today", tags=["#chai", "@lr_friend"], place="Lake Road", mood="Calm", audience="public"), **kw})); db.commit()
def given(S, sid, who=X):
    """The JSON, and what the PDF is made of: they must say the same."""
    seen, keep = [], LR.pdf
    LR.pdf = lambda data, sections: seen.append(data) or b"%PDF-"
    try: assert not isinstance(view(S, sid + ".pdf", who), int)
    finally: LR.pdf = keep
    v = view(S, sid, who); assert all(v[k] == x for k, x in seen[0].items()); return v
ALL = ("glow", "moods", "places", "friends", "bucket")
def stored(S, sid, **kw):
    with S() as db:
        k = db.get(M.KV, ("lifereel", sid))
        if kw: k.value = {**k.value, **kw}; db.commit()
        return k.value
def ref(S, mid):
    with S() as db: return db.get(M.ChatMsg, mid).ref

def a_new_one_stores_and_shows_no_friend(S):
    world(S); s = share(S); v = view(S, s["id"])
    assert v["friends"]["new"] == 1 and set(v["friends"]) == {"new", "bestFlame"}
    assert F not in str(stored(S, s["id"])) and F not in str(v)
    with S() as db: assert F in str(LR.build(db, db.get(M.User, O), "all"))      # the owner's own view keeps them

def an_older_one_shows_none_and_is_not_rewritten(S):
    world(S); s = share(S); d = stored(S, s["id"])["data"]
    old = stored(S, s["id"], data={**d, "friends": {"new": 7, "bestFlame": 2, "newest": [{"name": "Name " + F, "handle": "@" + F, "hue": 1}]}})
    for who in (X, O): assert view(S, s["id"], who)["friends"] == {"new": 7, "bestFlame": 2}
    seen, keep = [], LR.pdf
    LR.pdf = lambda data, sections: seen.append(data) or b"%PDF-"
    try: view(S, s["id"] + ".pdf")
    finally: LR.pdf = keep
    assert len(seen) == 1 and F not in str(seen) and seen[0]["friends"]["new"] == 7
    assert stored(S, s["id"]) == old and F in str(old)

def the_pdf_is_made_without_names(S):
    pytest.importorskip("reportlab"); world(S); s = share(S)
    assert view(S, s["id"] + ".pdf").body[:5] == b"%PDF-"

def an_owner_who_is_gone_is_not_shown(S):
    world(S); sids = [share(S, a)["id"] for a in ("link", "friends")]
    for kw in ({"suspended": True}, {"settings": {"deletedAt": 1}}, {"settings": {"deleteAt": 2**45}}, {"settings": {"deleteAt": "soon"}}):
        change(S, M.User, O, **{"suspended": False, "settings": {}, **kw})
        for sid in sids:
            for p in (sid, sid + ".pdf"):
                assert view(S, p, X) == 404, (kw, p)
                if "deleteAt" not in kw.get("settings", {}): assert view(S, p, F) == 404, (kw, p)      # friends keep somebody who is only leaving (the newer rule in _viewable)
    change(S, M.User, O, suspended=False, settings={"deleteAt": 2**45}); assert view(S, sids[0], O)["id"] == sids[0]      # never hidden from themselves
    change(S, M.User, O, settings={}); assert all(isinstance(view(S, sid, F), dict) for sid in sids)      # cancelled: back again

def unsharing_empties_every_card(S):
    world(S); s = share(S); a, b = send(S, s["id"])["id"], send(S, s["id"], "lr_d")["id"]
    assert [(x["conversations"], x["olderCards"], x["expired"]) for x in listed(S)] == [(["lr_c", "lr_d"], False, False)]
    assert O in str(ref(S, a)) and unshare(S, s["id"]) == {"ok": True, "emptied": 2, "stay": 0, "stayForGood": 0, "olderCards": False, "forwardedStay": True}
    for m in (a, b): assert ref(S, m) == {"type": "lifereel", "id": s["id"], "title": "Not available any more", "hue": 200, "stats": {}, "gone": True}
    with S() as db: assert db.get(M.ChatMsg, a).text == "my note"
    assert view(S, s["id"]) == 404 and listed(S) == [] and unshare(S, s["id"]) == 404

def only_its_own_cards_and_only_by_its_owner(S):
    world(S); s, t = share(S)["id"], share(S)["id"]; a, b = send(S, s)["id"], send(S, t)["id"]
    assert unshare(S, s, F) == 404 and send(S, s, who=F) == 404 and "stats" in ref(S, a) and not ref(S, a).get("gone")
    stored(S, s, cards=[{"conv": "lr_c", "message": a}, {"conv": "lr_c", "message": b}, {"message": 3}, "x", None])      # a wrong id and damaged entries
    r = unshare(S, s); assert (r["emptied"], r["stay"]) == (1, 1) and ref(S, a)["gone"] and not ref(S, b).get("gone")

def sealed_and_disappearing_ones_are_neither_read_nor_changed(S):
    for what in ("sealed", "expiring"):
        world(S); s = share(S)["id"]; a, b = send(S, s)["id"], send(S, s, "lr_d")["id"]
        if what == "sealed": change(S, M.ChatMsg, a, enc={"v": 3})
        else: change(S, M.ChatMsg, a, expires_at=2**45)
        before, read = ref(S, a), []
        def loaded(m, ctx): read.append(m.id)
        event.listen(M.ChatMsg, "load", loaded)
        try: r = unshare(S, s)
        finally: event.remove(M.ChatMsg, "load", loaded)
        assert (r["emptied"], r["stay"], r["stayForGood"]) == (1, 1, 0 if what == "expiring" else 1) and a not in read and b in read and ref(S, a) == before and ref(S, b)["gone"], what

def a_card_from_before_the_chat_fades_is_emptied(S):
    world(S); s = share(S)["id"]; a = send(S, s)["id"]; change(S, M.Conv, "lr_c", fade_sec=3600); b = send(S, s)["id"]; before = ref(S, b)
    r = unshare(S, s); assert (r["emptied"], r["stay"], r["stayForGood"]) == (1, 1, 0) and ref(S, a)["gone"] and ref(S, b) == before      # b has its own end

def a_deleted_or_faded_card_is_not_counted(S):
    world(S); s = share(S)["id"]; a, b = send(S, s)["id"], send(S, s, "lr_d")["id"]
    change(S, M.ChatMsg, a, deleted=True, ref=None); change(S, M.ChatMsg, b, expires_at=1)
    assert listed(S)[0]["conversations"] == []
    r = unshare(S, s); assert (r["emptied"], r["stay"]) == (0, 0) and ref(S, a) is None

def one_from_before_says_that_older_cards_stay(S):
    world(S); s = share(S)["id"]; old = send(S, s)["id"]
    with S() as db: k = db.get(M.KV, ("lifereel", s)); k.value = {x: y for x, y in k.value.items() if x not in ("cards", "allCards")}; db.commit()
    new = send(S, s, "lr_d")["id"]; assert listed(S)[0]["olderCards"] is True and listed(S)[0]["conversations"] == ["lr_d"]
    r = unshare(S, s); assert r["olderCards"] is True and r["emptied"] == 1 and ref(S, new)["gone"] and not ref(S, old).get("gone")

def expired_ones_take_no_place(S):
    world(S); ids = [share(S)["id"] for _ in range(20)]; assert share(S) == 409
    a = send(S, ids[0])["id"]; stored(S, ids[0], expiresAt=1); assert isinstance(share(S), dict) and share(S) == 409
    assert [x["id"] for x in listed(S) if x["expired"]] == [ids[0]] and send(S, ids[0]) == 404
    assert unshare(S, ids[0])["emptied"] == 1 and ref(S, a)["gone"]      # an expired one can still be taken back

def what_was_set_before_is_not_lost(S):
    world(S); s = share(S)["id"]
    def f(u, db): u.bio = "just set"; return LR.send_to_chat(s, LR.SendIn(convId="lr_c"), u, db)
    assert isinstance(run(S, O, f), dict)
    with S() as db: assert db.get(M.User, O).bio == "just set"

def an_erased_owner_sends_and_takes_back_nothing(S):
    world(S); s = share(S)["id"]; change(S, M.User, O, settings={"deletedAt": 1})
    assert send(S, s) == 401 and unshare(S, s) == 401 and stored(S, s)["cards"] == []

def two_hundred_sends_are_written_down(S):
    world(S); s = share(S)["id"]; stored(S, s, cards=[{"conv": "lr_c", "message": f"m{n}"} for n in range(LR.CARDS_MAX)])
    assert send(S, s) == 409 and len(stored(S, s)["cards"]) == LR.CARDS_MAX

class meanwhile:
    """Right after the lock was waited for: what somebody else did in that time (through another session, committed)."""
    def __init__(self, f, name="_hold"): self.f, self.name = f, name
    def __enter__(self):
        self.real = getattr(LR, self.name)
        def g(*a, **k):
            x = self.real(*a, **k); self.f(a[0]); a[0].flush(); return x
        setattr(LR, self.name, g)
    def __exit__(self, *a): setattr(LR, self.name, self.real)
def conv(db, **kw):
    db.execute(update(M.Conv).where(M.Conv.id == "lr_c").values(**kw).execution_options(synchronize_session=False))      # the session doesn't know of it, as with another connection

def what_changed_in_the_chat_while_it_waited_counts(S):
    world(S); s = share(S)["id"]
    with meanwhile(lambda db: conv(db, members=[F])): assert send(S, s) == 404
    assert stored(S, s)["cards"] == []
    change(S, M.Conv, "lr_c", members=[O, F])
    with meanwhile(lambda db: conv(db, fade_sec=3600)): m = send(S, s)
    assert m["expiresAt"] and stored(S, s)["cards"] == [{"conv": "lr_c", "message": m["id"]}]

def somebody_put_in_meanwhile_is_never_written_to_unheld(S):
    world(S); s = share(S)["id"]; n = []
    with meanwhile(lambda db: (n.append(1), conv(db, members=[O, F, X]))): assert send(S, s) == 409
    assert len(n) == 3 and stored(S, s)["cards"] == []

def what_stays_is_counted_at_the_end(S):
    world(S); s = share(S)["id"]; a = send(S, s)["id"]; change(S, M.ChatMsg, a, expires_at=2**45); n, real = [], LR._there
    def there(db, u, ids):
        x = real(db, u, ids); n.append(1)
        if len(n) == 1: db.execute(update(M.ChatMsg).where(M.ChatMsg.id == a).values(deleted=True).execution_options(synchronize_session=False))
        return x
    LR._there = there
    try: r = unshare(S, s)
    finally: LR._there = real
    assert (r["emptied"], r["stay"], r["stayForGood"], len(n)) == (0, 0, 0, 2)

def erased_while_it_was_made_stores_nothing(S):
    world(S); real = LR.build
    def build(db, u, period, **k):
        d = real(db, u, period, **k); db.execute(update(M.User).where(M.User.id == O).values(settings={"deletedAt": 1}).execution_options(synchronize_session=False)); return d
    LR.build = build
    try: assert share(S) == 401
    finally: LR.build = real
    with S() as db: assert not [k for k in db.query(M.KV).filter(M.KV.ns == "lifereel") if k.value["owner"] == O]

def no_words(v): return (v["glow"]["topTags"], v["places"]["top"], v["moods"]["topPostMood"], v["bucket"]["recentDone"]) == ([], [], None, [])
OLD = lambda d: {**d, "glow": {**d["glow"], "topTags": ["#oldword"]}, "places": {"count": 3, "top": ["oldword"]}, "moods": {"shared": 2, "topPostMood": "oldword"},
                 "bucket": {"total": 4, "done": 1, "doneInPeriod": 1, "recentDone": [{"text": "oldword", "at": 1}]}}

def no_id_of_anybody_gets_out(S):
    world(S); drop(S); s = share(S, sections=ALL)["id"]; v = given(S, s)
    assert v["glow"]["topDrop"]["text"] == "Chai with today" and v["you"]["handle"] == "@" + O
    assert "@" + F not in str(stored(S, s)) and "@" + F not in str(v)
    d = stored(S, s)["data"]; stored(S, s, data={**d, "glow": {**d["glow"], "topDrop": {**d["glow"]["topDrop"], "text": "@" + F}}, "creator": {"x": ["@" + F]}})
    assert F not in str(given(S, s))
    for at in ("@", "\uff20", "\ufe6b", "@\u200b", "@\u2060"): assert LR._no_at({"a": [{"b": f"Trek with {at}{F} now"}, 3, None]}) == {"a": [{"b": "Trek with now"}, 3, None]}, ascii(at)
    assert LR._no_at("@lr_\u200bfriend x") == "x" and LR._no_at("\U0001f468\u200d\U0001f469 @x ok") == "\U0001f468\u200d\U0001f469 ok" and LR._no_at("two  spaces") == "two  spaces"

def no_word_that_cannot_be_asked_about(S):
    from app.addons.routes_addons_b11 import B11BucketItem as B
    for kw in (None, {"hidden": True}, {"audience": "circle"}):
        world(S); drop(S)
        with S() as db:
            for x in db.query(B).filter(B.user_id == O): db.delete(x)
            db.add(B(user_id=O, text="Secret goal", done_at=M.now_ms())); db.commit()
        s = share(S, sections=ALL)["id"]
        for w in ("Lake Road", "#chai", "Calm", "Secret goal"): assert w not in str(stored(S, s)["data"])
        if kw: change(S, M.Post, "lr_p1", **kw)
        with S() as db:
            if not kw: db.delete(db.get(M.Post, "lr_p1"))
            g = db.query(B).filter(B.user_id == O).one()
            if kw: g.done_at = None
            else: db.delete(g)
            db.commit()
        for who in (X, O): v = given(S, s, who); assert no_words(v) and v["places"]["count"] == 1 and v["bucket"]["done"] == 1 and v["glow"]["topDrop"] is None
    world(S); drop(S)
    with S() as db: own = LR.build(db, db.get(M.User, O), "all"); assert (own["glow"]["topTags"], own["places"]["top"], own["moods"]["topPostMood"]) == (["#chai", "@lr_friend"], ["Lake Road"], "Calm")

def words_only_from_public_drops(S):
    for a in ("circle", "quiet"):
        world(S); drop(S, audience=a, text="Secret words", tags=["#secret"], place="Secret place", mood="Secretmood"); s = share(S, sections=ALL)["id"]
        assert "ecret" not in str(stored(S, s)) and "ecret" not in str(given(S, s)) and given(S, s)["glow"]["drops"] == 1
        with S() as db: assert "Secret words" in str(LR.build(db, db.get(M.User, O), "all"))      # the owner's own view keeps everything

def the_top_drop_is_asked_again(S):
    world(S); drop(S); s = share(S, sections=ALL)["id"]
    change(S, M.Post, "lr_p1", text="Edited words"); assert given(S, s)["glow"]["topDrop"]["text"] == "Edited words"
    for kw in ({"audience": "circle"}, {"hidden": True}, {"publish_at": 2**45}, {"author_id": X}):
        change(S, M.Post, "lr_p1", **kw)
        for who in (X, O): assert given(S, s, who)["glow"]["topDrop"] is None, (kw, who)
        change(S, M.Post, "lr_p1", audience="public", hidden=False, publish_at=None, author_id=O)
    with S() as db: db.delete(db.get(M.Post, "lr_p1")); db.commit()
    assert given(S, s)["glow"]["topDrop"] is None

def a_private_owners_top_drop_is_for_followers(S):
    from app import private_account as PA
    world(S); drop(S); s = share(S, sections=ALL)["id"]; real = PA.is_private; PA.is_private = lambda u: u is not None and u.id == O
    try:
        v = given(S, s); assert v["glow"]["topDrop"] is None and no_words(v) and v["places"]["count"] == 1
        with S() as db: db.add(M.Edge(user_id=X, kind="follow", target=O)); db.commit()
        for who in (X, O): v = given(S, s, who); assert v["glow"]["topDrop"] and no_words(v)
    finally: PA.is_private = real

def an_older_one_shows_no_words_either(S):
    world(S); drop(S); s = share(S, sections=ALL)["id"]; old = stored(S, s, data=OLD(stored(S, s)["data"]))
    for who in (X, O):
        v = given(S, s, who); assert no_words(v) and "oldword" not in str(v) and (v["places"]["count"], v["moods"]["shared"], v["bucket"]["total"]) == (3, 2, 4) and v["glow"]["topDrop"]["text"] == "Chai with today"
    assert stored(S, s) == old

def a_pdf_of_any_one_section(S):
    pytest.importorskip("reportlab"); world(S); drop(S)
    for x in LR.SECTIONS: assert view(S, share(S, sections=[x])["id"] + ".pdf").body[:5] == b"%PDF-", x
    s = share(S)["id"]; d = stored(S, s)["data"]
    for bad in (3, None, "x", []): stored(S, s, data={**d, "friends": bad}); assert view(S, s + ".pdf").body[:5] == b"%PDF-" and isinstance(view(S, s), dict), bad

def a_failed_announcement_does_not_undo_the_answer(S):
    world(S); s = share(S)["id"]; ms = [send(S, s)["id"], send(S, s, "lr_d")["id"]]; keep, n = RC.publish_msg, []
    def boom(*a, **k): n.append(1); raise RuntimeError("no hub")
    RC.publish_msg = boom
    try: r = unshare(S, s)
    finally: RC.publish_msg = keep
    assert r["emptied"] == 2 and len(n) == 2 and all(ref(S, m)["gone"] for m in ms)

CASES = [a_card_from_before_the_chat_fades_is_emptied, a_new_one_stores_and_shows_no_friend, an_older_one_shows_none_and_is_not_rewritten, the_pdf_is_made_without_names, an_owner_who_is_gone_is_not_shown, unsharing_empties_every_card,
         only_its_own_cards_and_only_by_its_owner, sealed_and_disappearing_ones_are_neither_read_nor_changed, a_deleted_or_faded_card_is_not_counted, one_from_before_says_that_older_cards_stay,
         expired_ones_take_no_place, what_was_set_before_is_not_lost, an_erased_owner_sends_and_takes_back_nothing, two_hundred_sends_are_written_down,
         what_changed_in_the_chat_while_it_waited_counts, somebody_put_in_meanwhile_is_never_written_to_unheld, what_stays_is_counted_at_the_end, erased_while_it_was_made_stores_nothing,
         no_id_of_anybody_gets_out, words_only_from_public_drops, the_top_drop_is_asked_again, a_private_owners_top_drop_is_for_followers, an_older_one_shows_no_words_either, no_word_that_cannot_be_asked_about,
         a_pdf_of_any_one_section, a_failed_announcement_does_not_undo_the_answer]
@pytest.mark.parametrize("case", CASES, ids=lambda f: f.__name__)
def test_rule(client, case):
    from app.db import SessionLocal
    case(SessionLocal)

# ---- two connections (Postgres only)
def beside(f):
    out = []
    def g():
        try: out.append(f())
        except Exception as e: out.append(repr(e))
    t = threading.Thread(target=g); t.start(); return t, out

def test_receipts_in_the_other_order_make_no_circle(client):
    """A receipt's foreign key holds its message KEY SHARE. One is held, un-sharing goes past it, and the other one can still be held afterwards.
    The receipts are put in by hand, in the other order: this isn't a test of receipts.mark. Red on `done`: look why first (un-sharing has 5 seconds)."""
    from app.db import SessionLocal as S
    world(S); s = share(S)["id"]; ids = sorted([send(S, s)["id"], send(S, s)["id"]])
    with S() as db:
        db.query(M.MessageReceipt).filter(M.MessageReceipt.message_id.in_(ids)).delete(); db.commit()
        db.add(M.MessageReceipt(message_id=ids[1], user_id=F)); db.flush()
        t, out = beside(lambda: unshare(S, s)); t.join(5); done = not t.is_alive()
        db.add(M.MessageReceipt(message_id=ids[0], user_id=F)); db.commit()
    t.join(20); assert done and out and out[0]["emptied"] == 2, out

def pid(db): return db.execute(text("SELECT pg_backend_pid()")).scalar()
def waits_for(waiter, holder, secs=10):
    """Asked from a third connection, anew each time: does `waiter` (a list its thread puts its pid into) wait for `holder`?"""
    from app.db import engine
    end = time.time() + secs
    with engine.connect().execution_options(isolation_level="AUTOCOMMIT") as c:
        while time.time() < end:
            if waiter and holder in c.execute(text("SELECT pg_blocking_pids(:p)"), {"p": waiter[-1]}).scalar(): return True
            time.sleep(0.05)
    return False

def test_a_delete_that_commits_while_unshare_waits(client):
    """The wait is seen before the delete commits, and the card was still there at the first look. Mutant: the old count (len(there) - len(done)) says stay=1."""
    from app.db import SessionLocal as S
    world(S); s = share(S)["id"]; a = send(S, s)["id"]; mine, looks, real, t, out = [], [], LR._there, None, []
    def there(db, u, ids): x = real(db, u, ids); looks.append(set(x)); return x
    LR._there = there
    try:
        with S() as db:
            m = db.get(M.ChatMsg, a); m.deleted, m.ref, m.text = True, None, ""; db.flush(); holder = pid(db)
            t, out = beside(lambda: run(S, O, lambda u, d: (mine.append(pid(d)), LR.unshare(s, u, d))[1]))
            assert waits_for(mine, holder), out
            assert looks == [{a}]; db.commit()
        t.join(20); assert not t.is_alive() and looks == [{a}, set()]
    finally:
        if t: t.join(20)
        LR._there = real
    assert (out[0]["emptied"], out[0]["stay"]) == (0, 0) and ref(S, a) is None, out

def test_the_stored_enc_of_a_card_is_null(client):
    from app.db import SessionLocal as S
    world(S); m = send(S, share(S)["id"])["id"]
    with S() as db: assert db.execute(text("SELECT enc IS NULL FROM chat_messages WHERE id = :i"), {"i": m}).scalar() is True

# The next two copy an erasure's lock order (the person, then Friend and KV rows). They don't call purge_user and prove nothing about it.
def like_an_erasure(db, theirs):
    for k in ((O, F), (F, O)): db.delete(db.get(M.Friend, k))
    db.flush(); db.delete(db.get(M.KV, ("lifereel", theirs), with_for_update=True)); db.get(M.User, F).settings = {"deletedAt": 1}; db.commit()
def two_shares(S): world(S); return share(S)["id"], run(S, F, lambda u, db: LR.share(LR.ShareIn(sections=["glow"], audience="link"), u, db))["id"]
def sending(S, sid, mine): return beside(lambda: run(S, O, lambda u, d: (mine.append(pid(d)), LR.send_to_chat(sid, LR.SendIn(convId="lr_c"), u, d))[1]))

def test_a_send_waits_for_an_erasure_before_it_takes_the_share(client):
    """Mutant: _hold without the members. The send then waits only at the notice, with the share already taken."""
    from app.db import SessionLocal as S
    sid, theirs = two_shares(S); mine, t, out = [], None, []
    try:
        with S() as db:
            db.get(M.User, F, with_for_update=True, populate_existing=True); holder = pid(db)
            t, out = sending(S, sid, mine); assert waits_for(mine, holder), out
            with S() as third:      # an error here: the share isn't free
                third.execute(text("SELECT 1 FROM kv WHERE ns = 'lifereel' AND key = :k FOR UPDATE NOWAIT"), {"k": sid}).one(); third.rollback()
            like_an_erasure(db, theirs)
        t.join(20)
    finally:
        if t: t.join(20)
    assert not t.is_alive() and out == [403], out      # it waited, then saw that the other person is gone (routes_chat.one_to_one_ok)
    assert send(S, theirs, who=F) == 401

def test_an_erasure_waits_for_a_send_before_it_touches_anything(client):
    """Mutant: _hold without the members. The erasure then gets the person while the send is still held back."""
    from app.db import SessionLocal as S
    sid, theirs = two_shares(S); mine, eraser, ready, go, got, real, ts, outs = [], [], threading.Event(), threading.Event(), threading.Event(), LR._hold, [], []
    def hold(*a): x = real(*a); ready.set(); go.wait(20); return x      # before any Friend row is written
    def erase():
        with S() as db:
            eraser.append(pid(db)); db.get(M.User, F, with_for_update=True, populate_existing=True); got.set(); like_an_erasure(db, theirs)
        return "erased"
    LR._hold = hold
    try:
        for f in (lambda: sending(S, sid, mine), lambda: beside(erase)):
            t, out = f(); ts.append(t); outs.append(out); assert ready.wait(10), outs
        assert waits_for(eraser, mine[-1]) and not got.is_set(), outs
        go.set(); [t.join(20) for t in ts]
    finally:
        go.set(); [t.join(20) for t in ts]; LR._hold = real
    assert not any(t.is_alive() for t in ts) and isinstance(outs[0][0], dict) and outs[1] == ["erased"], outs

# ---- an erasure empties the cards, in the same step as the shares go (design: .coord/DESIGN_ERASURE_LIFEREEL_CARDS_vibeloop2.md)
def erase_step(S, uid=O):
    from app import erase_extra as E
    with S() as db: left = E.run(db, uid); db.commit(); return left
def an_erasure_empties_every_card_and_the_shares_go(S):
    world(S); a, b = share(S)["id"], share(S)["id"]; c1, c2, c3 = send(S, a)["id"], send(S, a, "lr_d")["id"], send(S, b)["id"]
    theirs = run(S, F, lambda u, db: LR.share(LR.ShareIn(sections=["glow"], audience="link"), u, db))["id"]
    assert "kv lifereel" not in erase_step(S)
    for m in (c1, c2, c3): assert ref(S, m) == LR.GONE_CARD(ref(S, m)["id"]) and O not in str(ref(S, m)), m
    with S() as db: assert not [k for k in db.query(M.KV).filter_by(ns="lifereel") if (k.value or {}).get("owner") == O] and db.get(M.KV, ("lifereel", theirs))
def sealed_expiring_and_others_are_not_touched_at_an_erasure(S):
    world(S); s = share(S)["id"]; a, b, x = send(S, s)["id"], send(S, s, "lr_d")["id"], send(S, s)["id"]
    change(S, M.ChatMsg, a, enc={"v": 3}); change(S, M.ChatMsg, b, expires_at=2**45); change(S, M.ChatMsg, x, sender=F); before = [ref(S, m) for m in (a, b, x)]
    read = []
    def loaded(m, ctx): read.append(m.id)
    event.listen(M.ChatMsg, "load", loaded)
    try: erase_step(S)
    finally: event.remove(M.ChatMsg, "load", loaded)
    assert [ref(S, m) for m in (a, b, x)] == before and a not in read and b not in read
def a_failure_keeps_the_cards_and_the_list(S):
    world(S); s = share(S)["id"]; m = send(S, s)["id"]; real = LR.erase_cards
    def broken(db, uid): real(db, uid); raise RuntimeError("after emptying")
    LR.erase_cards = broken
    try: assert "kv lifereel" in erase_step(S)
    finally: LR.erase_cards = real
    assert not ref(S, m).get("gone") and stored(S, s)["cards"]      # both kept: the retry has the list
    assert "kv lifereel" not in erase_step(S) and ref(S, m)["gone"]
def an_older_share_without_a_list_goes_and_its_cards_stay(S):
    world(S); s = share(S)["id"]; m = send(S, s)["id"]
    with S() as db: k = db.get(M.KV, ("lifereel", s)); k.value = {x: y for x, y in k.value.items() if x not in ("cards", "allCards")}; db.commit()
    erase_step(S); assert not ref(S, m).get("gone")
    with S() as db: assert db.get(M.KV, ("lifereel", s)) is None
def open_chats_are_told_after_the_commit(S):
    world(S); s = share(S)["id"]; m = send(S, s)["id"]; got = []; keep = RT.publish
    RT.publish = lambda uids, e: got.append(e)
    try: erase_step(S)
    finally: RT.publish = keep
    assert any(e.get("type") == "message.updated" and e["message"]["id"] == m and e["message"]["ref"]["gone"] for e in got), got
def a_second_run_does_nothing(S):
    world(S); s = share(S)["id"]; send(S, s); assert "kv lifereel" not in erase_step(S) and "kv lifereel" not in erase_step(S)
ERASE = [an_erasure_empties_every_card_and_the_shares_go, sealed_expiring_and_others_are_not_touched_at_an_erasure, a_failure_keeps_the_cards_and_the_list,
          an_older_share_without_a_list_goes_and_its_cards_stay, a_second_run_does_nothing, open_chats_are_told_after_the_commit]
CASES += ERASE      # for runners that read CASES
@pytest.mark.parametrize("case", ERASE, ids=lambda f: f.__name__)
def test_erasure(client, case):
    from app.db import SessionLocal
    case(SessionLocal)
