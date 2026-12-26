"""The 21 features of 26 Dec (ideas26.py): all OFF, and each part's own rules."""
import json
from datetime import date
import pytest
from sqlalchemy import select
from app import cross_net as X, group_plan as G, ideas26 as I, models as M, near_base as N, realtime, town_needs as T
from app.config_resolver import BASE
from app.db import SessionLocal
from app.feature_registry import META
from tests.conftest import login

ALL = set(I.NEW_KEYS) | {"voiceSearch", "rji", "autoDub", "elderMode", "rjiShield", "skillSwap", "vibeCapsule", "captionLangs", "commentLink", "reposts", "shortLinks", "linkStats", "shoppingTags", "store", "schedulePosts"}


@pytest.fixture()
def on(monkeypatch):
    """Switches on for everybody, but not payments and not the place gate."""
    from app import feature_center as FC
    old, old_may = realtime.feature, FC.may; keys = set(ALL)
    monkeypatch.setattr(realtime, "feature", lambda db, u, k, side=None: True if k in keys else False if k == "payments" else old(db, u, k))
    monkeypatch.setattr(FC, "may", lambda db, u, k, *a, **kw: True if k in keys else False if k in ALL else old_may(db, u, k, *a, **kw))
    from app import rji_ai
    monkeypatch.setattr(rji_ai, "on_for", lambda db, u: "rji" in keys)
    return keys


@pytest.fixture()
def told(monkeypatch):
    out = []; monkeypatch.setattr(N, "tell", lambda uid, title, body, route, params=None: out.append((uid, title, body, route))); return out


@pytest.fixture()
def people(client):
    """Riya, Aanya, Kabir, Meera and Zoya: adults of Salem. Rohan is 15, Tara lives elsewhere."""
    with SessionLocal() as db:
        for i, y in (("usr_riya", 1990), ("u1", 1991), ("u2", 1992), ("u3", 1993), ("u4", 1950), ("u5", 2011), ("u6", 1990)):
            u = db.get(M.User, i); u.city, u.state, u.profile = ("Kochi" if i == "u6" else "Salem"), "TN", {**(u.profile or {}), "birthDate": f"{y}-05-05"}
        for f in db.scalars(select(M.Friend)): db.delete(f)
        db.commit()
    return {i: login(client, "riya@vibeloop.app" if i == "usr_riya" else f"{i}@demo.vibeloop.app") for i in ("usr_riya", "u1", "u2", "u3", "u4", "u5", "u6")}


def friends(*ids):
    with SessionLocal() as db:
        for a in ids:
            for b in ids:
                if a != b and not db.get(M.Friend, (a, b)): db.add(M.Friend(user_id=a, friend_id=b))
        db.commit()


# ---------------------------------------------------------------- the list
def test_21_all_off_and_registered():
    assert [i[0] for i in I.IDEAS] == list(range(1, 22)) and len(set(I.NEW_KEYS)) == 36      # 21 + the 5 linked apps + sharing: shareApps and its 9 (vibeloop2, 26 Dec)
    for k in I.NEW_KEYS:
        assert BASE["features"][k] is False, k
        assert META[k][1] == ("vibeloop2" if k.startswith("share") else "vibeloop4") and all(n in BASE["features"] or n in META for n in META[k][3]), k
    from app.feature_center import switch_lines
    assert set(I.NEW_KEYS) <= set(switch_lines())

@pytest.mark.parametrize("path", ["/town/ask", "/near/now", "/me/cart", "/carts/near", "/town/cuts", "/me/blood", "/blood", "/me/elder/care", "/family/elders", "/me/story", "/skills/pairs", "/me/capsule-pairs",
                                  "/me/post-times", "/me/shop-words", "/me/wa-button", "/me/cross", "/me/cross/inbox", "/me/credit-asks", "/posts/p1/voices", "/posts/p1/buy"])
def test_off_says_nothing(client, riya, path): assert client.get(path, headers=riya).status_code == 404

@pytest.mark.parametrize("path", ["/admin/blood", "/admin/story-questions", "/admin/cross", "/admin/credit-reposts"])
def test_admin_pages_are_for_staff(client, riya, admin, path): assert client.get(path, headers=riya).status_code == 403 and client.get(path, headers=admin).status_code == 200


# ---------------------------------------------------------------- 1 ask my town
def test_ask_my_town(client, people, on, told):
    r, a, k, teen, far = (people[i] for i in ("usr_riya", "u1", "u2", "u5", "u6"))
    assert client.post("/town/ask", headers=r, json={"text": "Good tailor near the bus stand?"}).status_code == 409      # join first
    assert client.put("/town/ask/me", headers=teen, json={"on": True}).status_code == 403
    for h in (r, a, k, far): assert client.put("/town/ask/me", headers=h, json={"on": True}).status_code == 200
    q = client.post("/town/ask", headers=r, json={"text": "Good tailor near the bus stand?"}).json()
    assert q["asked"] == 2 and {t[0] for t in told} == {"u1", "u2"}      # not the other town, not the asker
    assert client.get(f"/town/ask/{q['id']}", headers=far).status_code == 404 and client.get("/town/ask", headers=far).json()["items"] == []
    assert client.post(f"/town/ask/{q['id']}/answers", headers=r, json={"text": "me"}).status_code == 400
    one = client.post(f"/town/ask/{q['id']}/answers", headers=a, json={"text": "Selvam Tailors, Cherry Road"}).json(); aid = one["items"][0]["id"]
    assert client.put(f"/town/ask/{q['id']}/answers/{aid}/helpful", headers=a, json={"on": True}).status_code == 400
    for _ in range(2): h = client.put(f"/town/ask/{q['id']}/answers/{aid}/helpful", headers=k, json={"on": True}).json()
    assert h["items"][0]["helpful"] == 1 and h["items"][0]["helpedBefore"] == 1      # twice is once
    assert client.put(f"/town/ask/{q['id']}/best", headers=k, json={"answerId": aid}).status_code == 403
    assert client.put(f"/town/ask/{q['id']}/best", headers=r, json={"answerId": aid}).json()["best"] == aid
    assert client.post("/town/ask", headers=r, json={"text": "I am at 11.664325, 78.146011 now"}).status_code == 400      # no position is stored
    client.post("/town/ask", headers=r, json={"text": "Second question here"}); client.post("/town/ask", headers=r, json={"text": "Third question here"})
    assert client.post("/town/ask", headers=r, json={"text": "Fourth question here"}).status_code == 429

