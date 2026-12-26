"""The second batch of engines (engines26.py): free draws, the story map, street problems, the town wall, the game maker, resting heavy parts, what-if and rules in plain words. All OFF."""
import datetime as dt, hashlib, secrets
import pytest
from sqlalchemy import select
from app import engines26 as E, fair_draw as FD, feature_registry as FR, if_then as IT, models as M, near_base as N, stock_ahead as SA, step_down as SD, street_issues as SI, town_mural as TW
from app.cache import cache
from app.config_resolver import BASE, resolve
from app.db import SessionLocal
from tests.conftest import login

B2 = ("fairDraw", "pathStats", "loopPaths", "streetIssues", "townWall", "gameMaker", "chatGames", "stepDown", "whatIf", "ifThen")
sha = lambda s: hashlib.sha256(s.encode()).hexdigest()
word = lambda: secrets.token_hex(16)


@pytest.fixture()
def told(monkeypatch):
    out = []; monkeypatch.setattr(N, "tell", lambda uid, title, body, route, params=None: out.append((uid, title, body, route))); return out

@pytest.fixture()
def on(client, monkeypatch):
    for k in B2: monkeypatch.setitem(BASE["features"], k, True)
    cache.clear(); yield; cache.clear()

@pytest.fixture()
def people(client):
    """Riya, u1, u2 and u3: adults of Salem. u5 is 15; u6 lives in Kochi."""
    with SessionLocal() as db:
        for i, y in (("usr_riya", 1990), ("u1", 1991), ("u2", 1992), ("u3", 1993), ("u5", 2011), ("u6", 1990)):
            u = db.get(M.User, i); u.city, u.state, u.profile = ("Kochi" if i == "u6" else "Salem"), ("KL" if i == "u6" else "TN"), {**(u.profile or {}), "birthDate": f"{y}-05-05"}
        db.commit()
    return {i: login(client, "riya@vibeloop.app" if i == "usr_riya" else f"{i}@demo.vibeloop.app") for i in ("usr_riya", "u1", "u2", "u3", "u5", "u6")}

def ok(r): assert r.status_code == 200, r.text; return r.json()
def a_post(uid="usr_riya", text="Something nice") -> str:
    with SessionLocal() as db: p = M.Post(author_id=uid, kind="thought", text=text, audience="public"); db.add(p); db.commit(); return p.id
def kv(ns, key, **change):
    with SessionLocal() as db: r = db.get(M.KV, (ns, key)); r.value = {**r.value, **change}; db.commit(); return dict(r.value)


# ---------------------------------------------------------------- switched off: nothing answers
@pytest.mark.parametrize("path", ["/posts/p1/draw", "/street/issues", "/wall", "/games/made", "/posts/p1/choices/map"])
def test_off_says_nothing(client, riya, path): assert client.get(path, headers=riya).status_code in ((403, 404) if path.startswith("/games") else (404,))      # the games section has a gate of its own

@pytest.mark.parametrize("path", ["/admin/draws", "/admin/street/settings", "/admin/street/issues", "/admin/walls", "/admin/made-games", "/admin/step-down", "/admin/what-if/past", "/admin/if-then"])
def test_admin_pages_are_for_staff(client, riya, path): assert client.get(path, headers=riya).status_code == 403


# ---------------------------------------------------------------- free draws
def start(client, h, pid, **b): return client.put(f"/posts/{pid}/draw", headers=h, json={"prize": "A signed cricket bat", "ends": M.now_ms() + N.DAY, "free": True, **b})

