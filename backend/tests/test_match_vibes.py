"""L998 Match Vibes (features.matchVibes, OFF): staff add matches; a fan room opens 60 min before the start and closes 6 h after; sides, reactions,
chat with Town safety (text check, bans, blocks, rate limits); no betting."""
import pytest
from app import models as M, erase_extra as E, export_kv as X
from app.config_resolver import BASE
from app.db import SessionLocal
from tests.town_kit import people, heads, block, MEM, MEM2, OUT

HOUR = 3600_000


@pytest.fixture()
def on(monkeypatch):
    from app import config
    from app.cache import cache
    monkeypatch.setattr(config, "CONFIG_CACHE_TTL_SEC", 0); monkeypatch.setitem(BASE["features"], "matchVibes", True); cache.clear(); yield; cache.clear()

@pytest.fixture()
def kit(client):
    ids = people("mvb"); return ids, heads(client, ids)

def _add(client, admin, start_in_ms: int, **k) -> str:
    item = {"sport": "cricket", "home": "Chennai", "away": "Mumbai", "startAt": M.now_ms() + start_in_ms, "venue": "Chepauk", **k}
    have = client.get("/admin/match-vibes", headers=admin).json()["items"]
    r = client.put("/admin/match-vibes", headers=admin, json={"items": [*({kk: m[kk] for kk in ("id", "sport", "home", "away", "startAt", "venue")} for m in have), item]})
    assert r.status_code == 200, r.text
    return [m for m in r.json()["items"] if m["startAt"] == item["startAt"] and m["home"] == item["home"]][0]["id"]


def test_off_by_default_refused(client, kit):
    ids, h = kit
    assert BASE["features"]["matchVibes"] is False
    assert client.get("/matches", headers=h[MEM]).status_code == 403
    assert client.get("/matches/mt_x/room", headers=h[MEM]).status_code == 403
    assert client.post("/matches/mt_x/messages", headers=h[MEM], json={"text": "hi"}).status_code == 403


def test_room_side_react_chat(client, kit, admin, on):
    ids, h = kit; mid = _add(client, admin, 30 * 60_000)          # starts in 30 min: open
    assert mid in [m["id"] for m in client.get("/matches", headers=h[MEM]).json()["items"]]
    assert client.post(f"/matches/{mid}/side", headers=h[MEM], json={"side": "home"}).json()["team"] == "Chennai"
    assert client.post(f"/matches/{mid}/react", headers=h[MEM], json={"emoji": "flame"}).json()["count"] == 1
    assert client.post(f"/matches/{mid}/react", headers=h[MEM], json={"emoji": "flame"}).status_code == 429       # one per emoji per minute
    assert client.post(f"/matches/{mid}/react", headers=h[MEM], json={"emoji": "heart"}).status_code == 200       # another emoji is fine
    with SessionLocal() as db:
        r = db.get(M.KV, ("matchreacted", f"{mid}:{ids[MEM]}:0")); r.value = {**r.value, "at": r.value["at"] - 61_000}; db.commit()
    assert client.post(f"/matches/{mid}/react", headers=h[MEM], json={"emoji": "flame"}).json()["count"] == 2      # a minute later
    assert client.post(f"/matches/{mid}/messages", headers=h[MEM], json={"text": "Whistle podu!"}).status_code == 200
    r = client.get(f"/matches/{mid}/room", headers=h[MEM2]).json()
    assert r["sides"]["home"] == 1 and r["reactions"]["flame"] == 2 and r["messages"][0]["side"] == "home" and "No betting" in r["match"]["noBetting"]
    out, _ = X.export(SessionLocal(), ids[MEM]); assert out.get("matchmsg") and out.get("matchside")
    assert E.BY_OWNER["matchmsg"] == "by" and {"matchban", "matchside", "matchreacted"} <= set(E.BY_PERSON)
    with SessionLocal() as db:
        assert E.run(db, ids[MEM]) == []; db.commit()
        left = [(r.ns, r.key) for r in db.query(M.KV).filter(M.KV.ns.in_(("matchmsg", "matchside", "matchreacted"))) if ids[MEM] in r.key or (isinstance(r.value, dict) and r.value.get("by") == ids[MEM])]
        assert left == []


def test_refusals(client, kit, admin, on):
    ids, h = kit; mid = _add(client, admin, 10 * 60_000)
    assert client.get("/matches/mt_nope/room", headers=h[MEM]).status_code == 404
    assert client.put("/admin/match-vibes", headers=h[MEM], json={"items": []}).status_code == 403                                    # staff only
    assert client.put("/admin/match-vibes", headers=admin, json={"items": [{"sport": "cricket", "home": "A team", "away": "a team", "startAt": 1}]}).status_code == 400
    assert client.put("/admin/match-vibes", headers=admin, json={"items": [{"sport": "ludo", "home": "A1", "away": "B1", "startAt": 1}]}).status_code == 400
    assert client.post(f"/matches/{mid}/side", headers=h[MEM], json={"side": "draw"}).status_code == 422
    assert client.post(f"/matches/{mid}/react", headers=h[MEM], json={"emoji": "cash"}).status_code == 400
    assert client.post(f"/matches/{mid}/messages", headers=h[MEM], json={"text": "who's on satta tonight"}).status_code == 400          # no betting
    assert client.post(f"/matches/{mid}/messages", headers=h[MEM], json={"text": "x" * 301}).status_code == 422
    with SessionLocal() as db: u = db.get(M.User, ids[MEM2]); u.profile = {"birthDate": "2012-01-01"}; db.commit()
    assert client.post(f"/matches/{mid}/messages", headers=h[MEM2], json={"text": "hi"}).status_code == 403                          # under 18
    assert client.post(f"/admin/match-vibes/{mid}/ban", headers=admin, json={"userId": ids[OUT]}).status_code == 200
    assert client.post(f"/matches/{mid}/messages", headers=h[OUT], json={"text": "hi"}).status_code == 403                           # banned from the room