def test_ask_my_town_blocked_and_report(client, people, on, told):
    r, a = people["usr_riya"], people["u1"]
    for h in (r, a): client.put("/town/ask/me", headers=h, json={"on": True})
    q = client.post("/town/ask", headers=r, json={"text": "Which school is good?"}).json()["id"]
    from app.routes_speakup import REPORT_TARGETS as RT
    with SessionLocal() as db: assert RT["townask"]["visible"](db, db.get(M.User, "u1"), q) and not RT["townask"]["visible"](db, db.get(M.User, "usr_riya"), q) and RT["townask"]["info"](db, q)["userId"] == "usr_riya"
    client.post("/edges/block/u1", headers=r, json={"on": True}); assert client.get(f"/town/ask/{q}", headers=a).status_code == 404
    with SessionLocal() as db: assert RT["townask"]["remove"](db, q); db.commit(); assert not db.get(M.KV, ("townask", q))


# ---------------------------------------------------------------- 3 near now, 18 my cart
def test_near_now(client, people, on):
    with SessionLocal() as db:
        now = M.now_ms(); P = lambda i, by, place, at=now, **k: M.Post(id=i, author_id=by, kind="thought", text=i, place=place, at=at, **k)  # noqa: E731
        db.add_all([P("n1", "u1", "Four Roads, Salem"), P("n2", "u2", "Four roads, Salem"), P("n3", "u1", "My home"), P("n4", "u5", "School road"), P("n5", "u1", "Lake", now - 5 * N.HOUR), P("n6", "u1", "Lake", audience="circle"), P("n7", "u6", "Fort Kochi"), P("n8", "u1", "Lalbagh, Bengaluru")]); db.commit()
    j = client.get("/near/now", headers=people["usr_riya"]).json()
    assert [x["id"] for p in j["places"] for x in p["posts"] if x["id"] not in ("n1", "n2")] == []; assert [(p["place"], p["count"]) for p in j["places"]][0][1] == 2 and j["total"] == 2 and "at" not in j["places"][0]      # home, a minor, old, private and another town stay out; no point while the gate is shut

def test_cart(client, people, on, told):
    s, b, far = people["u1"], people["u2"], people["u6"]; body = {"what": "Fresh fish", "place": "Gandhi Road", "minutes": 60, "lat": 11.6, "lng": 78.1}
    assert client.put("/me/cart", headers=s, json={**body, "place": "my home"}).status_code == 422 and client.put("/me/cart", headers=people["u5"], json=body).status_code == 403
    v = client.put("/me/cart", headers=s, json=body).json(); assert v["on"] and "lat" not in v["cart"]      # the place gate is shut: only the street
    with SessionLocal() as db: assert "lat" not in db.get(M.KV, ("carthere", "u1")).value
    assert [x["id"] for x in client.get("/carts/near", headers=b).json()["items"]] == ["u1"] and client.get("/carts/near", headers=far).json()["items"] == []
    assert client.put("/carts/u1/tell", headers=b, json={"on": True}).json() == {"on": True} and client.post("/me/cart/off", headers=s).json() == {"on": False}
    assert client.get("/carts/near", headers=b).json()["items"] == []; client.put("/me/cart", headers=s, json=body); assert [t[0] for t in told] == ["u2"]
    client.post("/me/cart/off", headers=s); client.put("/me/cart", headers=s, json=body); assert len(told) == 1      # once a day
    from app.near_now import sweep
    with SessionLocal() as db:
        r = db.get(M.KV, ("carthere", "u1")); r.value = {**r.value, "until": 5}; db.commit(); assert sweep(db) == 1; db.expire_all(); assert "place" not in db.get(M.KV, ("carthere", "u1")).value


# ---------------------------------------------------------------- 19 cuts, 20 blood
def test_cuts(client, people, on, told):
    ids = ["usr_riya", "u1", "u2", "u3"]; put = lambda i: client.put("/town/cuts", headers=people[i], json={"kind": "power", "area": "Cherry Road"}).json()["items"][0]  # noqa: E731
    assert client.put("/town/cuts", headers=people["u1"], json={"kind": "power", "area": "Door 12, Cherry Road"}).status_code == 422
    assert put(ids[0])["people"] is None and put(ids[1])["few"] is True; assert put(ids[2])["people"] == 3 and put(ids[3])["people"] == 4
    back = lambda i: client.post("/town/cuts/back", headers=people[i], json={"kind": "power"}).json()["items"][0]["back"]  # noqa: E731
    assert [back(i) for i in ids[:3]] == [False, False, True] and [t[0] for t in told] == ["u3"]
    assert client.post("/town/cuts/back", headers=people["u4"], json={"kind": "water"}).status_code == 404