def test_a_draw_can_be_checked_by_anybody_and_steered_by_nobody(client, people, on, told):
    r, pid = people["usr_riya"], a_post(); at = f"/posts/{pid}/draw"
    assert start(client, r, pid, free=False).status_code == 422 and start(client, r, pid, prize="A bat, entry fee 10").status_code == 422 and start(client, r, pid, ends=M.now_ms() + 1000).status_code == 422
    assert start(client, people["u1"], pid).status_code == 403 and start(client, people["u5"], a_post("u5")).status_code == 403
    d = ok(start(client, r, pid))["draw"]; assert d["n"] == 0 and len(d["code"]) == 64 and "secret" not in d and "number" not in d
    w = {i: word() for i in ("u1", "u2", "u3")}
    for i in w: x = ok(client.post(f"{at}/enter", headers=people[i], json={"word": w[i]}))["draw"]
    assert x["n"] == 3 and x["me"] == {"number": 3, "word": w["u3"]} and "secret" not in x and "chain" not in x
    assert ok(client.post(f"{at}/enter", headers=people["u3"], json={"word": word()}))["draw"]["n"] == 3      # once for each person
    assert client.post(f"{at}/enter", headers=r, json={"word": word()}).status_code == 403 == client.post(f"{at}/enter", headers=people["u5"], json={"word": word()}).status_code
    assert client.get(f"{at}/words", headers=r).status_code == 409 and start(client, r, pid, prize="Another thing").status_code == 409      # nothing can be read or changed before the end
    kv(FD.NS, pid, ends=M.now_ms() - 1); d = ok(client.get(at, headers=people["u6"]))["draw"]; words = ok(client.get(f"{at}/words", headers=people["u6"]))["words"]
    chain = d["code"]
    for x in words: chain = sha(f"{chain}:{x}")
    assert words == [w["u1"], w["u2"], w["u3"]] and sha(d["secret"]) == d["code"] and chain == d["chain"] and d["number"] == int(sha(f"{d['secret']}:{chain}:{d['turn']}"), 16) % 3 + 1 and d["winner"] is None
    win = ("u1", "u2", "u3")[d["number"] - 1]; other = next(i for i in w if i != win); assert (win, "You won the draw") in [(t[0], t[1]) for t in told]
    assert client.post(f"{at}/claim", headers=people[other], json={"showName": True}).status_code == 403 and client.post(f"{at}/next", headers=r).status_code == 409
    assert ok(client.get(at, headers=r))["draw"]["winner"]["id"] == win; ok(client.post(f"{at}/claim", headers=people[win], json={"showName": True}))
    assert ok(client.get(at, headers=people["u6"]))["draw"]["winner"]["id"] == win and len([t for t in told if t[1] == "You won the draw"]) == 1

def test_a_number_whose_person_left_is_passed_over_and_stays_in_the_list(client, people, on, told):
    r, pid = people["usr_riya"], a_post(); at = f"/posts/{pid}/draw"; ok(start(client, r, pid))
    for i in ("u1", "u2"): ok(client.post(f"{at}/enter", headers=people[i], json={"word": word()}))
    ok(client.delete(f"{at}/enter", headers=people["u1"])); kv(FD.NS, pid, ends=M.now_ms() - 1)
    d = ok(client.get(at, headers=r))["draw"]; assert d["number"] == 2 and all(t == {"number": 1, "turn": t["turn"], "why": "left"} for t in d["tries"])
    with SessionLocal() as db: v = db.get(M.KV, (FD.NS, pid)); v.value = {**v.value, "out": {**v.value["out"], "claimBy": M.now_ms() - 1}}; db.commit()
    d = ok(client.post(f"{at}/next", headers=r))["draw"]; assert d["number"] is None and {"number": 2, "why": "no answer"}.items() <= d["tries"][-1 if d["tries"][-1]["number"] == 2 else -2].items()

def test_every_number_wins_about_as_often():
    hits = [0] * 10
    for i in range(4000): hits[FD.number_of(f"s{i}", "c", 0, 10) - 1] += 1
    assert min(hits) > 320 and max(hits) < 480

def test_calling_off_and_staff(client, people, admin, on, told):
    r, pid = people["usr_riya"], a_post(); at = f"/posts/{pid}/draw"; ok(start(client, r, pid)); assert ok(client.delete(at, headers=r))["draw"] is None      # nobody was in it: it is simply gone
    ok(start(client, r, pid)); ok(client.post(f"{at}/enter", headers=people["u1"], json={"word": word()})); assert [x["id"] for x in ok(client.get("/admin/draws", headers=admin))["items"]] == [pid]
    ok(client.post(f"/admin/draws/{pid}/stop", headers=admin, json={"reason": "This prize is not allowed"})); d = ok(client.get(at, headers=people["u1"]))["draw"]; assert d["state"] == "off" and d["stopped"] == "Stopped by LoopVib"
    assert client.post(f"{at}/enter", headers=people["u2"], json={"word": word()}).status_code == 409
    from app.fair_draw import cards
    with SessionLocal() as db: assert cards(db, [pid], db.get(M.User, "u1"))[pid]["state"] == "off"


