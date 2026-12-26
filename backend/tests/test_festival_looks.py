"""Festivals that dress the app (festival_looks.py): one catalogue for all states, confirmed days only, India time, calm days calm, OFF changes nothing."""
import datetime as dt, re
import pytest
from sqlalchemy import select
from app import config_resolver as R, festival_looks as F, models as M, realtime
from app.config_resolver import BASE, contrast
from app.db import SessionLocal
from app.geo_india import STATES
from app.india_states import hit
from app.live27 import fest as ENG
from app.state_season import FESTIVALS as OLD
from pathlib import Path

ALL = F.book()["festivals"]; D = dt.date; ROOT = Path(__file__).resolve().parents[2]
def v(*rows, **k): return {"dates": [{"id": i, "date": d, "states": s, "by": "a", "at": 1, "source": "test"} for i, d, s in rows], **k}
def ids(pack, st, d): return [o["x"]["id"] for o in F.live(pack, st, d)]


@pytest.fixture(autouse=True)
def _clean(client, monkeypatch):
    from app import config
    from app.cache import cache
    monkeypatch.setattr(config, "CONFIG_CACHE_TTL_SEC", 0); cache.clear(); F._KEPT.clear(); yield
    with SessionLocal() as db: db.query(M.KV).filter(M.KV.ns.in_([F.NS, F.ME, "festival_use", "adFestival"])).delete(); db.query(M.KV).filter(M.KV.ns == "appcfg", M.KV.key == "themeCampaigns").delete(); db.query(M.KV).filter(M.KV.ns == "state_season", M.KV.key == "festival_dates").delete(); db.commit()

def _on(monkeypatch, *more):
    monkeypatch.setitem(BASE["features"], F.KEY, True); monkeypatch.setitem(BASE["features"], "festivalCalendar", True)
    for k in more: monkeypatch.setitem(BASE["features"], k, True)

def _state(st, email="riya@vibeloop.app"):
    with SessionLocal() as db: u = db.scalar(select(M.User).where(M.User.email == email)); u.state = st; db.commit(); return u.id


def test_the_catalogue_is_whole():
    known = {s[0] for s in STATES}; assert set(F.book()["langs"]) == known and len(ALL) == len(F.book()["by"])
    for st in known: assert any(hit(st, x.get("states")) for x in ALL if x.get("states")), st
    for x in ALL:
        assert x["kind"] in (*F.KINDS, "day") and x["cls"] in F.CLASSES and x.get("fall", "") in F.FALLS and x["greet"]["en"] and set(x.get("states", [])) <= known and set(x.get("check", [])) <= set(x["greet"]), x["id"]
        assert x.get("day") or x.get("months"), x["id"]
        if x.get("day"): F.dt.date.fromisoformat("2028-" + x["day"])
        assert len(x["pat"]) == 3 and x["scene"] and x["art"] and x["frame"]
    assert len({(x["scene"], x["art"], *x["pat"]) for x in ALL}) == len(ALL)      # each its own drawing, not one in other colours
    assert {"01-26", "08-15", "10-02"} <= {x["day"] for x in ALL if x["kind"] == "national"}
    for a, rows in F.book()["texts"].items(): assert all("{greeting}" in t for t in rows.values()), a

def test_the_older_lists_are_the_same_festivals():
    for st, names in OLD.items(): assert all(F.find(n, st) for n in names), (st, [n for n in names if not F.find(n, st)])
    ts = (ROOT / "admin/src/festivals.ts").read_text(); keys = re.findall(r"\['([a-z-]+)', '([^']+)', '#", ts); assert len(keys) == 14 and all(F.find(n) or F.find(k) for k, n in keys)
    assert F.find("Dasara", "AP") == "dussehra" and F.find("Sankranti", "TS") == "sankranti" and F.find("Not a day") is None

def test_words_can_be_read_and_quiet_days_are_quiet():
    for x in ALL:
        c = F.day_colour(x["colors"][0]); assert c == x["colors"][0].upper(), x["id"]      # the file is right already, the app darkens nothing
        assert all(contrast(c, g) >= 4.5 for g in F.GROUNDS[0]) and all(contrast(F.night_colour(k), g) >= 4.5 for k in x["colors"][:2] for g in F.GROUNDS[1]) and contrast(x["colors"][1], "#FFFFFF") >= 4.5, x["id"]
        if x.get("calm"): assert not x.get("fall") and not re.search("happy|merry", x["greet"]["en"], re.I) and x["scene"] == "calm", x["id"]
    assert {"muharram", "good-friday", "martyrs-day"} <= {x["id"] for x in ALL if x.get("calm")}