def test_blood_groups():
    assert T.gives("O-", "AB+") and T.gives("O+", "B+") and T.gives("A+", "AB+") and not T.gives("A+", "A-") and not T.gives("B+", "A+") and not T.gives("AB+", "O+")

def test_blood(client, people, admin, on, told):
    r, d, no = people["usr_riya"], people["u1"], people["u2"]; need = {"group": "B+", "units": 2, "hospital": "Government Hospital, Salem", "by": "tomorrow morning", "phone": "+91 98765 43210"}
    assert client.post("/blood", headers=r, json=need).status_code == 409      # nobody is named: not open
    assert client.put("/admin/blood", headers=admin, json={"checkers": ["usr_riya"], "reason": "test"}).status_code == 422
    with SessionLocal() as db: aid = db.scalar(select(M.User.id).where(M.User.email == "admin@vibeloop.app"))
    assert client.get("/admin/blood/requests", headers=admin).status_code == 403      # staff, but not named
    assert client.put("/admin/blood", headers=admin, json={"checkers": [aid], "reason": "named by the owner"}).json()["open"]
    client.put("/me/blood", headers=d, json={"group": "O+"}); client.put("/me/blood", headers=no, json={"group": "A+"}); client.put("/me/blood", headers=people["u3"], json={"group": "B+", "lastGiven": N.today()})
    with SessionLocal() as db: assert "O+" not in json.dumps(db.get(M.KV, ("blooddonor", "u1")).value)
    assert client.post("/blood", headers=r, json={**need, "by": "will pay 5000 rs"}).status_code == 422
    q = client.post("/blood", headers=r, json=need).json(); assert q["state"] == "waiting" and client.get("/blood", headers=d).json()["items"] == []
    told.clear(); assert client.post(f"/admin/blood/requests/{q['id']}", headers=admin, json={"ok": True, "note": "Phoned the ward"}).json()["asked"] == 1
    assert {t[0] for t in told} == {"usr_riya", "u1"}      # A+ can't give, u3 gave today
    seen = client.get("/blood", headers=d).json()["items"][0]; assert "phone" not in seen and "98765" not in json.dumps(seen)
    assert client.post(f"/blood/{q['id']}/yes", headers=no).status_code == 404
    assert client.post(f"/blood/{q['id']}/yes", headers=d).json()["phone"] == "+919876543210" and client.get("/blood", headers=r).json()["items"][0]["donors"][0]["id"] in ("u1", "me")
    assert client.post(f"/admin/blood/requests/{q['id']}", headers=admin, json={"ok": False, "note": "again"}).status_code == 409


# ---------------------------------------------------------------- 4 plan in one chat
@pytest.mark.parametrize("text,to,when,people_,each", [
    ("@RAJI plan Ooty on Saturday, 4 people, 2000 each", "Ooty", "2026-12-26", 4, 2000), ("raji plan a trip to Yercaud tomorrow from Salem", "Yercaud", "2026-12-25", None, None),
    ("plan Kodaikanal 3 jan for 6, rs 12,000 total", "Kodaikanal", "2027-01-03", 6, 2000), ("@raji plan movie night", "movie night", None, None, None)])
def test_reading_the_line(text, to, when, people_, each):
    x = G.read(text, date(2026, 12, 24)); assert (x["to"], x["when"], x["people"], x["each"]) == (to, when, people_, each)

def test_plan(client, people, on, told):
    with SessionLocal() as db: c = M.Conv(title="Gang", group=True, members=["usr_riya", "u1", "u2"], created_by="usr_riya"); db.add(c); db.commit(); cid = c.id
    r, a, k = (people[i] for i in ("usr_riya", "u1", "u2"))
    assert client.post(f"/conv/{cid}/plan", headers=people["u3"], json={"text": "@RAJI plan Ooty"}).status_code == 404 and client.post(f"/conv/{cid}/plan", headers=r, json={"text": "hello everybody"}).status_code == 422
    p = client.post(f"/conv/{cid}/plan", headers=r, json={"text": "@RAJI plan Ooty on Saturday, 3 people, 2000 each"}).json()["plan"]
    assert p["title"] == "Ooty" and p["total"] == 6000 and p["each"] == 2000 and p["estimate"] and not p["ready"] and len(told) == 2
    assert client.post(f"/conv/{cid}/plan", headers=a, json={"text": "@RAJI plan Goa"}).status_code == 409
    client.put(f"/conv/{cid}/plan/agree", headers=a, json={"v": 1, "yes": True}); assert client.put(f"/conv/{cid}/plan/agree", headers=k, json={"v": 1, "yes": False, "note": "Sunday is better"}).json()["plan"]["changes"][0]["note"] == "Sunday is better"
    p = client.put(f"/conv/{cid}/plan", headers=a, json={"v": 1, "costs": [{"what": "Bus", "amount": 1000}]}).json()["plan"]; assert p["v"] == 2 and len(p["yes"]) == 1 and p["each"] == 334      # asked again, rounded up
    assert client.put(f"/conv/{cid}/plan/agree", headers=k, json={"v": 1, "yes": True}).status_code == 409
    for h in (r, k): p = client.put(f"/conv/{cid}/plan/agree", headers=h, json={"v": 2, "yes": True}).json()["plan"]
    assert p["ready"]; t = p["tasks"][0]["id"]; assert client.put(f"/conv/{cid}/plan/tasks/{t}", headers=a, json={"mine": True}).json()["plan"]["ready"] and client.put(f"/conv/{cid}/plan/tasks/{t}", headers=k, json={"mine": True}).status_code == 409
    with SessionLocal() as db: G.forget(db, "u1"); db.commit(); assert "u1" not in json.dumps(db.get(M.KV, ("chatplan", cid)).value)
    no, yes = client.delete(f"/conv/{cid}/plan", headers=k), client.delete(f"/conv/{cid}/plan", headers=r)
    assert no.status_code == 403 and yes.json() == {"plan": None}