# ---------------------------------------------------------------- the story map
def test_which_way_people_chose_is_counted_once_and_only_for_the_creator(client, people, on):
    a, b, c = a_post(text="The door"), a_post(text="The left room"), a_post(text="The right room"); r = people["usr_riya"]
    ok(client.put(f"/posts/{a}/choices", headers=r, json={"items": [{"words": "Left", "postId": b}, {"words": "Right", "postId": c}]})); ok(client.put(f"/posts/{b}/choices", headers=r, json={"items": [{"words": "Back", "postId": a}]}))
    for i, to in (("u1", b), ("u1", c), ("u2", b), ("u3", c), ("usr_riya", b)): ok(client.post(f"/posts/{a}/choices/pick", headers=people[i], json={"postId": to}))      # the first way counts; one's own doesn't
    assert client.post(f"/posts/{a}/choices/pick", headers=people["u1"], json={"postId": "p1"}).status_code == 404 == client.get(f"/posts/{a}/choices/map", headers=people["u1"]).status_code
    rows = ok(client.get(f"/posts/{a}/choices/map", headers=r))["items"]; assert [(x["words"], x["depth"], x["people"]) for x in rows] == [("", 0, None), ("Left", 1, 2), ("Right", 1, 1), ("Back", 2, 0)] and rows[3]["back"] is True


# ---------------------------------------------------------------- street problems
def test_a_street_light_is_reported_seen_and_repaired(client, people, admin, on, told):
    r, a, b, c, far = (people[i] for i in ("usr_riya", "u1", "u2", "u3", "u6")); body = {"kind": "light", "words": "Dark since Monday", "place": "Cherry Road, near the school"}
    assert client.post("/street/issues", headers=r, json={**body, "place": "in front of my house"}).status_code == 422 and client.post("/street/issues", headers=r, json={**body, "kind": "ufo"}).status_code == 422
    i = ok(client.post("/street/issues", headers=r, json=body)); assert i["state"] == "wait" and ok(client.get("/street/issues", headers=a))["items"] == [] and client.put(f"/street/issues/{i['id']}/say", headers=a, json={"what": "here"}).status_code == 404
    ok(client.post(f"/admin/street/issues/{i['id']}", headers=admin, json={"ok": True, "note": "Clear photo, thank you"})); at = f"/street/issues/{i['id']}"
    assert client.get(at, headers=far).status_code == 404 and ok(client.get(at, headers=a))["mine"] is False      # another town doesn't see it, and nobody is named
    assert "by" not in ok(client.get(at, headers=a)); again = ok(client.post("/street/issues", headers=a, json={**body, "place": "cherry road,  NEAR the school"})); assert again["already"] and again["id"] == i["id"] and again["here"] == 2
    for h in (b, b, c): x = ok(client.put(f"{at}/say", headers=h, json={"what": "fixed"}))
    assert x["state"] == "open" and x["fixed"] == 2; x = ok(client.put(f"{at}/say", headers=a, json={"what": "fixed"})); assert x["state"] == "fixed" and (x["here"], x["fixed"]) == (1, 3) and told[-1][0] == "usr_riya"
    assert [y["id"] for y in ok(client.get("/street/issues?state=fixed", headers=r))["items"]] == [i["id"]]; ok(client.delete(at, headers=r)); assert client.get(at, headers=a).status_code == 404

def test_the_admin_chooses_the_kinds_and_whether_staff_look_first(client, people, admin, on):
    ok(client.put("/admin/street/settings", headers=admin, json={"kinds": ["water"], "review": False, "reason": "only water for now"})); r = people["usr_riya"]
    assert client.post("/street/issues", headers=r, json={"kind": "light", "place": "Cherry Road"}).status_code == 422; assert ok(client.post("/street/issues", headers=r, json={"kind": "water", "place": "Cherry Road"}))["state"] == "open"
    for k in range(4): ok(client.post("/street/issues", headers=r, json={"kind": "water", "place": f"Street number {k}"}))
    assert client.post("/street/issues", headers=r, json={"kind": "water", "place": "One more street"}).status_code == 429