def test_every_suggested_day_has_a_source_and_waits():
    a = F.almanac(); assert all(r["src"] in a["sources"] and r["id"] in F.book()["by"] and F._day(r["date"]) and r["date"][:4] in ("2027", "2028") for r in a["rows"]) and all(s["url"].startswith("https://") for s in a["sources"].values())
    assert ids({}, "TN", D(2027, 1, 15)) == [] and ids(v(("pongal", "2027-01-15", [])), "TN", D(2027, 1, 15)) == ["pongal"]      # only after someone said yes
    assert ids({}, "TN", D(2027, 1, 26)) == ["republic-day"]

def test_who_leads_and_where():
    p = v(("onam", "2027-08-15", []), ("milad-un-nabi", "2027-08-15", []), ("milad-un-nabi", "2027-08-14", ["KL"]), ("diwali", "2027-10-29", []), ("diwali", "2027-10-28", ["TN"]))
    assert ids(p, "KL", D(2027, 8, 15))[:2] == ["independence-day", "onam"] and ids(p, "KL", D(2027, 8, 14))[0] == "milad-un-nabi" and "onam" in ids(p, "KL", D(2027, 8, 14))      # its own day before the days around it
    assert "onam" not in ids(p, "PB", D(2027, 8, 15)) and ids(p, "TN", D(2027, 10, 28))[0] == "diwali" and F.live(p, "TN", D(2027, 10, 28))[0]["n"] == 0 and F.live(p, "PB", D(2027, 10, 28))[0]["n"] == -1
    q = v(("holi", "2027-04-14", []), ("puthandu", "2027-04-14", []), ("easter", "2027-04-14", [])); assert ids(q, "TN", D(2027, 4, 14))[0] == "puthandu"      # the state's own first
    assert ids({**q, "order": ["easter", "holi"]}, "PB", D(2027, 4, 14))[0] == "easter" and ids({**q, "order": ["holi", "easter"]}, "PB", D(2027, 4, 14))[0] == "holi"      # else the order staff set
    assert ids({**q, "off": ["puthandu"]}, "TN", D(2027, 4, 14))[0] != "puthandu" and ids({**q, "stop": True}, "TN", D(2027, 4, 14)) == []
    assert ids(v(("onam", "2027-09-12", [])), "TS", D(2027, 6, 2)) == ["telangana-day"]      # both codes of one state

def test_a_day_of_remembrance_takes_the_shapes_away():
    p = v(("diwali", "2027-06-16", []), ("muharram", "2027-06-16", [])); h = F.live(p, "UP", D(2027, 6, 16)); assert F.payload(p, h, "UP", D(2027, 6, 16))["fall"] == ""

def test_only_checked_words_are_shown():
    x = F.book()["by"]["gudi-padwa"]; assert F.shown_words({}, x, "kok") is None and F.shown_words({"okay": {"gudi-padwa|kok": {}}}, x, "kok") and F.shown_words({}, x, "mr")
    assert {w["lang"] for w in F.words({}, x, "MH")} == {"en"} and {w["lang"] for w in F.words({"okay": {"text:person|mr": {}}}, x, "MH")} == {"en", "mr"}
    assert {w["who"] for w in F.words({}, F.book()["by"]["muharram"], "UP")} == {"calm"}

def test_what_the_person_chose():
    p = v(("puthandu", "2027-04-14", []), ("vishu", "2027-04-14", []), ("holi", "2027-04-14", [])); d = D(2027, 4, 14); who = lambda c, st="TN": (F.person(p, c, st, d) or {}).get("id")
    assert who({}) == "puthandu" and who({"mode": "india", "hide": ["ambedkar-jayanti"]}) == "holi" and who({"home": "KL", "hide": ["puthandu"]}) == "vishu" and who({"mode": "one", "one": "vishu"}) == "vishu" and who({"mode": "original"}) is None and who({"noFestivals": True}) is None
    assert F.person(p, {"mode": "still"}, "TN", d)["fall"] == "" and F.person(p, {}, "TN", d)["fall"] == "petals" and who({}, "") == "ambedkar-jayanti"
    k = v(("hola-mohalla", "2027-03-23", [])); assert F.person(k, {}, "PB", D(2027, 3, 23)) and F.person(k, {"communities": ["Hindu"]}, "PB", D(2027, 3, 23)) is None and F.person(k, {"district": "Ludhiana"}, "PB", D(2027, 3, 23)) is None


def _at(monkeypatch, s): t = int(dt.datetime.fromisoformat(s + "+05:30").timestamp() * 1000); monkeypatch.setattr(M, "now_ms", lambda: t); return t