# ---------------------------------------------------------------- 7 care, 21 story book
def test_elder_care(client, people, on, told, monkeypatch):
    from app import family_care as F
    from datetime import datetime
    e, k = people["u4"], people["u2"]; friends("u4", "u2")
    assert client.put("/me/elder/care", headers=e, json={"watchers": ["u1"]}).status_code == 404 and client.put("/me/elder/care", headers=e, json={"meds": [{"name": "BP tablet", "times": ["8am"]}]}).status_code == 422
    c = client.put("/me/elder/care", headers=e, json={"meds": [{"name": "BP tablet", "times": ["08:00", "20:00"]}], "watchers": ["u2"], "tellLate": True}).json(); mid = c["meds"][0]["id"]
    with SessionLocal() as db: r = db.get(M.KV, ("eldercare", "u4")); assert "BP tablet" not in json.dumps(r.value); r.value = {**r.value, "since": 0}; db.commit()
    seen = client.get("/family/elders", headers=k).json()["items"][0]; assert "BP" not in json.dumps(seen) and [x["time"] for x in seen["today"]] == ["08:00", "20:00"]
    assert client.get("/family/elders", headers=people["u1"]).json()["items"] == []
    client.post("/me/elder/home", headers=e); client.post("/me/elder/home", headers=e); assert [t[1] for t in told if "home" in t[1]] == ["Zoya Khan reached home"]
    d = date.fromisoformat(N.today()); at = lambda h, m: monkeypatch.setattr(F, "_now", lambda: datetime(d.year, d.month, d.day, h, m))  # noqa: E731
    with SessionLocal() as db:
        told.clear(); at(8, 30); F.sweep(db, True); assert not told; at(8, 50); F.sweep(db, True); F.sweep(db, True); assert [t[0] for t in told] == ["u2"] and "BP" not in str(told)      # once, without the name
    client.post("/me/elder/took", headers=e, json={"medId": mid, "time": "20:00"})
    with SessionLocal() as db: told.clear(); at(20, 50); F.sweep(db, True); assert not told; F.forget(db, "u2"); db.commit(); assert db.get(M.KV, ("eldercare", "u4")).value["watchers"] == []

def test_story_book(client, people, admin, on, told):
    e, k = people["u4"], people["u2"]; friends("u4", "u2")
    s = client.put("/me/story", headers=e, json={"on": True, "family": ["u2"]}).json(); assert [x["n"] for x in s["open"]] == [1]
    assert client.put("/me/story/pages/2", headers=e, json={"text": "early"}).status_code == 404 and client.put("/me/story/pages/1", headers=e, json={}).status_code == 422
    client.put("/me/story/pages/1", headers=e, json={"text": "A small house by the river"})
    with SessionLocal() as db: assert "river" not in json.dumps(db.get(M.KV, ("storypage", "u4:1")).value)
    assert client.get("/story/u4", headers=k).json()["pages"][0]["text"] == "A small house by the river" and client.get("/story/u4", headers=people["u1"]).status_code == 404
    assert client.get("/me/story", headers=k).json()["books"][0]["id"] == "u4"; client.put("/me/story", headers=e, json={"family": []}); assert client.get("/story/u4", headers=k).status_code == 404
    client.delete("/me/story/pages/1", headers=e); assert client.get("/me/story", headers=e).json()["pages"] == []
    assert client.put("/admin/story-questions", headers=admin, json={"items": ["What did you dream of?"], "reason": "shorter"}).json()["items"] == ["What did you dream of?"]


# ---------------------------------------------------------------- 9 pairs, 10 capsule
def test_skill_pairs(client, people, on):
    from app.addons.routes_addons_b3 import SkillListing as L
    with SessionLocal() as db: db.add_all([L(user_id="usr_riya", teach="Guitar", learn="Tailoring", note=""), L(user_id="u1", teach="tailoring", learn="guitar", note=""), L(user_id="u2", teach="Tailoring", learn="Cooking", note=""), L(user_id="u5", teach="Tailoring", learn="Guitar", note="")]); db.commit()
    j = client.get("/skills/pairs", headers=people["usr_riya"]).json(); assert len(j["pairs"]) == 1 and j["pairs"][0]["sameTown"] and client.get("/skills/pairs", headers=people["u5"]).status_code == 403

def test_capsule_for_two(client, people, on, told):
    a, b = people["usr_riya"], people["u1"]; body = {"withId": "u1", "title": "Our first trip", "text": "I was so happy", "openAt": M.now_ms() + 2 * N.HOUR, "place": "Marina Beach"}
    assert client.post("/me/capsule-pairs", headers=a, json=body).status_code == 404; friends("usr_riya", "u1")
    k = client.post("/me/capsule-pairs", headers=a, json=body).json()["id"]; assert "happy" not in client.get("/me/capsule-pairs", headers=b).text
    assert client.post(f"/capsule-pairs/{k}/answer", headers=a, json={"yes": True}).status_code == 409; client.post(f"/capsule-pairs/{k}/answer", headers=b, json={"yes": True, "text": "Me too"})
    assert client.post(f"/capsule-pairs/{k}/here", headers=a).status_code == 409 and client.post(f"/capsule-pairs/{k}/here", headers=people["u2"]).status_code == 404
    with SessionLocal() as db: r = db.get(M.KV, ("cappair", k)); r.value = {**r.value, "openAt": M.now_ms() - 5}; db.commit()
    one = client.post(f"/capsule-pairs/{k}/here", headers=a).json(); assert one["state"] == "closed" and "words" not in one
    two = client.post(f"/capsule-pairs/{k}/here", headers=b).json(); assert two["state"] == "open" and [w["text"] for w in two["words"]] == ["I was so happy", "Me too"]