# ---------------------------------------------------------------- the town wall
def wall(client, admin, **b): return ok(client.post("/admin/walls", headers=admin, json={"title": "Pongal in Salem", "state": "TN", "city": "Salem", "size": 16, "days": 3, "reason": "for the festival", **b}))["id"]

def test_a_town_draws_together(client, people, admin, on, monkeypatch):
    w = wall(client, admin); r, a, far = people["usr_riya"], people["u1"], people["u6"]; x = ok(client.get("/wall", headers=r))["wall"]; assert x["id"] == w and x["size"] == 16 and x["left"] == 10 and x["done"] == 0
    assert ok(client.get("/wall", headers=far))["wall"] is None and client.put(f"/wall/{w}", headers=far, json={"x": 0, "y": 0, "c": "a"}).status_code == 404
    ok(client.put(f"/wall/{w}", headers=r, json={"x": 3, "y": 2, "c": "c"})); t = ok(client.put(f"/wall/{w}", headers=a, json={"x": 15, "y": 15, "c": "e"})); assert t["left"] == 9
    assert ok(client.get(f"/wall/{w}/since?at={x['at']}", headers=r))["tiles"] == [[3, 2, "c"], [15, 15, "e"]] and ok(client.get(f"/wall/{w}/since?at={t['at']}", headers=r))["tiles"] == []
    assert client.put(f"/wall/{w}", headers=r, json={"x": 16, "y": 0, "c": "a"}).status_code == 422; y = ok(client.get(f"/wall/{w}", headers=r)); assert y["tiles"][2 * 16 + 3] == "c" and y["done"] == 2 and "by" not in str(y)
    assert ok(client.put(f"/wall/{w}", headers=r, json={"x": 3, "y": 2, "c": "c"}))["left"] == 9      # the same colour again costs nothing
    for k in range(9): ok(client.put(f"/wall/{w}", headers=r, json={"x": k, "y": 9, "c": "b"}))
    assert client.put(f"/wall/{w}", headers=r, json={"x": 0, "y": 10, "c": "b"}).status_code == 429
    assert ok(client.post(f"/admin/walls/{w}/wipe", headers=admin, json={"x": 0, "y": 9, "w": 1, "h": 1, "person": True, "reason": "a rude drawing"}))["wiped"] == 10      # every tile of that person, not the neighbour's
    assert ok(client.get(f"/wall/{w}", headers=a))["done"] == 1; ok(client.put(f"/admin/walls/{w}", headers=admin, json={"ends": M.now_ms() - 2 * N.DAY, "reason": "it is over"}))
    assert client.put(f"/wall/{w}", headers=a, json={"x": 1, "y": 1, "c": "a"}).status_code == 409 and [g["id"] for g in ok(client.get("/wall", headers=a))["gallery"]] == [w]
    with SessionLocal() as db: TW.sweep(db); assert not N.many(db, TW.TILE, f"{w}:")      # the picture stays, who put a tile goes


# ---------------------------------------------------------------- the game maker
GAME = {"title": "Catch the mangoes", "kind": "catch", "hero": "elephant", "thing": "mango", "bad": "stone", "look": "field", "speed": 2, "secs": 30}
def test_a_game_is_made_played_and_shared(client, people, admin, on, told):
    r, a = people["usr_riya"], people["u1"]; g = ok(client.post("/games/made", headers=r, json=GAME)); i = g["id"]; assert g["mine"] and g["asks"] == []
    assert client.post("/games/made", headers=r, json={**GAME, "hero": "/media/not-mine.jpg"}).status_code == 400 and client.post("/games/made", headers=r, json={**GAME, "kind": "quiz"}).status_code == 422
    asks = [{"q": f"What is {n} + 1?", "options": [str(n + 1), str(n + 2)], "right": 0} for n in range(3)]; assert len(ok(client.post("/games/made", headers=r, json={**GAME, "kind": "quiz", "asks": asks}))["asks"]) == 3
    assert client.post("/games/made", headers=r, json={**GAME, "kind": "quiz", "asks": [*asks[:2], {"q": "Same?", "options": ["yes", "Yes "], "right": 0}]}).status_code == 422
    x = ok(client.get(f"/games/made/{i}", headers=a)); assert x["title"] == GAME["title"] and not x["mine"]; assert ok(client.post(f"/games/made/{i}/score", headers=a, json={"points": 12}))["best"] == 12; assert ok(client.post(f"/games/made/{i}/score", headers=a, json={"points": 5}))["best"] == 12
    assert ok(client.post(f"/games/made/{i}/post", headers=r, json={"audience": "public"}))["waits"] and [y["id"] for y in ok(client.get("/admin/made-games", headers=admin))["items"]] == [i]
    ok(client.post(f"/admin/made-games/{i}", headers=admin, json={"ok": True, "note": "A nice game"})); p = ok(client.post(f"/games/made/{i}/post", headers=r, json={"audience": "public"}))["id"]
    with SessionLocal() as db: assert db.get(M.Post, p).canvas["madeGame"]["id"] == i
    ok(client.post(f"/admin/made-games/{i}", headers=admin, json={"ok": False, "note": "Shows a person"})); assert client.get(f"/games/made/{i}", headers=a).status_code == 404 and ok(client.get(f"/games/made/{i}", headers=r))["note"] == "Shows a person"
    assert client.delete(f"/games/made/{i}", headers=a).status_code == 404; ok(client.delete(f"/games/made/{i}", headers=r))


