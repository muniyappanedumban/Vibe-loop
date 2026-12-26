"""Live engines: festivals, birthdays, the pet and the family (live27/home.py, live_home.py). Each part only with its switch, on a confirmed day, and never without the yes of whose picture it is."""
import datetime as dt, re
from pathlib import Path
import pytest
from app import cache as CA, family_people as FP, festival_looks as F, live_home as L, models as M, realtime as RT
from app.config_resolver import BASE
from app.db import SessionLocal
from app.feature_registry import META
from app.live27 import home as H
from tests.conftest import login
from tests.test_friend_engines import upload_png

ROOT = Path(__file__).resolve().parents[2]; IDS = ("u1", "u2", "u3")


def row(i, n=0): return {"id": i, "date": (F.today() + dt.timedelta(n)).isoformat(), "states": [], "by": "a", "at": 1, "source": "test"}


@pytest.fixture()
def on(client, monkeypatch):
    """Every switch of this part on; day["id"] is the festival whose own day is today, confirmed; None = none. The people live where all of these are kept."""
    for k in (*(e[0] for e in H.ENGINES), "festivalLooks", "festivalCalendar", "familyPeople", "realtime"): monkeypatch.setitem(BASE["features"], k, True)
    monkeypatch.setattr("app.config.CONFIG_CACHE_TTL_SEC", 0); monkeypatch.setattr("app.adult.is_known_adult", lambda u, *a: u.id != "u3"); CA.cache.clear(); day = {"id": "diwali"}
    monkeypatch.setattr(F, "pack", lambda db: {"dates": [row(day["id"])] if day["id"] else []}); monkeypatch.setattr(F, "quiet", lambda *a: ""); monkeypatch.setattr(F, "mine", lambda db, u: {"home": "GJ"})
    def wipe():
        with SessionLocal() as db: db.query(M.KV).filter(M.KV.ns.in_([L.SKY, L.STORM, L.FRAME, FP.NS])).delete(); db.query(M.Edge).filter(M.Edge.kind == "block", M.Edge.user_id.in_(IDS)).delete(); db.commit()
        CA.cache.clear()
    wipe(); yield day; wipe()


@pytest.fixture()
def who(client): return {i: login(client, f"{i}@demo.vibeloop.app") for i in IDS}


def friends(*pairs):
    with SessionLocal() as db:
        for a, b in pairs:
            for x, y in ((a, b), (b, a)):
                if not db.get(M.Friend, (x, y)): db.add(M.Friend(user_id=x, friend_id=y))
        db.commit()


def block(a, b):
    with SessionLocal() as db: db.add(M.Edge(user_id=a, target=b, kind="block")); db.commit()


def test_all_start_off_and_the_lists_agree():
    assert all(BASE["features"][e[0]] is False and e[0] in META for e in H.ENGINES); assert set(H.LAMPS) | set(H.COLOURS) | set(H.KITES) <= set(F.book()["by"])
    ts = (ROOT / "mobile/src/lib/live27/homeReal.ts").read_text("utf-8")
    assert tuple(re.findall(r"'([^']+)'", re.search(r"export const KITES = \[(.*?)\]", ts)[1])) == H.KITES


def test_off_means_gone_but_taking_back_always_works(client, who):
    h = who["u1"]
    for p in ("lanterns", "storm", "frame"): assert client.get(f"/keepsakes/{p}", headers=h).status_code == 404 and client.get(f"/keepsakes/{p}").status_code in (401, 403)
    assert client.post("/keepsakes/lanterns", headers=h, json={"w": "Peace"}).status_code == 404 and client.put("/keepsakes/storm", headers=h, json={"on": True}).status_code == 404 and client.put("/keepsakes/frame", headers=h, json={"mediaUrl": "/media/a.png"}).status_code == 404
    assert client.delete("/keepsakes/lanterns", headers=h).status_code == 200 and client.put("/keepsakes/storm", headers=h, json={"on": False}).json() == {"mine": False} and client.delete("/keepsakes/frame", headers=h).status_code == 200