def test_capsule_for_friends(client, people, on, told):
    """The social engines, 26 Dec (features.capsuleGather, OFF): up to five, open when enough are there, or after a wait."""
    a, b, c = people["usr_riya"], people["u1"], people["u2"]; friends("usr_riya", "u1"); friends("usr_riya", "u2"); friends("u1", "u2")
    body = {"withId": "u1", "withIds": ["u2"], "need": 3, "way": "gather", "title": "Our summer", "text": "Best day", "openAt": M.now_ms()}
    assert client.post("/me/capsule-pairs", headers=a, json=body).status_code == 422      # OFF: a capsule for two, with a day
    on.add("capsuleGather")
    assert client.post("/me/capsule-pairs", headers=a, json={**body, "need": 4}).status_code == 422
    r = client.post("/me/capsule-pairs", headers=a, json=body); assert r.status_code == 200, r.text; k = r.json()["id"]
    see = lambda h: next(x for x in client.get("/me/capsule-pairs", headers=h).json()["items"] if x["id"] == k); press = lambda h: client.post(f"/capsule-pairs/{k}/here", headers=h)
    assert see(c)["state"] == "asked" and "Best day" not in client.get("/me/capsule-pairs", headers=c).text and press(c).status_code == 409
    for h, t in ((b, "Mine too"), (c, "")): assert client.post(f"/capsule-pairs/{k}/answer", headers=h, json={"yes": True, "text": t}).status_code == 200
    assert client.post(f"/capsule-pairs/{k}/answer", headers=b, json={"yes": True}).status_code == 409
    assert press(a).json()["state"] == "closed" and press(b).json()["state"] == "closed"; assert [p["here"] for p in see(c)["people"]] == [True, True, False]
    last = press(c).json(); assert last["state"] == "open" and [w["text"] for w in last["words"]] == ["Best day", "Mine too"]
    w = client.post("/me/capsule-pairs", headers=a, json={**body, "way": "wait", "need": 2, "openAt": M.now_ms() + 2 * N.HOUR}).json()["id"]; client.post(f"/capsule-pairs/{w}/answer", headers=b, json={"yes": True})
    with SessionLocal() as db: x = db.get(M.KV, ("cappair", w)); x.value = {**x.value, "openAt": M.now_ms() - 5}; db.commit()
    assert next(x for x in client.get("/me/capsule-pairs", headers=b).json()["items"] if x["id"] == w)["state"] == "open"
    assert client.delete(f"/capsule-pairs/{k}", headers=c).status_code == 200 and client.get("/me/capsule-pairs", headers=a).text.count("Our summer") == 2      # c only leaves it
    with SessionLocal() as db:
        from app.pairs_more import forget
        assert "'u2'" not in str(db.get(M.KV, ("cappair", k)).value); forget(db, "usr_riya"); db.commit(); assert db.get(M.KV, ("cappair", k)) is None


# ---------------------------------------------------------------- 5, 6, 13, 14, 15, 17
def _post(i="v1", by="usr_riya", **k):
    with SessionLocal() as db: db.add(M.Post(id=i, author_id=by, kind="thought", text=k.pop("text", "New cotton sarees today"), **k)); db.commit()
    return i

def test_voices(client, people, on):
    p = _post(media_url="/media/abc.mp4", media_kind="video")
    with SessionLocal() as db: db.add(M.MediaFile(id="dubfile1", owner_id="usr_riya", mime="audio/mp4", size=5, kind="audio", scan_status="clean", name="d")); db.add(M.KV(ns="vdub", key=p, value={"status": "done", "lang": "en", "file": "/media/dubfile1.m4a", "src": "/media/abc.mp4", "by": "usr_riya", "lines": [{"at": 0, "until": 2, "said": "x", "dubbed": "New sarees"}]})); db.commit()
    assert client.put(f"/posts/{p}/voices/en", headers=people["u1"], json={"checked": True}).status_code == 404 and client.put(f"/posts/{p}/voices/en", headers=people["usr_riya"], json={"checked": False}).status_code == 422
    assert client.get(f"/posts/{p}/voices", headers=people["u1"]).json()["items"] == []; client.put(f"/posts/{p}/voices/en", headers=people["usr_riya"], json={"checked": True})
    v = client.get(f"/posts/{p}/voices", headers=people["u1"]).json()["items"]; assert v[0]["label"] == "Translated voice" and v[0]["lines"][0]["text"] == "New sarees"
    client.delete(f"/posts/{p}/voices/en", headers=people["usr_riya"]); assert client.get(f"/posts/{p}/voices", headers=people["u1"]).json()["items"] == []

def test_buy_from_the_video(client, people, on):
    with SessionLocal() as db: db.add(M.Product(id="pr1", creator_id="usr_riya", title="Cotton saree", price=900, kind="physical", active=True)); db.commit()
    p = _post(canvas={"products": ["pr1"]}); j = client.get(f"/posts/{p}/buy", headers=people["u1"]).json(); assert j["items"][0]["id"] == "pr1" and j["canOrder"] is False and j["canAsk"]
    assert client.post(f"/posts/{p}/ask-shop", headers=people["u1"], json={"text": "Is blue there?", "productId": "nope"}).status_code == 404
    c = client.post(f"/posts/{p}/ask-shop", headers=people["u1"], json={"text": "Is blue there?", "productId": "pr1", "second": 75}).json()["convId"]
    with SessionLocal() as db: assert db.scalar(select(M.ChatMsg.text).where(M.ChatMsg.conv_id == c).order_by(M.ChatMsg.at.desc()).limit(1)) == "About Cotton saree at 1:15: Is blue there?"