def test_the_settings_change_at_midnight_in_india(client, riya, monkeypatch):
    _state("KL"); assert "festival" not in client.get("/app-config", headers=riya).json()      # OFF: nothing is there
    with SessionLocal() as db: before = R.resolve(db, db.scalar(select(M.User).where(M.User.email == "riya@vibeloop.app")))["theme"]["hash"]
    _on(monkeypatch); _at(monkeypatch, "2027-08-14T23:59:00")
    with SessionLocal() as db:
        u = db.scalar(select(M.User).where(M.User.email == "riya@vibeloop.app")); c = R.resolve(db, u); f = c["festival"]
        assert c["theme"]["hash"] == before and f["now"] is None and f["next"]["id"] == "independence-day" and f["next"]["startAt"] == F.ms(D(2027, 8, 15)) and f["next"]["own"] == "സ്വാതന്ത്ര്യദിന ആശംസകൾ"
        t = _at(monkeypatch, "2027-08-15T00:00:00"); f = R.resolve(db, u)["festival"]; assert f["now"]["id"] == "independence-day" and f["now"]["startAt"] == t and f["now"]["endAt"] == t + F.DAY and f["next"] is None
        _at(monkeypatch, "2027-08-16T00:00:01"); assert R.resolve(db, u)["festival"] == {"now": None, "next": None}
        db.merge(M.KV(ns="appcfg", key="themeCampaigns", value={"items": [{"key": "ours", "name": "Our day", "startAt": 0, "endAt": 4_000_000_000_000, "theme": {"social": {"accent": "#FFD700", "gradient": ["#FFD700", "#FF9933"]}}}]})); db.commit()
        _at(monkeypatch, "2027-08-15T10:00:00"); h = R.resolve(db, u)["festival"]["now"]; assert h["hand"] and h["name"] == "Our day" and contrast(h["colors"][0], "#FFFFFF") >= 4.5      # made by hand: before all

def test_staff_confirm_move_stop_and_go_back(client, riya, admin, monkeypatch):
    _on(monkeypatch); _state("TN"); _at(monkeypatch, "2027-01-02T09:00:00")
    assert client.get("/admin/festivals", headers=riya).status_code == 403 and client.put("/admin/festivals", headers=riya, json={"stop": True}).status_code == 403
    a = client.get("/admin/festivals", headers=admin).json(); assert len(a["items"]) == len(ALL) and any(r["id"] == "pongal" for r in a["ask"]) and [p["what"] for p in next(x for x in a["items"] if x["id"] == "pongal")["problems"]][0] == "No confirmed day ahead"
    b = client.post("/admin/festivals/dates", headers=admin, json={"src": "doptr"}).json(); assert not any(r["src"] == "doptr" for r in b["ask"]) and next(x for x in b["items"] if x["id"] == "pongal")["days"] == [{"date": "2027-01-15", "states": []}]
    assert b["dates"][0]["by"] and "DoPT" in b["dates"][0]["source"] and b["past"][0]["v"] == 1
    m = client.post("/admin/festivals/dates", headers=admin, json={"rows": [{"id": "pongal", "date": "2027-01-14", "states": ["TN"], "source": "The state's own order"}]}).json(); assert {"date": "2027-01-14", "states": ["TN"]} in next(x for x in m["items"] if x["id"] == "pongal")["days"]
    see = client.get("/admin/festivals/see?state=TN&day=2027-01-14", headers=admin).json(); assert see["look"]["id"] == "pongal" and see["look"]["main"] and see["words"]
    assert client.get("/admin/festivals/see?state=PY&day=2027-01-14", headers=admin).json()["look"]["part"] == "Bhogi"
    for bad in ({"rows": [{"id": "pongal", "date": "2027-02-30", "source": "x y z"}]}, {"rows": [{"id": "nope", "date": "2027-02-03", "source": "somewhere"}]}, {"rows": [{"id": "pongal", "date": "2027-02-03", "source": ""}]}, {}): assert client.post("/admin/festivals/dates", headers=admin, json=bad).status_code == 422
    assert client.put("/admin/festivals", headers=admin, json={"over": {"muharram": {"fall": "confetti"}}}).status_code == 422 and client.put("/admin/festivals", headers=admin, json={"over": {"pongal": {"colors": ["red"]}}}).status_code == 422
    w = client.post("/admin/festivals/words", headers=admin, json={"id": "gudi-padwa", "lang": "kok"}).json(); assert w["okay"]["gudi-padwa|kok"]["by"]
    assert client.post("/admin/festivals/words", headers=admin, json={"who": "person", "lang": "ta", "text": "no place for it"}).status_code == 422
    s = client.put("/admin/festivals", headers=admin, json={"stop": True, "on": {"holi": False}, "order": ["pongal"]}).json(); assert s["stop"] and client.get("/admin/festivals/see?state=TN&day=2027-01-14", headers=admin).json()["look"] is None
    back = client.post(f"/admin/festivals/back/{s['past'][0]['v']}", headers=admin).json(); assert not back["stop"] and next(x for x in back["items"] if x["id"] == "holi")["on"]
    with SessionLocal() as db: assert db.scalar(select(M.Audit).where(M.Audit.action == "festival.looks"))