# ---------------------------------------------------------------- reported by people, decided by staff
def test_what_people_make_can_be_reported_and_taken_away(client, people, admin, on, told):
    r, a, far = people["usr_riya"], people["u1"], people["u6"]; say = lambda h, kind, i, words="please look": client.post("/speakup", headers=h, json={"category": "violation", "targetType": kind, "targetId": i, "details": words})
    act = lambda t, what: client.patch(f"/admin/speakup/{t['id']}", headers=admin, json={"action": what}); see = lambda t: ok(client.get(f"/admin/speakup/{t['id']}", headers=admin))["target"]
    g = ok(client.post("/games/made", headers=r, json=GAME))["id"]; t = ok(say(a, "madegame", g)); assert see(t)["label"] == "Game: Catch the mangoes" and see(t)["userId"] == "usr_riya"
    ok(act(t, "remove_content")); assert client.get(f"/games/made/{g}", headers=a).status_code == 404 and ok(client.get(f"/games/made/{g}", headers=r))["state"] == "off" and say(a, "madegame", g).status_code == 404 and say(a, "madegame", "mg_nope").status_code == 404
    ok(client.put("/admin/street/settings", headers=admin, json={"kinds": ["light"], "review": False, "reason": "without a look first"})); i = ok(client.post("/street/issues", headers=r, json={"kind": "light", "words": "Dark", "place": "Cherry Road"}))["id"]
    assert say(far, "street", i).status_code == 404; t = ok(say(a, "street", i)); assert "Cherry Road" in see(t)["label"]; ok(act(t, "remove_content")); assert client.get(f"/street/issues/{i}", headers=a).status_code == 404
    w = wall(client, admin); assert say(far, "wall", w).status_code == 404; t = ok(say(a, "wall", w, "Row 3, column 9")); assert see(t)["userId"] is None and "Pongal in Salem" in see(t)["label"]
    assert act(t, "warn").status_code == 400 and act(t, "remove_content").status_code == 400      # nobody is named behind a tile: staff clean the wall on its own page


# ---------------------------------------------------------------- stock forecast: the sums
def test_the_forecast_knows_weekdays_closed_days_and_festivals():
    t = dt.date(2026, 12, 7); first = t - dt.timedelta(28); flat = {first + dt.timedelta(i): 5 for i in range(28)}; u, w = SA.weekdays(flat, first, t); assert round(u, 2) == 5 and all(abs(x - 1) < 0.01 for x in w)
    assert SA.ends_on(20, u, w, t, set(), {}, None)[0] == t + dt.timedelta(3) and SA.ends_on(20, u, w, t, {0, 1}, {}, None)[0] == t + dt.timedelta(5)      # closed on Monday and Tuesday
    sat = {d: (20 if d.weekday() == 5 else 2) for d in flat}; u, w = SA.weekdays(sat, first, t); assert w[5] > 2.5 and w[1] < 0.8 and SA.ends_on(14, u, w, t, set(), {}, None)[0].weekday() == 5
    f = t + dt.timedelta(4); assert SA.ends_on(20, 5, [1] * 7, t, set(), {f: "Pongal"}, 2.0) == (t + dt.timedelta(2), ["Pongal"]); assert SA.ends_on(9000, 5, [1] * 7, t, set(), {}, None)[0] is None and SA.weekdays({}, t, t) == (0.0, [1.0] * 7)
    old = t - dt.timedelta(10); total = {t - dt.timedelta(i): (12 if 0 <= (old - (t - dt.timedelta(i))).days <= 3 else 4) for i in range(1, 30)}; assert SA.festival_lift(total, [old], t) == 3.0 and SA.festival_lift(total, [], t) is None