def test_captions_checked_one_by_one(client, people, on, monkeypatch):
    p, r = _post(), people["usr_riya"]; assert client.post(f"/posts/{p}/captions/draft", headers=r, json={"langs": ["ta"]}).status_code == 503      # no engine here: said, not hidden
    from app import local_ai
    monkeypatch.setattr(local_ai, "translate_text", lambda t, l, source="auto": {"text": f"{l}:{t}"}); d = client.post(f"/posts/{p}/captions/draft", headers=r, json={"langs": ["ta", "hi"]}).json()
    assert [x["lang"] for x in client.get(f"/posts/{p}/caption-langs", headers=r).json()["items"] if x["draft"]] == ["ta", "hi"] and client.get(f"/posts/{p}/caption-langs", headers=people["u1"]).status_code == 404      # what the page reads first
    assert [x["draft"] for x in d["items"][:2]] == [True, True]; from app.post_extras import shown
    def seen():
        with SessionLocal() as db: u = db.get(M.User, "u1"); u.settings = {**(u.settings or {}), "lang": "ta"}; db.commit(); return shown(db, u, db.get(M.Post, p), db.get(M.KV, ("postx", p)).value).get("captionShown")
    assert seen() is None; client.put(f"/posts/{p}/captions/ta", headers=r, json={"text": "புது சேலை", "ok": True}); assert seen() == "புது சேலை"
    assert client.put(f"/posts/{p}/captions/ta", headers=people["u1"], json={"text": "x", "ok": True}).status_code == 404

def test_best_time(client, people, on):
    r = people["usr_riya"]; j = client.get("/me/post-times", headers=r).json(); assert j["enough"] is False and j["hours"] == []
    _post("b1"); day = (M.now_ms() + 19_800_000) // N.DAY * N.DAY - 19_800_000 - N.DAY
    with SessionLocal() as db:
        for n in range(12): u = db.get(M.User, f"m{n}"); u.city = " salem "; db.add(M.PostReaction(user_id=u.id, post_id="b1", key="love", at=day + 19 * N.HOUR + n))
        db.commit()
    from app import near_base
    old = near_base.count; near_base.count = lambda db, u, path, d, lo, hi: 10 if path.endswith("bestTimeLeast") else old(db, u, path, d, lo, hi)
    try: j = client.get("/me/post-times", headers=r).json()
    finally: near_base.count = old
    assert j["hours"][0]["hour"] == 19 and j["hours"][0]["next"] > M.now_ms() and "12" not in json.dumps(j["hours"][0]["level"])

def test_shop_words(client, people, on):
    p, r, a = _post(), people["usr_riya"], people["u1"]
    assert client.put("/me/shop-words", headers=r, json={"on": True, "words": [{"word": "PRICE", "answer": "From 900"}, {"word": "price", "answer": "x y"}]}).status_code == 422
    client.put("/me/shop-words", headers=r, json={"on": True, "words": [{"word": "PRICE", "answer": "Sarees start at 900"}]})
    for t in ("nice pictures", "price please", "PRICE?"): client.post(f"/posts/{p}/comments", headers=a, json={"text": t})
    with SessionLocal() as db: assert db.scalars(select(M.ChatMsg.text).where(M.ChatMsg.sender == "usr_riya", M.ChatMsg.text == "Sarees start at 900")).all() == ["Sarees start at 900"]      # one chat, however often
    assert client.get("/me/shop-words", headers=r).json()["opened"] == 1

def test_wa_button(client, people, on):
    r, a = people["usr_riya"], people["u1"]; b = client.put("/me/wa-button", headers=r, json={"phone": "98765 43210", "text": "Hello shop"}).json()["button"]; assert b["taps"] == 0 and b["last4"] == "3210"
    seen = client.get("/users/usr_riya/wa-button", headers=a).json()["button"]; assert set(seen) == {"path"}; g = client.get(seen["path"], follow_redirects=False); assert g.headers["location"].startswith("https://wa.me/919876543210")
    assert client.get("/me/wa-button", headers=r).json()["button"]["taps"] == 1; client.delete("/me/wa-button", headers=r); assert client.get(seen["path"], follow_redirects=False).status_code == 404


# ---------------------------------------------------------------- 11, 12 other apps
from app.cross_post import _mark  # noqa: E402
class Net:
    """Answers in the place of the real services."""
    def __init__(self): self.calls, self.say = [], {}
    def __call__(self, method, url, **kw):
        self.calls.append((method, url, kw))
        for part, a in self.say.items():
            if part in url:
                if isinstance(a, Exception): raise a
                return {"_headers": {}, **(a(kw) if callable(a) else a)}
        raise AssertionError(url.split("?")[0])

@pytest.fixture()
def net(monkeypatch): n = Net(); monkeypatch.setattr(X, "ask", n); monkeypatch.setattr("app.config.PUBLIC_API_URL", "https://api.example.test"); return n

def _keys(client, admin, svc, **k): r = client.put("/admin/cross", headers=admin, json={"svc": svc, "clientId": "app-1", "secret": "very-secret-value", "reason": "test", **k}); assert r.status_code == 200 and "very-secret-value" not in r.text