def test_the_person_page_and_the_older_lists(client, riya, admin, monkeypatch):
    _state("TN"); assert client.get("/me/festivals", headers=riya).status_code == 404 and client.put("/me/festivals", headers=riya, json={"mode": "india"}).status_code == 404
    _on(monkeypatch, "festivalFrame", "regionalCalendar", "festivalFlow"); _at(monkeypatch, "2027-01-15T09:00:00")
    client.post("/admin/festivals/dates", headers=admin, json={"rows": [{"id": "pongal", "date": "2027-01-15", "source": "DoPT list"}]})
    me = client.get("/me/festivals", headers=riya).json(); assert me["now"]["id"] == "pongal" and me["now"]["own"].startswith("இனிய பொங்கல்") and me["items"][0]["id"] == "pongal" and me["mine"] == {}
    f = client.get("/me/festival-frame", headers=riya).json()["frame"]; assert f["key"] == "pongal" and f["colors"]["accent"] == me["now"]["colors"][0]
    assert client.get("/glow/festival?state=TN", headers=riya).json()["festival"]["key"] == "pongal" and client.get("/glow/calendar?state=TN", headers=riya).json()["items"][0]["key"] == "pongal"
    assert client.get("/me/season", headers=riya).json()["festivals"][0] == {"name": "Pongal", "date": "2027-01-15", "today": True}
    assert {w["who"] for w in client.get("/me/festivals/words?id=pongal", headers=riya).json()["items"]} == set(F.WHO)
    h = client.put("/me/festivals", headers=riya, json={"hide": ["pongal"], "home": "kl"}).json(); assert h["now"] is None and h["mine"] == {"hide": ["pongal"], "home": "KL"} and any(x["id"] == "kerala-piravi" for x in h["items"])
    assert client.put("/me/festivals", headers=riya, json={"home": "ZZ"}).status_code == 422 and client.put("/me/festivals", headers=riya, json={"hide": ["nope"]}).status_code == 422
    assert client.put("/me/festivals", headers=riya, json={"hide": [], "home": None}).json()["mine"] == {}
    assert client.post("/me/festivals/used", headers=riya, json={"id": "pongal", "what": "card"}).status_code == 200
    use = next(x for x in client.get("/admin/festivals", headers=admin).json()["items"] if x["id"] == "pongal")["use"]; assert use == {"hidden": 1, "card": 1}

def test_days_staff_typed_before_still_count(client, riya, admin, monkeypatch):
    _state("TN"); _on(monkeypatch); _at(monkeypatch, "2027-01-15T09:00:00")
    assert client.put("/admin/season", headers=admin, json={"festival_dates": {"TN": {"Pongal": "2027-01-15"}}}).status_code == 200
    with SessionLocal() as db: assert F.current(db, db.scalar(select(M.User).where(M.User.email == "riya@vibeloop.app")))["id"] == "pongal"

def test_raji_tells_and_never_switches(client, riya, monkeypatch):
    uid = _state("KL"); _at(monkeypatch, "2027-08-14T09:00:00")
    with SessionLocal() as db:
        u = db.get(M.User, uid); assert F.raji_ask(db, u, "which festival is next") is None
        _on(monkeypatch); db.info.clear(); a = F.raji_ask(db, u, "which festival is next"); assert "Independence Day on 15 August" in a["say"] and a["open"] == "FestivalDays" and F.raji_ask(db, u, "open festival card") is None and F.raji_ask(db, u, "what is the time") is None
        monkeypatch.setattr(realtime, "feature", lambda *_a, **_k: True); assert F.raji_ask(db, u, "open festival card")["params"] == {"kind": "festivalScene"}

def test_the_scene_draws_every_festival():
    js = (ROOT / "backend/app/assets/live/g_fest.js").read_text(); scenes = set(re.findall(r"^SC\.(\w+)=", js, re.M)); arts = set(re.findall(r"^AR\.(\w+)=", js, re.M))
    assert {x["scene"] for x in ALL} - {"none"} <= scenes and {x["art"] for x in ALL} <= arts and ENG.ENGINES[0][0] == "festivalScene"