def test_only_the_confirmed_own_day_opens_it(client, monkeypatch):
    [monkeypatch.setitem(BASE["features"], k, True) for k in ("festivalLooks", "festivalCalendar", "festivalPlans")]; monkeypatch.setattr("app.config.CONFIG_CACHE_TTL_SEC", 0); CA.cache.clear(); now, day = M.now_ms(), F.today().isoformat()
    calm = next(f["id"] for f in F.book()["festivals"] if f.get("calm") and not f.get("states") and not f.get("day")); real = F.quiet
    with SessionLocal() as db:
        u = db.get(M.User, "u1"); see = lambda **v: (monkeypatch.setattr(F, "pack", lambda db: {"dates": [], **v}), L.festival(db, u, "lampDays"))[1]      # noqa: E731
        monkeypatch.setattr(F, "quiet", lambda *a: ""); assert see() is None and see(dates=[row("diwali")]) == {"id": "diwali", "name": F.book()["by"]["diwali"]["name"]}
        assert see(dates=[row("diwali", 1)]) is None and see(dates=[row("diwali", -1)]) is None      # the days around it wear its look, its own day is another
        for look in ({"hand": {"id": "diwali", "date": day}}, {"plans": [{"id": "diwali", "startAt": now - 1000, "endAt": now + 9_000_000}]}): assert see(**look) is None and see(**look, dates=[row("diwali")])      # put on by hand, planned: only a look
        camp = {"key": "sale", "name": "Diwali", "enabled": True, "startAt": now - 1000, "endAt": now + 9_000_000, "theme": {}}; monkeypatch.setattr("app.config_resolver.active_campaign", lambda *a, **k: camp)
        monkeypatch.setattr(F, "pack", lambda db: {"dates": []}); assert (F.current(db, u) or {}).get("id") == "diwali" and L.festival(db, u, "lampDays") is None      # a campaign named like it: the app wears it, nothing opens
        assert see(dates=[row("diwali")], off=["diwali"]) is None and see(dates=[row("diwali")], stop=True) is None and see(dates=[row("holi")]) is None
        monkeypatch.setattr(F, "quiet", real); assert see(dates=[row("diwali"), row(calm)]) is None      # a quiet day wins
        monkeypatch.setattr(F, "quiet", lambda *a: ""); monkeypatch.setattr(F, "mine", lambda db, u: {"hide": ["diwali"]}); assert see(dates=[row("diwali")]) is None


def test_the_lists_hold_true_days_and_staff_change_them(client, on, monkeypatch):
    for i in ("shivaji-jayanti", "me-dam-me-phi", "jaisalmer-desert-festival", "medaram-jatara", "independence-day", "childrens-day"): assert i not in H.LAMPS + H.KITES and i in H._ALL
    from app import user_app as UA
    have = {s["path"]: s for s in UA.SETTINGS}
    for k, d in (("lampDays", H.LAMPS), ("colourDays", H.COLOURS), ("kiteDays", H.KITES)): s = have["defaults.social." + k]; assert s["type"] == "multi" and s["enforced"] and s["default"] == list(d) == BASE["defaults"]["social"][k] and set(d) < set(s["options"])
    with SessionLocal() as db:
        u = db.get(M.User, "u1"); on["id"] = "independence-day"; assert L.festival(db, u, "kiteDays") is None
        monkeypatch.setitem(BASE["defaults"]["social"], "kiteDays", ["independence-day"]); CA.cache.clear(); assert L.festival(db, u, "kiteDays")["id"] == "independence-day"