def _telegram(client, h, net):
    s = client.get("/me/cross/telegram/start", headers=h).json(); net.say = {"getChatMember": {"result": {"status": "administrator", "can_post_messages": True}}, "getChat": {"result": {"id": -100, "type": "channel", "title": "Riya Shop", "username": "riyashop", "description": "hi"}}, "getMe": {"result": {"id": 7}}}
    assert client.post("/me/cross/telegram/check", headers=h, json={"channel": "@riyashop"}).status_code == 409      # the code is not there: not proved
    net.say["getChat"] = {"result": {"id": -100, "type": "channel", "title": "Riya Shop", "username": "riyashop", "description": f"hi {s['code']}"}}; net.say = {k: net.say[k] for k in ("getChatMember", "getChat", "getMe")}
    return client.post("/me/cross/telegram/check", headers=h, json={"channel": "@riyashop"}).json()

def _run():
    from app.cross_post import run
    with SessionLocal() as db: return run(db)

def test_telegram_from_start_to_sent(client, people, admin, on, net, told):
    r = people["usr_riya"]; p = _post(); assert client.get("/me/cross/telegram/start", headers=r).status_code == 409      # no keys: not connected, and said so
    _keys(client, admin, "telegram", bot="LoopVibPostBot"); t = next(a for a in _telegram(client, r, net)["apps"] if a["id"] == "telegram"); assert t["linked"] and t["account"] == "Riya Shop"
    assert client.post(f"/posts/{p}/cross", headers=people["u1"], json={"to": ["telegram"]}).status_code == 404
    job = lambda: next(a for a in client.get(f"/posts/{p}/cross", headers=r).json()["apps"] if a["id"] == "telegram")["job"]  # noqa: E731
    for _ in range(2): assert client.post(f"/posts/{p}/cross", headers=r, json={"to": ["telegram"]}).status_code == 200
    assert job()["state"] == "waiting"; net.say = {"sendMessage": X.Refused("busy", again=True)}; _run(); assert job()["state"] == "waiting" and job()["why"] == "busy" and _run() == 0      # waits before it tries again
    with SessionLocal() as db: j = db.get(M.KV, ("crossJob", f"{p}:telegram:{_mark('telegram', '-100')}")); j.value = {**j.value, "next": 0}; db.commit()
    net.say = {"sendMessage": {"result": {"message_id": 5}}}; _run(); assert job()["state"] == "sent" and job()["url"] == "https://t.me/riyashop/5" and f"/p/{p}" in net.calls[-1][2]["json"]["text"]
    for i in ("w2", "w3"): _post(i)
    assert client.post("/posts/w2/cross", headers=r, json={"to": ["telegram"]}).status_code == 200 and client.post("/posts/w3/cross", headers=r, json={"to": ["telegram"]}).status_code == 429      # two a day
    client.delete("/me/cross/telegram", headers=r); assert _run() == 0
    a = client.get("/admin/cross", headers=admin).json()["apps"][0]; assert a["secretSet"] and a["sent7"] == 1 and a["failed7"] == 1

def test_post_that_is_not_public_any_more_never_goes(client, people, admin, on, net):
    r = people["usr_riya"]; p = _post(); _keys(client, admin, "telegram"); _telegram(client, r, net); client.post(f"/posts/{p}/cross", headers=r, json={"to": ["telegram"]})
    with SessionLocal() as db: db.get(M.Post, p).audience = "circle"; db.commit()
    n = len(net.calls); _run(); assert len(net.calls) == n
    with SessionLocal() as db: assert db.get(M.KV, ("crossJob", f"{p}:telegram:{_mark('telegram', '-100')}")).value["state"] == "failed"

def test_instagram_page_link_inbox_and_reply(client, people, admin, on, net, told, monkeypatch):
    r = people["usr_riya"]; _keys(client, admin, "instagram"); s = client.get("/me/cross/instagram/start", headers=r).json()["url"]; st = s.split("state=")[1].split("&")[0]
    net.say = {"/oauth/access_token": {"access_token": "TOKEN-A", "expires_in": 5000000}, "/me/accounts": {"data": [{"id": "pg", "name": "Shop", "access_token": "TOKEN-P", "instagram_business_account": {"id": "ig1", "username": "riyashop"}}]}, "/me": {"id": "fb-7"}}
    assert client.get("/cross/facebook/back", params={"state": st, "code": "c1"}).status_code == 400; assert client.get("/cross/instagram/back", params={"state": st, "code": "c1"}).json()["ok"] and client.get("/cross/instagram/back", params={"state": st, "code": "c1"}).status_code == 400      # once
    with SessionLocal() as db: assert "TOKEN" not in json.dumps(db.get(M.KV, ("crossLink", "usr_riya:instagram")).value)
    p = _post(); assert client.post(f"/posts/{p}/cross", headers=r, json={"to": ["instagram"]}).status_code == 422      # words only
    q = _post("i2", media_url="https://cdn.example.test/a.jpg", media_kind="image"); client.post(f"/posts/{q}/cross", headers=r, json={"to": ["instagram"], "text": "Hello"})
    net.say = {"/media_publish": {"id": "99"}, "/ig1/media": {"id": "c9"}, "/c9": {"status_code": "FINISHED"}, "/99/comments": {"data": [{"id": "k1", "username": "anu", "text": "Price?", "timestamp": "2026-12-26T10:00:00+0000"}]}, "/99": {"permalink": "https://www.instagram.com/p/x"},
               "/conversations": {"data": [{"messages": {"data": [{"from": {"id": "55", "username": "bala"}, "message": "Open today?", "created_time": "2026-12-26T11:00:00+0000"}]}}]}, "/k1/replies": {"id": "z"}}
    _run(); box = client.get("/me/cross/inbox", headers=r).json(); assert [(i["app"], i["kind"], i["by"]) for i in box["items"]] == [("instagram", "message", "@bala"), ("instagram", "comment", "@anu")]
    with SessionLocal() as db: assert not [k for k in db.scalars(select(M.KV)) if "Open today?" in json.dumps(k.value)]      # read, not stored
    assert client.post("/me/cross/inbox/reply", headers=r, json={"svc": "instagram", "kind": "comment", "id": "k1", "text": "From 900"}).json() == {"sent": True} and client.post("/me/cross/inbox/reply", headers=r, json={"svc": "instagram", "kind": "comment", "id": "../me", "text": "x"}).status_code == 422
    n = len(net.calls); assert client.post("/me/cross/inbox/draft", headers=r, json={"text": "Open today?"}).json()["text"] and len(net.calls) == n      # a draft sends nothing
    net.say = {"/99/comments": X.Refused("busy", again=True)}; assert client.get("/me/cross/inbox", headers=r).json()["notRead"] == [{"app": "instagram", "why": "busy"}]