# ---------------------------------------------------------------- resting heavy parts
def test_heavy_parts_rest_one_step_at_a_time_and_come_back(client, admin, on, monkeypatch):
    c = {"steps": [["a"], ["b"]], "slowMs": 1500, "errPct": 2, "calmMin": 10}; bad, calm, t, m = {"n": 900, "slowMs": 3000, "errPct": 0}, {"n": 900, "slowMs": 200, "errPct": 0}, 10 ** 12, 60_000; s = {"level": 0, "since": 0, "strain": 0, "calm": 0, "manual": False}
    s, why = SD.decide(s, c, bad, t); assert s["level"] == 0 and not why; s, why = SD.decide(s, c, bad, t + m); assert s["level"] == 1 and why; s, why = SD.decide(s, c, bad, t + 2 * m); assert s["level"] == 1; s, _ = SD.decide(s, c, bad, t + 4 * m); assert s["level"] == 2
    assert SD.decide(s, c, bad, t + 60 * m)[0]["level"] == 2; s, _ = SD.decide(s, c, calm, t + 5 * m); s, why = SD.decide(s, c, calm, t + 14 * m); assert s["level"] == 2 and not why; s, why = SD.decide(s, c, calm, t + 15 * m); assert s["level"] == 1 and why == "calm again"
    assert SD.decide({**s, "level": 0}, c, {"n": 5, "slowMs": 9000, "errPct": 50}, t)[0]["strain"] == 0      # five requests say nothing
    for k in ("payments", "messaging", "calls", "e2ee", "speakUp", "chatUpi", "stepDown", "no such key"): assert not SD.heavy(k), k
    assert all(SD.heavy(k) for x in SD.STEPS for k in x)

    monkeypatch.setitem(BASE["features"], "delight", True); monkeypatch.setitem(BASE["features"], "story3d", True); cache.clear(); see = lambda k: client.get("/app-config").json()["features"][k]      # noqa: E731
    put = lambda **b: client.put("/admin/step-down", headers=admin, json={"steps": [["story3d"], ["delight"]], "reason": "the order for tonight", **b}); assert put(steps=[["payments"]]).status_code == 422 == put(steps=[["delight"], ["delight"]]).status_code; ok(put())
    assert see("delight") is True; x = ok(client.post("/admin/step-down/level", headers=admin, json={"level": 2, "reason": "a big match tonight"})); assert x["level"] == 2 and x["manual"] and all(p["rests"] for s in x["steps"] for p in s); cache.clear(); assert see("delight") is False and see("story3d") is False
    with SessionLocal() as db: assert SD.sweep(db) == 0; assert {h["kind"] for h in FR.holds(db).values()} == {"strain"}      # by hand: the clock leaves it alone
    ok(client.post("/admin/step-down/level", headers=admin, json={"level": 0, "reason": "the match is over"})); cache.clear(); assert see("delight") is True
    ok(client.post("/admin/step-down/level", headers=admin, json={"level": 1, "reason": "one more time"})); monkeypatch.setitem(BASE["features"], "stepDown", False); cache.clear()
    with SessionLocal() as db: assert SD.sweep(db) == 1 and FR.holds(db) == {}      # switched off: everything comes back by itself


# ---------------------------------------------------------------- what would this switch do
def test_what_if_only_reads(client, people, admin, on):
    with SessionLocal() as db:
        d = SA.N.today(); y = (dt.date.fromisoformat(d) - dt.timedelta(1)).isoformat()
        for i in ("usr_riya", "u1", "u2"): db.merge(M.FeatureUse(day=y, flag="chatGames", user_id=i))
        db.commit(); before = resolve(db, None, narrow=False)["features"]
    x = ok(client.get("/admin/what-if?key=gameMaker", headers=admin)); p = x["people"]; assert p["get"] + p["not"] in (p["accounts"], p["accounts"] - 1, p["accounts"] + 1) and x["needs"] == [{"id": "chatGames", "on": True}] and sum(s["people"] for s in x["states"]) > 0 and x["guess"]["from"] == ["chatGames"]
    with SessionLocal() as db: assert resolve(db, None, narrow=False)["features"] == before
    assert client.get("/admin/what-if?key=nothing", headers=admin).status_code == 404; assert ok(client.get("/admin/what-if/past", headers=admin))["items"][0]["key"] == "gameMaker"


