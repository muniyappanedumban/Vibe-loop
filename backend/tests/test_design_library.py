"""Design library (owner 14 Dec 2026): OFF by default; search, kinds, pages; each design can be hidden; no two designs of a kind share an arrangement."""
import json, re
import pytest
from app import design_library as L
from app.cache import cache

@pytest.fixture
def on(client, admin):
    for k in ("designMaker", "designLibrary"): assert client.put("/admin/maker/switch", headers=admin, json={"key": k, "on": True}).status_code == 200
    cache.clear(); yield
    for k in ("designMaker", "designLibrary"): client.put("/admin/maker/switch", headers=admin, json={"key": k, "on": False})
    cache.clear()

def test_off_by_default(client, riya):
    assert client.get("/maker/templates", headers=riya).status_code == 403 and client.get("/maker", headers=riya).json()["library"] is False
    assert client.get("/admin/maker/templates", headers=riya).status_code == 403
    assert client.put("/admin/maker/templates", headers=riya, json={"ids": ["invite-01"], "on": False}).status_code == 403

PLAIN = [t for t in L.ALL if t["set"] not in L.HERO_SETS]      # the hero posters wait for their own switch


def test_pages_kinds_search(client, riya, on):
    assert client.get("/maker", headers=riya).json()["library"] is True
    p = client.get("/maker/templates", headers=riya).json(); assert len(p["items"]) == 12 and p["total"] == len(PLAIN) >= 200 and len({t["set"] for t in p["items"]}) == min(12, len(L.SETS))
    seen, at = set(), 0
    while at is not None: p = client.get(f"/maker/templates?start={at}", headers=riya).json(); seen |= {t["id"] for t in p["items"]}; at = p["next"]
    assert seen == {t["id"] for t in PLAIN}
    p = client.get("/maker/templates?kind=festival&q=Diwali LAMP", headers=riya).json(); assert p["total"] >= 1 and all(t["set"] == "festival" for t in p["items"])
    p = client.get("/maker/templates?q=zzzz", headers=riya).json(); assert p["total"] == 0 and p["next"] is None
    p = client.get("/maker/templates?kind=resume&lang=ta", headers=riya).json(); assert p["total"] >= 21 and all(t["lang"] == "ta" and t["say"]["title"] for t in p["items"]) and len(p["items"]) == 12
    assert p["count"]["designs"] >= 800 and p["count"]["languages"] == 3 and client.get("/maker/templates?lang=xx", headers=riya).json()["total"] == 0

def test_admin_hides_and_shows_one(client, riya, admin, on):
    one = "invite-01"; n = client.get("/maker/templates?kind=invite", headers=riya).json()["total"]
    assert client.put("/admin/maker/templates", headers=admin, json={"ids": [one], "on": False}).json()["hidden"] == 1
    p = client.get("/maker/templates?kind=invite", headers=riya).json(); assert p["total"] == n - 1 and one not in {t["id"] for t in p["items"]}
    row = next(t for t in client.get("/admin/maker/templates?kind=invite", headers=admin).json()["items"] if t["id"] == one); assert row["on"] is False
    assert client.put("/admin/maker/templates", headers=admin, json={"ids": ["nope"], "on": False}).status_code == 422
    assert client.put("/admin/maker/templates", headers=admin, json={"ids": [one], "on": True}).json()["hidden"] == 0
    assert client.get("/maker/templates?kind=invite", headers=riya).json()["total"] == n

def test_the_designs_really_differ():
    """Colour or language never makes a new design: inside a kind no two have the same places for the words together with the same drawing,
    and inside one round no arrangement and no drawing is used twice."""
    assert len(L.IDS) == len(L.ALL) and len({t["name"] for t in L.ALL if t["set"] == "invite"}) == sum(t["set"] == "invite" for t in L.ALL)
    for k, s in L.SETS.items():
        rows = [t for t in L.ALL if t["set"] == k]; pairs = [json.dumps([t["name"].split(",")[0]] + [o[:6] for o in t["ops"] if o[0] in ("t", "l")]) for t in rows]; assert len(set(pairs)) == len(rows), k
        for r in {t["id"][:-2] for t in rows}:
            one = [t for t in rows if t["id"][:-2] == r]; assert len({json.dumps([o[:6] for o in t["ops"] if o[0] in ("t", "l")]) for t in one}) == len(one), r
            if not s["photo"]: assert len({t["name"].split(",")[0] for t in one}) == len(one), r
        assert s["need"] in {f["key"] for f in s["fields"]} and k in L.K.PAGES_MM and abs(s["mm"][0] / s["mm"][1] - s["w"] / s["h"]) < .02, k

def test_every_step_is_one_the_app_can_draw():
    class Colours(set):      # a role the person's colour fills in, or (hero posters, 27 Dec) a fixed hex colour of the scene
        def __contains__(self, k): return set.__contains__(self, k) or bool(re.fullmatch(r"#[0-9a-fA-F]{6}", str(k)))
    colours = Colours({"bg", "ink", "soft", "accent", "onAccent"}); size = {"r": 8, "c": 6, "p": 6, "f": 5, "t": 11, "l": 8}
    for t in L.ALL:
        s = L.SETS[t["set"]]; keys = {f["key"] for f in s["fields"]}; used = set()
        for o in t["ops"]:
            assert len(o) == size[o[0]], (t["id"], o[0])
            if o[0] in "tl": assert o[1] in keys and o[2] >= 0 and o[3] >= 0 and o[2] + o[4] <= s["w"] + 1 and o[3] + o[5] <= s["h"] + 1 and o[7] in colours, (t["id"], o); used.add(o[1])
            if o[0] == "p": assert re.fullmatch(r"[MLQTCZ0-9. \-]+", o[1]) and (o[2] == "" or o[2] in colours) and (o[3] == "" or o[3] in colours), t["id"]
            if o[0] == "r": assert o[5] in colours
            if o[0] == "c": assert o[4] in colours
        assert used == keys, t["id"]      # every field the person fills in is drawn
        assert any(o[0] == "f" for o in t["ops"]) == s["photo"], t["id"]