def test_caption_keeps_the_link(): w = X.words("threads", "a" * 900, "https://x.test/p/1"); assert len(w) <= 500 and w.endswith("https://x.test/p/1")

def test_a_refusal_never_names_the_token(monkeypatch):
    import httpx
    monkeypatch.setattr(X.httpx, "request", lambda *a, **k: (_ for _ in ()).throw(httpx.ConnectError("https://api.telegram.org/botSECRET/x")))
    with pytest.raises(X.Refused) as e: X.ask("GET", "https://api.telegram.org/botSECRET/x")
    assert "SECRET" not in str(e.value) and e.value.again and e.value.__cause__ is None


# ---------------------------------------------------------------- 16 repost with credit
def test_repost_with_credit(client, people, admin, on, told):
    p = _post(by="u1"); ask = {"postId": p, "account": "u3", "line": "Look at this"}; assert client.post("/admin/credit-reposts/ask", headers=admin, json=ask).status_code == 422
    client.put("/admin/credit-reposts", headers=admin, json={"accounts": ["@meera.learns"], "reason": "our own account"}); assert client.post("/admin/credit-reposts/ask", headers=people["usr_riya"], json=ask).status_code == 403
    assert client.post("/admin/credit-reposts/ask", headers=admin, json=ask).json()["state"] == "asked" and client.post(f"/me/credit-asks/{p}", headers=people["u2"], json={"yes": True}).status_code == 404
    rp = client.post(f"/me/credit-asks/{p}", headers=people["u1"], json={"yes": True}).json()["repost"]; assert rp == client.post(f"/me/credit-asks/{p}", headers=people["u1"], json={"yes": True}).json()["repost"]
    o = client.get(f"/posts/{rp}/repost-of", headers=people["usr_riya"]).json(); assert o["author"]["id"] == "u1"
    assert client.post(f"/posts/{p}/repost", headers=people["u2"], json={}).status_code == 403      # the yes was for that account only
    assert client.post(f"/me/credit-asks/{p}", headers=people["u1"], json={"yes": False}).json()["state"] == "back" and client.get(f"/posts/{rp}/repost-of", headers=people["usr_riya"]).status_code == 404


# ---------------------------------------------------------------- leaving
def test_everything_goes_with_the_account(client, people, on, told):
    r = people["usr_riya"]; client.put("/town/ask/me", headers=r, json={"on": True}); client.post("/town/ask", headers=r, json={"text": "Anything good today?"}); client.put("/me/cart", headers=r, json={"what": "Fish", "place": "Gandhi Road", "minutes": 60})
    client.put("/me/blood", headers=r, json={"group": "O+"}); client.put("/town/cuts", headers=r, json={"kind": "water", "area": "Cherry Road"}); client.put("/me/story", headers=r, json={"on": True})
    from app import erase_extra as E
    with SessionLocal() as db: E.run(db, "usr_riya"); db.commit(); left = [(k.ns, k.key) for k in db.scalars(select(M.KV).where(M.KV.ns.in_(["townask", "townaskme", "townaskday", "carthere", "blooddonor", "areacut", "areacutday", "storybook"])))]; assert left == []


@pytest.mark.parametrize("url", ["http://graph.facebook.com/x", "https://graph.facebook.com.evil.in/x", "https://graph.facebook.com@evil.in/x", "https://169.254.169.254/latest", "file:///etc/passwd", "https://evil.in\\@graph.facebook.com/x"])
def test_only_the_five_services_are_called(monkeypatch, url):
    monkeypatch.setattr(X.httpx, "request", lambda *a, **k: pytest.fail("asked"))
    with pytest.raises(X.Refused): X.ask("GET", url)

@pytest.mark.parametrize("bad", ["../me", "a/b", "1?x=2", "a#b", "", "..", "1\n", "a b", "@x"])
def test_an_id_cannot_change_the_address(bad):
    with pytest.raises(X.Refused): X.part(bad)
    assert X.part(-100123) == "-100123" and X.part("178_99") == "178_99" and X.part("12:Ab-c_9") == "12:Ab-c_9"

def test_plan_line_with_many_spaces_is_quick():
    import time
    a = time.monotonic(); G.read("raji plan " + " " * 60_000 + "1" + "\t" * 60_000 + "x", date(2026, 12, 26)); assert time.monotonic() - a < 1
    assert G.CALL.match(G.flat("  @RAJI   plan   a trip to  Ooty")) and G.read("@RAJI  plan  Ooty  for 4  people", date(2026, 12, 26))["people"] == 4