def test_lantern_sky(client, on, who):
    see = lambda i: client.get("/keepsakes/lanterns", headers=who[i]).json(); go = lambda i, w: client.post("/keepsakes/lanterns", headers=who[i], json={"w": w})      # noqa: E731
    assert see("u1") == {"open": True, "festival": F.book()["by"]["diwali"]["name"], "n": 0, "wishes": [], "mine": None}
    for bad in ("", "   ", "call 98765", "@riya", "a/b", "x" * 17): assert go("u1", bad).status_code == 422, bad
    r = go("u1", " For   Amma "); assert r.status_code == 200 and r.json()["n"] == 1 and r.json()["mine"]["w"] == "For Amma" and r.json()["wishes"] == [] and go("u1", "Two").status_code == 409
    o = see("u2"); assert o["n"] == 1 and [q["w"] for q in o["wishes"]] == ["For Amma"] and o["mine"] is None and "u1" not in str(o)      # a wish, no name
    block("u1", "u2"); assert see("u2")["wishes"] == []
    on["id"] = None; assert see("u2")["open"] is False and go("u2", "Peace").status_code == 409; on["id"] = "holi"; assert go("u2", "Peace").status_code == 409
    assert client.delete("/keepsakes/lanterns", headers=who["u1"]).status_code == 200 and see("u1")["n"] == 0 and see("u1")["mine"] is None
    with SessionLocal() as db:
        today = dt.date.fromisoformat(L.day_of(M.now_ms()))
        for n in (0, 1, 2): db.add(M.KV(ns=L.SKY, key=f"{today - dt.timedelta(days=n)}:u1", value={"w": "Old", "at": 1}))
        db.commit(); assert L.sweep(db) == 1 and db.query(M.KV).filter(M.KV.ns == L.SKY).count() == 2


def test_a_wish_can_be_reported(client, on, who, admin, monkeypatch):
    see = lambda i: client.get("/keepsakes/lanterns", headers=who[i]).json()      # noqa: E731
    say = lambda i, t: client.post("/speakup", headers=who[i], json={"category": "harassment", "targetType": "lantern", "targetId": t, "details": "This is not kind"})      # noqa: E731
    act = lambda k: client.patch(f"/admin/speakup/{k}", headers=admin, json={"status": "actioned", "action": "remove_content", "message": "Done"})      # noqa: E731
    client.post("/keepsakes/lanterns", headers=who["u1"], json={"w": "Bad words"}); t = see("u2")["wishes"][0]["i"]; assert "u1" not in t
    try:
        assert say("u1", t).status_code == 404 and say("u2", t[:-1] + ("0" if t[-1] != "0" else "1")).status_code == 404 and say("u2", "x").status_code == 404      # my own, none, nonsense
        monkeypatch.setitem(BASE["features"], "lanternSky", False); assert say("u2", t).status_code == 404; monkeypatch.setitem(BASE["features"], "lanternSky", True)
        block("u1", "u3"); assert see("u3")["wishes"] == [] and say("u3", t).status_code == 404
        with SessionLocal() as db: db.query(M.Edge).filter(M.Edge.kind == "block", M.Edge.user_id == "u1").delete(); db.commit()
        r = say("u2", t); assert r.status_code == 200 and see("u2")["wishes"] == [] and [q["i"] for q in see("u3")["wishes"]] == [t]      # hidden at once for the one who reported it
        assert say("u2", t).status_code == 404      # twice: one ticket
        with SessionLocal() as db:
            assert db.query(M.Ticket).filter(M.Ticket.target_type == "lantern").count() == 1; name = db.get(M.User, "u1").handle
        mine = next(x for x in client.get("/speakup/mine", headers=who["u2"]).json() if x["id"] == r.json()["id"]); assert "u1" not in str(mine["targetId"]) and name not in str(mine) and "target" not in mine
        row = client.get(f"/admin/speakup/{r.json()['id']}", headers=admin).json(); assert row["target"]["userId"] == "u1" and "Bad words" in row["target"]["label"]
        with SessionLocal() as db: k = db.get(M.Ticket, r.json()["id"]); from app import routes_speakup as SU; assert SU.ticket_json(db, k, True, db.get(M.User, "u2"))["target"]["userId"] is None      # staff who reported it: not told who wrote it
        done = act(r.json()["id"]); assert done.status_code == 200, done.text
        assert see("u3")["wishes"] == [] and see("u3")["n"] == 0 and see("u1")["mine"]["down"] is True and say("u3", t).status_code == 404
        client.delete("/keepsakes/lanterns", headers=who["u1"]); assert client.post("/keepsakes/lanterns", headers=who["u1"], json={"w": "Again"}).status_code == 409      # no second one today
        assert "Bad words" in client.get(f"/admin/speakup/{r.json()['id']}", headers=admin).text      # the case keeps the words
    finally:
        with SessionLocal() as db: db.query(M.Ticket).filter(M.Ticket.target_type == "lantern").delete(); db.commit()