def test_room_closed_before_and_after(client, kit, admin, on):
    ids, h = kit
    soon = _add(client, admin, 3 * HOUR, home="Kolkata")
    done = _add(client, admin, -7 * HOUR, home="Delhi")
    assert client.get(f"/matches/{soon}/room", headers=h[MEM]).status_code == 409
    assert client.post(f"/matches/{done}/messages", headers=h[MEM], json={"text": "late"}).status_code == 409
    assert done not in [m["id"] for m in client.get("/matches", headers=h[MEM]).json()["items"]]


def test_blocked_people_hidden(client, kit, admin, on):
    ids, h = kit; mid = _add(client, admin, 0, home="Bengaluru")
    assert client.post(f"/matches/{mid}/messages", headers=h[OUT], json={"text": "from out"}).status_code == 200
    block(ids[MEM], ids[OUT])
    assert "from out" not in [m["text"] for m in client.get(f"/matches/{mid}/room", headers=h[MEM]).json()["messages"]]
    assert "from out" in [m["text"] for m in client.get(f"/matches/{mid}/room", headers=h[MEM2]).json()["messages"]]


POSITIVE = ["b e t t i n g", "b3tting", "s@tta", "dream 1 1", "odds?", "Dream11 team", "BET365 link", "I bet 100", "bookie no.", "SATTAAA", "dream eleven",
            "fantasy points", "b.e.t.t.i.n.g", "$atta", "at stake"]       # "at stake" is refused on purpose (documented in match_vibes.ROOTS)
NEGATIVE = ["better luck", "alphabet", "between overs", "stakeholder", "abet", "oddly good", "what a shot", "Whistle podu!", "it is a test", "dream team", "bettering"]

def test_betting_normaliser():
    from app.match_vibes import betting
    assert [t for t in POSITIVE if not betting(t)] == []
    assert [t for t in NEGATIVE if betting(t)] == []


def test_room_bounded_trimmed_and_swept(client, kit, admin, on):
    from app import match_vibes as V
    ids, h = kit; mid = _add(client, admin, 0, home="Hyderabad"); now = M.now_ms()
    with SessionLocal() as db:
        for i in range(V.SHOWN + 5): db.add(M.KV(ns="matchmsg", key=f"{mid}:m{i:04d}", value={"by": ids[MEM], "text": str(i), "at": now - 100_000 + i}))
        db.commit()
    msgs = client.get(f"/matches/{mid}/room", headers=h[MEM2]).json()["messages"]
    assert len(msgs) == V.SHOWN and msgs[0]["text"] == "5" and msgs[-1]["text"] == str(V.SHOWN + 4)      # the newest 200, oldest first
    with SessionLocal() as db:
        V._trim(db, mid, keep=10); db.commit()
        assert sorted(r.value["text"] for r in db.query(M.KV).filter(M.KV.ns == "matchmsg", M.KV.key.startswith(f"{mid}:"))) == sorted(str(i) for i in range(V.SHOWN - 5, V.SHOWN + 5))
        r = db.get(M.KV, ("match", mid)); r.value = {**r.value, "startAt": now - V.OPEN_AFTER - V.CLOSED_KEEP - HOUR}; db.commit()
    client.get("/matches", headers=h[MEM])
    with SessionLocal() as db:
        assert db.query(M.KV).filter(M.KV.ns == "matchmsg", M.KV.key.startswith(f"{mid}:")).count() == 0 and db.get(M.KV, ("match", mid)).value["swept"]


def test_betting_in_indian_scripts():
    from app.match_vibes import betting
    for t in ("आज सट्टा लगाओ", "சூதாட்டம் வேண்டாம்", "బెట్టింగ్ లింక్", "জুয়া খেলা", "سٹہ"):
        assert betting(t), t
    for t in ("आज मैच शानदार था", "வாழ்த்துக்கள் அணி", "అద్భుతమైన ఆట"):
        assert not betting(t), t


def test_my_state_teams_first(client, kit, admin, on, monkeypatch):
    """Next phase 49 (matchRooms, OFF): a match carries its teams' states; with the switch on, my state's matches come first and are marked."""
    ids, h = kit; mid = _add(client, admin, 50 * 60_000, home="Kochi", away="Delhi", states=["kl", "DL"])
    with SessionLocal() as db: db.get(M.User, ids[MEM]).state = "KL"; db.commit()
    rows = client.get("/matches", headers=h[MEM]).json()["items"]; me = [m for m in rows if m["id"] == mid][0]
    assert me["states"] == ["DL", "KL"] and me["myState"] is False
    monkeypatch.setitem(BASE["features"], "matchRooms", True); from app.cache import cache; cache.clear()
    rows = client.get("/matches", headers=h[MEM]).json()["items"]; assert rows[0]["id"] == mid and rows[0]["myState"] is True