def test_kind_off_saved_recent(client, riya, admin, on):
    """Creative Studio (owner 19 Dec): a whole kind off from admin; ♡ saved and Recent per person, newest first."""
    assert client.put("/admin/maker/sets", headers=riya, json={"set": "menu", "on": False}).status_code == 403
    assert client.put("/admin/maker/sets", headers=admin, json={"set": "nope", "on": False}).status_code == 422
    assert client.put("/admin/maker/sets", headers=admin, json={"set": "menu", "on": False}).json()["setsOff"] == ["menu"]
    r = client.get("/maker/templates?kind=menu", headers=riya).json(); assert r["total"] == 0 and "menu" not in r["sets"]
    client.put("/admin/maker/sets", headers=admin, json={"set": "menu", "on": True})
    assert client.get("/maker/templates?kind=menu", headers=riya).json()["total"] > 0
    assert client.post("/maker/templates/nope/save", headers=riya, json={"on": True}).status_code == 404
    for t in ("menu-01", "resume-02"): assert client.post(f"/maker/templates/{t}/save", headers=riya, json={"on": True}).json()["saved"]
    s = client.get("/maker/templates?only=saved", headers=riya).json(); assert [x["id"] for x in s["items"]] == ["resume-02", "menu-01"] and s["items"][0]["saved"]
    client.post("/maker/templates/menu-01/save", headers=riya, json={"on": False})
    assert [x["id"] for x in client.get("/maker/templates?only=saved", headers=riya).json()["items"]] == ["resume-02"]
    client.post("/maker/templates/menu-01/used", headers=riya); client.post("/maker/templates/invite-03/used", headers=riya)
    assert [x["id"] for x in client.get("/maker/templates?only=recent", headers=riya).json()["items"]] == ["invite-03", "menu-01"]

def test_tamil_nadu_festival_collections(client, riya, on):
    """Creative Studio (owner 19 Dec): festival chips each open real designs (Deepavali, Pongal, Puthandu, Karthigai, Navaratri, Vinayagar, Ramzan)."""
    r = client.get("/maker/templates", headers=riya).json()
    for w in ("deepavali", "pongal", "puthandu", "karthigai", "navaratri", "vinayagar", "ramzan"):
        assert w in r["ideas"], w; assert client.get(f"/maker/templates?q={w}", headers=riya).json()["total"] >= 8, w


def test_hero_posters_need_their_own_switch(client, riya, admin, on, monkeypatch):
    """Owner 27 Dec: the hero posters (own photo, drawn crew, rough letters) are their own sets, shown only with features.heroPosters."""
    from app.config_resolver import BASE
    assert BASE["features"]["heroPosters"] is False and L.HERO_SETS == ("hero", "herostory")
    assert all(t["set"] not in L.HERO_SETS for t in client.get("/maker/templates?kind=hero", headers=riya).json()["items"])
    assert "hero" not in client.get("/maker/templates", headers=riya).json()["sets"]
    monkeypatch.setitem(BASE["features"], "heroPosters", True)
    r = client.get("/maker/templates?kind=hero", headers=riya).json(); assert r["total"] == 10 and all(t["set"] == "hero" for t in r["items"]) and r["sets"]["hero"]["photo"] is True
    assert client.get("/maker/templates?kind=herostory", headers=riya).json()["total"] == 10
    assert client.get("/maker/templates?q=police", headers=riya).json()["total"] >= 2      # one poster and one story for every kind of person
    kinds = {t["name"].split(",")[0] for t in L.ALL if t["set"] == "hero"}; assert len(kinds) == 10
    for t in [t for t in L.ALL if t["set"] in L.HERO_SETS]: assert t["ops"][0][0] == "f" and sum(o[0] == "c" for o in t["ops"]) >= 4 and sum(o[1] == "title" for o in t["ops"] if o[0] == "t") == 2


def test_hero_posters_carry_a_photoreal_page():
    """Owner 29 Dec: photoreal, cinematic, not cartoons. Every hero poster has a second page ("real") for the photoreal style switch: lighting and a grade, no drawn crew, the same words."""
    heroes = [t for t in L.ALL if t["set"] in L.HERO_SETS]; assert len(heroes) == 20
    for t in heroes:
        assert len(t["real"]) > len(t["ops"]) and not any(o[0] == "c" for o in t["real"]) and any(o[0] == "p" for o in t["real"])      # rays, no heads
        words = lambda ops: [o[1] for o in ops if o[0] == "t"]      # noqa: E731
        assert set(words(t["real"])) == set(words(t["ops"])) and words(t["real"]).count("title") == 4      # three shadow steps and the title
        assert all(0 < float(o[7]) <= 1 for o in t["real"] if o[0] == "r")