def test_colour_only_on_a_picture_whose_owner_said_yes(client, on, who):
    friends(("u1", "u2"), ("u1", "u3")); on["id"] = "holi"; see = lambda i="u1": client.get("/keepsakes/storm", headers=who[i]).json()      # noqa: E731
    with SessionLocal() as db: old = {i: db.get(M.User, i).avatar_social for i in IDS}; [setattr(db.get(M.User, i), "avatar_social", f"/media/{i}.png") for i in IDS]; db.commit()
    try:
        assert see() == {"open": True, "may": True, "mine": False, "friends": []}; assert client.put("/keepsakes/storm", headers=who["u2"], json={"on": True}).json() == {"mine": True} and see("u2")["mine"]
        assert [f["id"] for f in see()["friends"]] == ["u2"] and client.put("/keepsakes/storm", headers=who["u3"], json={"on": True}).status_code == 403 and see("u3") == {"open": True, "may": False, "mine": False, "friends": []}
        on["id"] = "diwali"; assert see()["friends"] == [] and see()["open"] is False; on["id"] = "holi"
        block("u2", "u1"); assert see()["friends"] == []
        with SessionLocal() as db: db.query(M.Edge).filter(M.Edge.kind == "block", M.Edge.user_id == "u2").delete(); db.commit()
        assert see()["friends"]; client.put("/keepsakes/storm", headers=who["u2"], json={"on": False}); assert see()["friends"] == []
    finally:
        with SessionLocal() as db: [setattr(db.get(M.User, i), "avatar_social", v) for i, v in old.items()]; db.commit()


def test_kites(client, on, who, monkeypatch):
    out = []; monkeypatch.setattr(RT.hub, "publish", lambda uids, e: out.append((uids, e))); on["id"] = "uttarayan"; monkeypatch.setattr(L, "kite_room", lambda uid: True)
    with SessionLocal() as db: db.merge(M.Conv(id="cv_kite", group=False, title="", members=["u1", "u2"], created_by="u1")); db.merge(M.Conv(id="cv_kites", group=True, title="g", members=["u1", "u2", "u3"], created_by="u1")); db.commit()
    f = lambda uid="u1", **k: RT.handle(uid, {"type": "kite", "convId": "cv_kite", "x": 0.5, "y": 0.25, "w": 0.333, "n": 1, "c": 2, **k})      # noqa: E731
    assert f() is None and out == [(["u2"], {"type": "kite", "convId": "cv_kite", "userId": "u1", "x": 0.5, "y": 0.25, "w": 0.33, "n": 1, "c": 2})] and RT.ephemeral(out[0][1]); out.clear()
    for bad in ({"uid": "u3"}, {"convId": "cv_kites"}, {"convId": "no"}, {"x": 2}, {"w": None}, {"y": float("nan")}, {"n": 1.5}, {"n": 100}, {"c": True}): assert f(**bad)["type"] == "error", bad
    block("u2", "u1"); assert f() is None and not out
    on["id"] = None; CA.cache.clear(); assert f()["type"] == "error"; on["id"] = "uttarayan"; CA.cache.clear(); monkeypatch.setitem(BASE["features"], "kiteDuel", False); assert f()["type"] == "error" and not out