# ---------------------------------------------------------------- rules in plain words
RULE = {"name": "Many reports", "when": {"kind": "person_reports", "n": 2, "time": 7}, "tell": ["moderation"], "flag": True}
def test_a_rule_is_tested_first_and_only_says_look_at_this(client, people, admin, on):
    from app.routes_risk import RiskFlag
    put = lambda **b: client.put("/admin/if-then/rules", headers=admin, json={"rule": {**RULE, **b}, "reason": "too many reports"})      # noqa: E731
    assert put(tell=[], flag=False).status_code == 422 == put(when={"kind": "person_reports", "n": 2, "time": 99}).status_code and put(hold=True).status_code == 422 and put(when={"kind": "new_accounts", "n": 9, "time": 1}).status_code == 422
    x = ok(put())["items"][0]; i = x["id"]; assert x["says"] == "If 2 or more people report the same person in 7 days, then tell safety staff and put it on the risk desk." and not x["on"]
    turn = lambda y=True: client.post(f"/admin/if-then/rules/{i}/on", headers=admin, json={"on": y, "reason": "it was tested well"}); assert turn().status_code == 409      # noqa: E731
    with SessionLocal() as db:
        for k, who in enumerate(("u1", "u2", "u2")): db.add(M.Ticket(code=f"T{k}", reporter_id=who, category="harassment", target_type="user", target_id="u3"))
        db.commit(); assert IT.find(db, RULE["when"], M.now_ms()) == [("user", "u3", 2)] and IT.find(db, {**RULE["when"], "n": 3}, M.now_ms()) == []      # two people, not three reports
    t = ok(client.post(f"/admin/if-then/rules/{i}/test", headers=admin)); assert t["days"][-1] == 1 and sum(t["days"]) == 1 and t["examples"] == [{"what": "user", "id": "u3", "n": 2}]
    with SessionLocal() as db: assert not db.scalars(select(RiskFlag).where(RiskFlag.kind == "own_rule")).all()      # a test tells nobody
    assert ok(turn())["items"][0]["on"]
    with SessionLocal() as db:
        r = IT.rules(db)[0]; assert IT.fire(db, r, M.now_ms()) == 1 and IT.fire(db, r, M.now_ms()) == 0; f = db.scalars(select(RiskFlag).where(RiskFlag.kind == "own_rule")).all(); assert [(y.subject_id, y.severity) for y in f] == [("u3", "medium")]
        assert db.get(M.User, "u3").suspended is False and db.scalars(select(M.Notice).where(M.Notice.title == "Rule: Many reports")).first()
    assert not ok(put(id=i, name="Many reports now"))["items"][0]["on"] and turn().status_code == 409      # changed: off until it is tested again
    assert ok(client.post("/admin/if-then/undo", headers=admin, json={"reason": "back to the old one"}))["items"][0]["name"] == "Many reports"
    h = ok(put(id=None, name="Refunds", when={"kind": "seller_refunds", "n": 3, "time": 7}, hold=True))["items"][-1]; ok(client.post(f"/admin/if-then/rules/{h['id']}/test", headers=admin)); assert client.post(f"/admin/if-then/rules/{h['id']}/on", headers=admin, json={"on": True, "reason": "I wrote it myself"}).status_code == 403

def test_every_kind_of_rule_can_be_asked(client):
    with SessionLocal() as db:
        for k in IT.KINDS: IT.find(db, {"kind": k, "n": 1, "time": 1}, M.now_ms())


# ---------------------------------------------------------------- nothing is left behind
def test_the_clock_runs_every_part(client, on):
    from app.ideas26_clock import PARTS, once
    with SessionLocal() as db: assert set(E.CLOCK) <= set(PARTS) and set(E.CLOCK) <= set(once(db))