def test_a_hidden_or_hasty_kite(client, on, who, monkeypatch):
    out = []; monkeypatch.setattr(RT.hub, "publish", lambda uids, e: out.append(e)); on["id"] = "uttarayan"; L._FLOWN.clear()
    with SessionLocal() as db: db.merge(M.Conv(id="cv_kite", group=False, title="", members=["u1", "u2"], created_by="u1")); u = db.get(M.User, "u1"); old = dict(u.settings or {}); u.settings = {**old, "hush": {**(old.get("hush") or {}), "typingVisible": False}}; db.commit()
    f = lambda t="kite", **k: RT.handle("u1", {"type": t, "convId": "cv_kite", "x": 0.5, "y": 0.25, "w": 0.3, "n": 1, "c": 2, **k})      # noqa: E731
    try: r = f(); assert (r["type"], r["code"], r["ref"]) == ("error", "hidden", "kite") and not out      # the sender hears why; the friend hears nothing
    finally:
        with SessionLocal() as db: db.get(M.User, "u1").settings = old; db.commit()
    L._FLOWN.clear(); assert all(f() is None for _ in range(30)) and len(out) == L.KITE_MOST      # thirty at once: eight go on
    assert L.kite_room("u2") and not L.kite_room("u1"); L._FLOWN["u1"] = [t - 1 for t in L._FLOWN["u1"]]; assert L.kite_room("u1")


def test_a_photo_hangs_only_for_the_family(client, on, who, admin):
    with SessionLocal() as db: db.add(M.KV(ns=FP.NS, key="u1", value={"at": 1})); db.add(M.KV(ns=FP.NS, key="u1:u2", value={"state": "yes", "rel": "partner", "share": [], "at": 1})); db.commit()
    a, b = who["u1"], who["u2"]; url = upload_png(client, b); hang = lambda h, u, w="": client.put("/keepsakes/frame", headers=h, json={"mediaUrl": u, "words": w}); shows = lambda: next(m for m in client.get("/family", headers=a).json()["family"]["members"] if m["id"] == "u2")["shows"]      # noqa: E731
    assert hang(a, url).status_code == 400 and hang(b, "/media/none.png").status_code == 400 and hang(b, "https://x.y/z.png").status_code == 422 and hang(b, url, "x" * 19).status_code == 422      # somebody else's, none, not ours, too long
    assert hang(b, url, "Ooty").json()["mine"]["words"] == "Ooty" and shows() == {}      # hung, not shared yet
    client.put("/family/share", headers=b, json={"item": "photo", "on": True}); s = shows()["photo"]; assert s["words"] == "Ooty" and client.get(s["url"]).status_code == 200 and client.get(url, headers=who["u3"]).status_code in (401, 403, 404)
    bad = lambda h: client.post("/speakup", headers=h, json={"category": "harassment", "targetType": "famphoto", "targetId": "u2", "details": "not ok"}); assert bad(who["u3"]).status_code == 404 and bad(a).status_code == 200      # noqa: E731
    two = upload_png(client, b); hang(b, two); assert shows()["photo"]["words"] == ""
    with SessionLocal() as db: assert L._photo(db, url) is None      # the first one is gone
    block("u1", "u2"); assert not [m for m in client.get("/family", headers=a).json()["family"]["members"] if m["id"] == "u2"]
    with SessionLocal() as db: db.query(M.Edge).filter(M.Edge.kind == "block", M.Edge.user_id == "u1").delete(); db.commit()
    BASE["features"]["familyFrame"] = False; assert shows() == {} and client.delete("/keepsakes/frame", headers=b).status_code == 200; BASE["features"]["familyFrame"] = True
    assert shows() == {} and client.get("/keepsakes/frame", headers=b).json() == {"mine": None}
    with SessionLocal() as db: assert L._photo(db, two) is None
