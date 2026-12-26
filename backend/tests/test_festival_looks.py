"""Festivals that dress the app (festival_looks.py): one catalogue for all states, confirmed days only, India time, calm days calm, OFF changes nothing."""
import datetime as dt, re
import pytest
from sqlalchemy import select
from app import config_resolver as R, festival_looks as F, models as M, realtime
from app.config_resolver import BASE, contrast
from app.db import SessionLocal
from app.geo_india import STATES
from app.india_states import hit
from app import live_page as L
from app.live27 import fest as ENG
from app.state_season import FESTIVALS as OLD
from pathlib import Path

ALL = F.book()["festivals"]; D = dt.date; ROOT = Path(__file__).resolve().parents[2]
FIX = {x["id"]: {"by": "a", "by2": "b", "at": 1} for x in ALL if x.get("day")}      # every fixed day confirmed
def v(*rows, **k): return {"fixed": FIX, "dates": [{"id": i, "date": d, "states": s, "by": "a", "by2": "b", "at": 1, "source": "test"} for i, d, s in rows], **k}
def ids(pack, st, d): return [o["x"]["id"] for o in F.live(pack, st, d)]


@pytest.fixture(autouse=True)
def _clean(client, monkeypatch):
    from app import config
    from app.cache import cache
    monkeypatch.setattr(config, "CONFIG_CACHE_TTL_SEC", 0); cache.clear(); F._KEPT.clear(); yield
    with SessionLocal() as db: db.query(M.KV).filter(M.KV.ns.in_([F.NS, F.ME, "festival_use", "adFestival", "look_seen"])).delete(); db.query(M.KV).filter(M.KV.ns == "appcfg", M.KV.key == "themeCampaigns").delete(); db.query(M.KV).filter(M.KV.ns == "state_season", M.KV.key == "festival_dates").delete(); db.commit()

def _on(monkeypatch, *more):
    monkeypatch.setitem(BASE["features"], F.KEY, True); monkeypatch.setitem(BASE["features"], "festivalCalendar", True)
    for k in more: monkeypatch.setitem(BASE["features"], k, True)

def _fixed():
    with SessionLocal() as db: db.merge(M.KV(ns=F.NS, key="all", value={"fixed": FIX})); db.commit()

def _seen(*ids):
    """A named person looked at these as they are now (look_checks.seen)."""
    from app.look_checks import SEEN, _look
    with SessionLocal() as db:
        for i in ids: db.merge(M.KV(ns=SEEN, key=f"festival:{i}", value={"by": "a", "at": 1, "ok": True, "note": "", **_look(F.row(F.pack(db), i))}))
        db.commit()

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
        assert F.unreadable(x["look"]) == [] and all(contrast(c, "#FFFFFF") >= 4.5 for c in x["colors"][:2]), x["id"]
        for m, t in F.tokens(x["look"]).items():      # also with the picture behind the page at its worst (mobile FestBack: .10 at night, .08 by day), and white words on what lists and buttons use
            seen = F._mix(t["bg"], *(("#ffffff", .10) if m == "dark" else ("#000000", .08))); assert all(contrast(t[k], g) >= n - .005 for k, n in (("text", 7), ("soft", 4.5), ("main", 4.5), ("second", 4.5), ("danger", 4.5)) for g in (t["bg"], t["card"], t["card2"], seen)), (x["id"], m); assert min(contrast(t["onMain"], t["main"]), contrast(t["onMain"], t["second"])) >= 4.5, (x["id"], m)
        if x.get("calm"): assert not x.get("fall") and not re.search("happy|merry", x["greet"]["en"], re.I), x["id"]
        assert set(x["greet"]) - {"en"} == set(x.get("check", [])), x["id"]      # every greeting but the English one waits for somebody who speaks it
    assert {"muharram", "good-friday", "martyrs-day"} <= {x["id"] for x in ALL if x.get("calm")} and F.unreadable(["#FFFFFF"] * 5)      # what cannot be mended is refused

def _flag_lines(img) -> float:
    """How much of a picture's columns or rows has orange, white and green lying next to each other in that order, about equally wide."""
    import cv2, numpy as np
    hsv=cv2.cvtColor(cv2.GaussianBlur(img,(3,3),0),cv2.COLOR_BGR2HSV).astype(int); H,S,V=hsv[...,0],hsv[...,1],hsv[...,2]
    k=np.zeros(H.shape,int); k[(H>=3)&(H<=24)&(S>=50)&(V>=70)]=1; k[(S<60)&(V>=150)]=2; k[(H>=35)&(H<=95)&(S>=35)&(V>=50)]=3
    best=0
    for m in (k,k.T):
        n=m.shape[1]; hit=0
        for c in range(0,n,4):
            v=m[:,c]; cut=np.flatnonzero(np.diff(v))+1; runs=[(int(a[0]),len(a)) for a in np.split(v,cut)]; big=[(q,l) for q,l in runs if l>=max(5,len(v)*.012)]
            runs=[]; gap=0
            for q,l in [(int(a[0]),len(a)) for a in np.split(v,cut)]:
                if q and l>=6: runs.append((q,gap,l)); gap=0
                else: gap+=l
            for a,b,e in zip(runs,runs[1:],runs[2:]):
                if (a[0],b[0],e[0]) in((1,2,3),(3,2,1)) and b[1]<=14 and e[1]<=14 and max(a[2],b[2],e[2])<=3*min(a[2],b[2],e[2]): hit+=1; break
        best=max(best,hit*4/n)
    return best

def test_no_picture_has_the_colours_of_the_flag_in_order():
    """The drawn picture is read, not the names in its code: a pattern of orange, white and green in stripes is found wherever it stands."""
    import cv2, numpy as np
    flag = np.full((180, 270, 3), 90, np.uint8); flag[40:70], flag[70:100], flag[100:130] = (51, 153, 255), (255, 255, 255), (8, 136, 19); assert _flag_lines(flag) > .9 and _flag_lines(flag[::-1]) > .9 and _flag_lines(flag.transpose(1, 0, 2)) > .9
    seen = {i: _flag_lines(cv2.imdecode(np.frombuffer(b, np.uint8), cv2.IMREAD_COLOR)) for i, b in L.PICS.items()}; assert not {i: round(n, 2) for i, n in seen.items() if n > .25}

def test_no_look_of_a_flag_or_a_rite():
    js = L.FILES["g_fest.js"].decode()
    for n in ("ribbons", "hillbunting", "bunting", "ribbon", "kiteribbon", "fortflag", "ricefeet", "redcrown", "maskcloth", "twoband", "prayerflags"): assert not re.search(rf"\b{n}\b", js), n
    for i in ("republic-day", "independence-day"): assert F.book()["by"][i]["look"][2:4] != ["#FF9A3D", "#2FA35A"]

def test_every_suggested_day_has_a_source_and_waits():
    a = F.almanac(); assert all(r["src"] in a["sources"] and r["id"] in F.book()["by"] and F._day(r["date"]) and r["date"][:4] in ("2027", "2028") for r in a["rows"]) and all(s["url"].startswith("https://") or k.startswith("p-") and not s["official"] for k, s in a["sources"].items())
    assert all("say" in s and not (s["official"] and not re.search(r"\.(gov|nic)\.in/", s["url"])) for s in a["sources"].values()) and all(r.get("moon") for r in a["rows"] if r["id"] in ("eid-al-fitr", "eid-al-adha", "muharram", "milad-un-nabi"))
    assert ids({}, "TN", D(2027, 1, 15)) == [] and ids(v(("pongal", "2027-01-15", [])), "TN", D(2027, 1, 15)) == ["pongal"]      # only after someone said yes
    assert ids({}, "TN", D(2027, 1, 26)) == [] and ids({"fixed": {"republic-day": {"by": "a"}}}, "TN", D(2027, 1, 26)) == ["republic-day"]      # a fixed day too
    assert ids({"fixed": {"delhi-day": {"by": "a"}}}, "DL", D(2027, 11, 1)) == [] and {x["id"] for x in ALL if x.get("day") and F.two(x["id"])} >= {"aadi-perukku", "phool-dei", "rajasthan-day", "surajkund-mela", "delhi-day"}      # one its own note doubts waits for a second person
    two = {k[0] for k in F.differ() if k[1][:4] == "2027"}; assert {"navratri", "milad-un-nabi", "dahi-handi", "hola-mohalla", "sarhul", "harela"} <= two      # the lists name two days: both are kept, none shows by itself
    assert ids({}, "UK", D(2027, 7, 16)) == [] and ids({}, "UK", D(2027, 7, 17)) == []

def test_who_leads_and_where():
    p = v(("onam", "2027-08-15", []), ("milad-un-nabi", "2027-08-15", []), ("milad-un-nabi", "2027-08-14", ["KL"]), ("diwali", "2027-10-29", []), ("diwali", "2027-10-28", ["TN"]))
    assert ids(p, "KL", D(2027, 8, 15))[:2] == ["independence-day", "onam"] and ids(p, "KL", D(2027, 8, 14))[0] == "milad-un-nabi" and "onam" in ids(p, "KL", D(2027, 8, 14))      # its own day before the days around it
    assert "onam" not in ids(p, "PB", D(2027, 8, 15)) and ids(p, "TN", D(2027, 10, 28))[0] == "diwali" and F.live(p, "TN", D(2027, 10, 28))[0]["n"] == 0 and F.live(p, "PB", D(2027, 10, 28))[0]["n"] == -1
    q = v(("holi", "2027-04-14", []), ("puthandu", "2027-04-14", []), ("easter", "2027-04-14", [])); assert ids(q, "TN", D(2027, 4, 14))[0] == "puthandu"      # the state's own first
    assert ids({**q, "order": ["easter", "holi"]}, "PB", D(2027, 4, 14))[0] == "easter" and ids({**q, "order": ["holi", "easter"]}, "PB", D(2027, 4, 14))[0] == "holi"      # else the order staff set
    assert ids({**q, "off": ["puthandu"]}, "TN", D(2027, 4, 14))[0] != "puthandu" and ids({**q, "stop": True}, "TN", D(2027, 4, 14)) == []
    assert ids(v(("onam", "2027-09-12", [])), "TS", D(2027, 6, 2)) == ["telangana-day"]      # both codes of one state

def test_a_quiet_day_keeps_the_original_look():
    p = v(("diwali", "2027-06-16", []), ("muharram", "2027-06-16", [])); assert F.person(p, {}, "UP", D(2027, 6, 16)) is None and F.person(p, {"hide": ["muharram"]}, "UP", D(2027, 6, 16)) is None and F.person(p, {"mode": "one", "one": "diwali"}, "UP", D(2027, 6, 16)) is None
    r = v(("raja-parba", "2027-06-15", ["OD"])); assert F.person(r, {}, "OD", D(2027, 6, 16)) is None and F.person(r, {}, "OD", D(2027, 6, 15))["fall"]      # Muharram is only suggested yet: it already holds the cheerful look back
    b = v(("baisakhi", "2028-04-13", [])); assert F.person(b, {}, "PB", D(2028, 4, 13)) is None and F.person(b, {"home": "PB"}, "DL", D(2028, 4, 13)) is None
    c = {c["key"]: c for c in F.clashes(b, D(2028, 1, 2), 300)}; assert c["jallianwala-remembrance|2028-04-13"]["with"][0]["id"] == "baisakhi" and c["jallianwala-remembrance|2028-04-13"]["to"] == ""
    yes = {**b, "clash": {"jallianwala-remembrance|2028-04-13": {"to": "festival", "by": "a"}}}; assert F.person(yes, {}, "PB", D(2028, 4, 13))["id"] == "baisakhi" and F.person(yes, {}, "PB", D(2028, 4, 13))["fall"] == "" and F.person({**b, "clash": {"jallianwala-remembrance|2028-04-13": {"to": "quiet"}}}, {}, "PB", D(2028, 4, 13)) is None
    assert F.person({"dates": []}, {}, "UP", D(2027, 1, 30)) is None and F.quiet({}, ["UP"], D(2027, 1, 30)) == "quiet" and F.quiet({"off": ["martyrs-day"]}, ["UP"], D(2027, 1, 30)) == ""

def test_a_theme_made_by_hand_goes_after_quiet_days_and_the_persons_choice():
    camp = {"key": "holi", "name": "Holi", "startAt": 0, "endAt": 4e12, "theme": {"social": {"accent": "#C2185B", "gradient": ["#C2185B", "#FF9800"]}}}; h = lambda p, d=D(2027, 3, 3), st="UP": F.by_hand(v(), p, st, d, camp)
    assert h({})["hand"] and h({})["fall"] and h({"mode": "still"})["fall"] == "" and h({}, D(2027, 1, 30)) is None
    assert h({"hide": ["holi"]}) is None and h({"mode": "one", "one": "onam"}) is None and h({"mode": "one", "one": "holi"}) and h({"mode": "original"}) is None and h({"noFestivals": True}) is None

def test_why_this_look_and_its_picture():
    p = v(("eid-al-fitr", "2027-03-10", [])); x = F.person(p, {}, "UP", D(2027, 3, 10)); assert x["why"] == {"cls": "public", "states": [], "source": "LoopVib's team", "moon": True} and x["pic"] == f"live-engine/{L.MARK}/fest/eid-al-fitr.webp"
    assert "test" not in str(x) and F.why(F.book()["by"]["eid-al-fitr"], D(2027, 3, 10), {"src": "dopt", "source": "as named in the owner's page"})["source"] == "Central Government holiday list"      # never what staff typed
    assert F.person(v(), {}, "TN", D(2027, 1, 26))["why"] == {"cls": "public", "states": []} and F.person({"fixed": FIX, "over": {"republic-day": {"look": F.book()["by"]["diwali"]["look"]}}}, {}, "TN", D(2027, 1, 26))["pic"] == ""      # other colours than the picture has
    assert set(L.PICS) == {x["id"] for x in ALL if x["scene"] != "none"} and all(b[:4] == b"RIFF" and len(b) < 60_000 for b in L.PICS.values())

def test_put_on_by_hand_for_one_day():
    p = {"hand": {"id": "onam", "date": "2027-03-03"}}; assert "onam" not in ids(p, "KL", D(2027, 3, 3)); p["looked"] = ["onam"]; assert ids(p, "KL", D(2027, 3, 3))[0] == "onam" and "onam" not in ids(p, "PB", D(2027, 3, 3)) and "onam" not in ids(p, "KL", D(2027, 3, 4))

def test_only_checked_words_are_shown():
    x = F.book()["by"]["gudi-padwa"]; assert F.shown_words({}, x, "kok") is None and F.shown_words({"okay": {"gudi-padwa|kok": {}}}, x, "kok") and F.shown_words({}, x, "mr") is None and F.shown_words({}, x, "en")
    n = {"over": {"gudi-padwa": {"greet": {"ta": "new", "en": "Changed"}}}}; r = F.row(n, "gudi-padwa"); assert F.shown_words(n, r, "ta") is None and r["greet"]["en"] == x["greet"]["en"] and F.row({**n, "okay": {"gudi-padwa|en": {}}}, "gudi-padwa")["greet"]["en"] == "Changed" and "greet" not in F.EDIT
    assert F.words(v(), F.book()["by"]["bank-closing"], "TN") == [] and "bank-closing" not in {q["id"] for q in F.ahead(v(), ["TN"], D(2027, 3, 1))}
    assert {w["lang"] for w in F.words({}, x, "MH")} == {"en"} and {w["lang"] for w in F.words({"okay": {"text:person|mr": {}, "gudi-padwa|mr": {}}}, x, "MH")} == {"en", "mr"}
    assert F.words({}, F.book()["by"]["muharram"], "UP") == []

def test_what_the_person_chose():
    p = v(("puthandu", "2027-04-14", []), ("vishu", "2027-04-14", []), ("holi", "2027-04-14", [])); d = D(2027, 4, 14); who = lambda c, st="TN": (F.person(p, c, st, d) or {}).get("id")
    assert who({}) == "puthandu" and who({"mode": "india", "hide": ["ambedkar-jayanti"]}) == "holi" and who({"home": "KL", "hide": ["puthandu"]}) == "vishu" and who({"mode": "one", "one": "vishu"}) == "vishu" and who({"mode": "original"}) is None and who({"noFestivals": True}) is None
    assert F.person(p, {"mode": "still"}, "TN", d)["fall"] == "" and F.person(p, {}, "TN", d)["fall"] == "petals" and who({}, "") == "ambedkar-jayanti"
    e = v(("diwali", "2027-10-29", []), ("diwali", "2027-10-27", ["TN"]), ("onam", "2027-09-12", [])); one = lambda i, st, d: F.person(e, {"mode": "one", "one": i}, st, d); assert one("diwali", "UP", D(2027, 10, 26)) is None and one("diwali", "UP", D(2027, 10, 29))["main"] and one("onam", "PB", D(2027, 9, 12))["id"] == "onam"      # the person's own state's day; another state's only for what is not kept at home
    k = v(("hola-mohalla", "2027-03-23", [])); assert F.person(k, {}, "PB", D(2027, 3, 23)) and F.person(k, {"communities": ["Hindu"]}, "PB", D(2027, 3, 23)) is None and F.person(k, {"district": "Ludhiana"}, "PB", D(2027, 3, 23))["id"] == "hola-mohalla"      # a district takes nothing away


def _at(monkeypatch, s): t = int(dt.datetime.fromisoformat(s + "+05:30").timestamp() * 1000); monkeypatch.setattr(M, "now_ms", lambda: t); return t

def test_the_settings_change_at_midnight_in_india(client, riya, monkeypatch):
    _fixed(); _state("KL"); assert "festival" not in client.get("/app-config", headers=riya).json()      # OFF: nothing is there
    with SessionLocal() as db: before = R.resolve(db, db.scalar(select(M.User).where(M.User.email == "riya@vibeloop.app")))["theme"]["hash"]
    _on(monkeypatch); _at(monkeypatch, "2027-08-14T23:59:00")
    with SessionLocal() as db:
        u = db.scalar(select(M.User).where(M.User.email == "riya@vibeloop.app")); c = R.resolve(db, u); f = c["festival"]
        assert c["theme"]["hash"] == before and f["now"] is None and f["next"]["id"] == "independence-day" and f["next"]["startAt"] == F.ms(D(2027, 8, 15)) and "own" not in f["next"]      # its Malayalam words wait for somebody who speaks it
        t = _at(monkeypatch, "2027-08-15T00:00:00"); f = R.resolve(db, u)["festival"]; assert f["now"]["id"] == "independence-day" and f["now"]["startAt"] == t and f["now"]["endAt"] == t + F.DAY and f["next"] is None
        _at(monkeypatch, "2027-08-16T00:00:01"); assert R.resolve(db, u)["festival"] == {"now": None, "next": None}
        db.merge(M.KV(ns="appcfg", key="themeCampaigns", value={"items": [{"key": "ours", "name": "Our day", "startAt": 0, "endAt": 4_000_000_000_000, "theme": {"social": {"accent": "#FFD700", "gradient": ["#FFD700", "#FF9933"]}}}]})); db.commit()
        _at(monkeypatch, "2027-08-15T10:00:00"); h = R.resolve(db, u)["festival"]["now"]; assert h["hand"] and h["name"] == "Our day" and contrast(h["colors"][0], "#FFFFFF") >= 4.5      # made by hand: before the calendar
        assert R.resolve(db, u)["theme"]["hash"] != before; db.merge(M.KV(ns=F.ME, key=u.id, value={"mode": "original"})); db.commit(); c = R.resolve(db, u); assert c["festival"]["now"] is None and c["theme"]["hash"] == before and "themeCampaign" not in c      # their own choice, also for the theme itself
        db.delete(db.get(M.KV, (F.ME, u.id))); db.commit(); _at(monkeypatch, "2027-01-30T10:00:00"); c = R.resolve(db, u); assert c["festival"]["now"] is None and c["theme"]["hash"] == before      # and a day of mourning

def test_staff_confirm_move_stop_and_go_back(client, riya, admin, monkeypatch):
    _on(monkeypatch); _state("TN"); _at(monkeypatch, "2027-01-02T09:00:00")
    assert client.get("/admin/festivals", headers=riya).status_code == 403 and client.put("/admin/festivals", headers=riya, json={"stop": True}).status_code == 403
    a = client.get("/admin/festivals", headers=admin).json(); assert len(a["items"]) == len(ALL) and any(r["id"] == "pongal" for r in a["ask"]) and [p["what"] for p in next(x for x in a["items"] if x["id"] == "pongal")["problems"]][0] == "No confirmed day ahead"
    assert (keys := {p["key"] for x in a["items"] for p in x["problems"]}) <= {"day", "contrast", "calm", "effect", "speaker", "language"} and {"day", "speaker"} <= keys and all(len({p["key"] for p in x["problems"]}) == len(x["problems"]) for x in a["items"])      # fixed names for the shared checks
    b = client.post("/admin/festivals/dates", headers=admin, json={"src": "doptr"}).json(); left = [r for r in b["ask"] if r["src"] == "doptr"]; assert all(r["differ"] for r in left) and next(x for x in b["items"] if x["id"] == "pongal")["days"] == [{"date": "2027-01-15", "states": []}]
    assert b["dates"][0]["by"] and b["dates"][0]["alone"] and "DoPT" in b["dates"][0]["source"] and b["past"][0]["v"] == 1
    m = client.post("/admin/festivals/dates", headers=admin, json={"rows": [{"id": "pongal", "date": "2027-01-14", "states": ["TN"], "source": "The state's own order"}]}).json(); assert {"date": "2027-01-14", "states": ["TN"]} in next(x for x in m["items"] if x["id"] == "pongal")["days"]
    see = client.get("/admin/festivals/see?state=TN&day=2027-01-14", headers=admin).json(); assert see["look"]["id"] == "pongal" and see["look"]["main"] and see["words"]
    assert client.get("/admin/festivals/see?state=PY&day=2027-01-14", headers=admin).json()["look"]["part"] == "Bhogi"
    for bad in ({"rows": [{"id": "pongal", "date": "2027-02-30", "source": "x y z"}]}, {"rows": [{"id": "nope", "date": "2027-02-03", "source": "somewhere"}]}, {"rows": [{"id": "pongal", "date": "2027-02-03", "source": ""}]}, {}): assert client.post("/admin/festivals/dates", headers=admin, json=bad).status_code == 422
    assert client.put("/admin/festivals", headers=admin, json={"over": {"muharram": {"fall": "confetti"}}}).status_code == 422 and client.put("/admin/festivals", headers=admin, json={"over": {"pongal": {"look": ["red"]}}}).status_code == 422
    w = client.post("/admin/festivals/words", headers=admin, json={"id": "gudi-padwa", "lang": "kok"}).json(); assert w["okay"]["gudi-padwa|kok"]["by"]
    many = client.post("/admin/festivals/words", headers=admin, json={"ids": ["pongal", "holi"], "lang": "ta"}).json()["okay"]; assert many["pongal|ta"]["by"] and client.post("/admin/festivals/words", headers=admin, json={"ids": ["nope"], "lang": "ta"}).status_code == 422
    assert client.put("/admin/festivals", headers=admin, json={"hand": "muharram"}).status_code == 422 and client.put("/admin/festivals", headers=admin, json={"hand": "onam"}).status_code == 409; _seen("onam"); assert client.put("/admin/festivals", headers=admin, json={"hand": "onam"}).json()["hand"]["by"] and client.put("/admin/festivals", headers=admin, json={"hand": ""}).json()["hand"] is None
    sar = next(r for r in client.get("/admin/festivals", headers=admin).json()["ask"] if r["id"] == "sarhul"); assert sar["differ"][0]["date"] != sar["date"]; client.post("/admin/festivals/dates", headers=admin, json={"src": sar["src"]}); assert any(r["id"] == "sarhul" for r in client.get("/admin/festivals", headers=admin).json()["ask"])
    assert client.post("/admin/festivals/words", headers=admin, json={"who": "person", "lang": "ta", "text": "no place for it"}).status_code == 422
    s = client.put("/admin/festivals", headers=admin, json={"stop": True, "on": {"holi": False}, "order": ["pongal"]}).json(); assert s["stop"] and client.get("/admin/festivals/see?state=TN&day=2027-01-14", headers=admin).json()["look"] is None
    back = client.post(f"/admin/festivals/back/{s['past'][0]['v']}", headers=admin).json(); assert not back["stop"] and next(x for x in back["items"] if x["id"] == "holi")["on"]
    with SessionLocal() as db: assert db.scalar(select(M.Audit).where(M.Audit.action == "festival.looks"))

def test_nothing_is_worn_before_somebody_looked_at_it(client, riya, admin, monkeypatch):
    """S32.30: by hand only after a named person looked at the look as it is now; a change asks again; the stop and a quiet day never wait."""
    _on(monkeypatch); _state("KL"); _fixed(); _at(monkeypatch, "2027-03-03T09:00:00"); put = lambda **b: client.put("/admin/festivals", headers=admin, json=b); item = lambda: next(x for x in client.get("/admin/festivals", headers=admin).json()["items"] if x["id"] == "onam")      # noqa: E731
    say = lambda ok=True: client.post("/admin/look-checks/seen", headers=admin, json={"kind": "festival", "id": "onam", "look": {k: item()[k] for k in ("look", "fall", "icon")}, "ok": ok, "note": "" if ok else "too dark"}); now = lambda: (client.get("/app-config", headers=riya).json()["festival"]["now"] or {}).get("id")      # noqa: E731
    r = put(hand="onam"); assert r.status_code == 409 and "Onam" in r.json()["detail"] and item()["seen"] is None and now() is None
    assert say(False).status_code == 200 and item()["seen"]["ok"] is False and put(hand="onam").status_code == 409
    assert say().status_code == 200 and item()["seen"]["same"] and item()["seen"]["by"]; assert put(hand="onam").status_code == 200 and now() == "onam"
    assert put(over={"onam": {"fall": "stars"}}).status_code == 200 and item()["seen"]["same"] is False and now() is None; assert say().status_code == 200 and now() == "onam"      # changed: it waits, looked again: it is back
    assert put(hand="onam", over={"onam": {"fall": "rain"}}).status_code == 409 and item()["fall"] == "stars"      # not both in one step, and nothing half
    assert put(over={"onam": None}).status_code == 200 and put(stop=True).status_code == 200 and put(stop=False, hand="").status_code == 200

def test_letters_of_a_festival():
    assert {x["type"] for x in ALL} == {"jakarta", "outfit", "manrope", "sora"} and all(x["type"] == "jakarta" for x in ALL if x.get("calm")); fonts = (ROOT / "mobile/src/lib/videoLook.ts").read_text(); assert all(f"key: '{x['type']}'" in fonts for x in ALL)
    assert F.person(v(), {}, "TN", D(2027, 1, 26))["type"] == "manrope" and F._hand({"key": "x", "startAt": 0, "endAt": 1, "name": "Onam"})["type"]

def test_shared_icons_are_there():
    app = (ROOT / "mobile/app.json").read_text(); picker = (ROOT / "mobile/src/components/AppIconPicker.tsx").read_text(); got = {x["icon"] for x in ALL if x.get("icon")}
    assert len(got) > 5 and all(re.search(rf"\b{i}\b", app) and re.search(rf"\b{i}\b", picker) for i in got) and not any(x.get("icon") for x in ALL if x["scene"] == "none")

def test_no_flag_colours():
    ts = (ROOT / "admin/src/festivals.ts").read_text(); wear = (ROOT / "backend/app/data/avatar_wear.json").read_text().upper(); rows = [l for l in ts.split("['") if l.startswith(("republic-day", "independence-day"))]; assert len(rows) == 2 and not any(c in l for l in rows for c in ("#FF9933", "#138808")) and "#138808" not in wear and "#FF9933" not in wear

def test_two_people_check_a_moving_day(client, riya, admin, monkeypatch):
    _on(monkeypatch); _state("TN"); _at(monkeypatch, "2027-01-02T09:00:00"); post = lambda h, **b: client.post("/admin/festivals/dates", headers=h, json=b)
    with SessionLocal() as db:
        one = db.scalar(select(M.User).where(M.User.role == "owner")); was = {}
        for n, role in ((one.id, "super_admin"),): u = db.get(M.User, n); was[n] = u.role; u.role = role
        r = db.scalar(select(M.User).where(M.User.email == "riya@vibeloop.app")); was[r.id] = r.role; r.role = "super_admin"; db.commit(); a, b = one.handle, r.handle
    from app import perms; monkeypatch.setattr(perms, "granular_on", lambda *_a, **_k: True)
    try:
        day = {"id": "pongal", "date": "2027-01-15", "source": "DoPT list"}; x = post(admin, rows=[day]).json(); assert x["dates"] == [] and x["half"][0]["by"] == a and next(q for q in x["ask"] if q["id"] == "pongal" and not q["states"] and q["date"] == "2027-01-15")["half"] == a
        assert [p["what"] for p in next(q for q in x["items"] if q["id"] == "pongal")["problems"]][0] == "Waits for a second person" and "Another person" in post(admin, rows=[day]).json()["detail"]
        y = post(riya, rows=[day]).json(); assert (y["dates"][0]["by"], y["dates"][0]["by2"]) == (a, b) and "alone" not in y["dates"][0] and client.get("/admin/festivals/see?state=TN&day=2027-01-15", headers=admin).json()["look"]["id"] == "pongal"
        assert "republic-day" in y["wait"] and "delhi-day" in y["doubted"]; z = post(admin, fixed=True).json(); assert z["wait"] == [] and "delhi-day" in z["doubted"] and client.get("/admin/festivals/see?state=TN&day=2027-01-26", headers=admin).json()["look"]["id"] == "republic-day"
        assert "delhi-day" in post(admin, fixed_ids=["delhi-day"]).json()["doubted"] and post(admin, fixed_ids=["delhi-day"]).status_code == 422 and "delhi-day" not in post(riya, fixed_ids=["delhi-day"]).json()["doubted"] and "republic-day" in post(riya, fixed_off=["republic-day"]).json()["wait"]
        q = client.put("/admin/festivals", headers=admin, json={"clash": {"muharram|2027-06-16": "festival"}}).json(); assert next(c for c in q["clash"] if c["id"] == "muharram")["to"] == "festival" and client.put("/admin/festivals", headers=admin, json={"clash": {"holi|2027-06-16": "festival"}}).status_code == 422
    finally:
        with SessionLocal() as db:
            for n, role in was.items(): db.get(M.User, n).role = role
            db.commit()

def test_the_person_page_and_the_older_lists(client, riya, admin, monkeypatch):
    _fixed(); _state("TN"); assert client.get("/me/festivals", headers=riya).status_code == 404 and client.put("/me/festivals", headers=riya, json={"mode": "india"}).status_code == 404
    _on(monkeypatch, "festivalFrame", "regionalCalendar", "festivalFlow"); _at(monkeypatch, "2027-01-15T09:00:00")
    client.post("/admin/festivals/dates", headers=admin, json={"rows": [{"id": "pongal", "date": "2027-01-15", "source": "DoPT list"}]}); client.post("/admin/festivals/words", headers=admin, json={"id": "pongal", "lang": "ta"})
    me = client.get("/me/festivals", headers=riya).json(); assert me["now"]["id"] == "pongal" and "பொங்கல்" in me["now"]["own"] and me["items"][0]["id"] == "pongal" and me["mine"] == {}
    f = client.get("/me/festival-frame", headers=riya).json()["frame"]; assert f["key"] == "pongal" and f["colors"]["accent"] == me["now"]["colors"][0]
    assert client.get("/glow/festival?state=TN", headers=riya).json()["festival"]["key"] == "pongal" and client.get("/glow/calendar?state=TN", headers=riya).json()["items"][0]["key"] == "pongal"
    assert client.get("/me/season", headers=riya).json()["festivals"][0] == {"name": "Pongal", "date": "2027-01-15", "today": True}
    assert {w["who"] for w in client.get("/me/festivals/words?id=pongal", headers=riya).json()["items"]} == set(F.WHO)
    h = client.put("/me/festivals", headers=riya, json={"hide": ["pongal"], "home": "kl"}).json(); assert h["now"] is None and h["mine"] == {"hide": ["pongal"], "home": "KL"} and any(x["id"] == "kerala-piravi" for x in h["items"])
    assert client.put("/me/festivals", headers=riya, json={"home": "ZZ"}).status_code == 422 and client.put("/me/festivals", headers=riya, json={"hide": ["nope"]}).status_code == 422
    assert client.put("/me/festivals", headers=riya, json={"hide": [], "home": None}).json()["mine"] == {}
    assert client.post("/me/festivals/used", headers=riya, json={"id": "pongal", "what": "card"}).status_code == 200
    assert client.post("/me/festivals/sticker", headers=riya, json={"id": "pongal"}).status_code == 404; _on(monkeypatch, "stickerStudio", "photoSticker")      # only where people have their own stickers
    st = client.post("/me/festivals/sticker", headers=riya, json={"id": "pongal"}).json(); assert st["url"].endswith(".png") and client.get("/me/photo-stickers", headers=riya).json()["items"][0]["id"] == st["id"] and client.post("/me/festivals/sticker", headers=riya, json={"id": "muharram"}).status_code == 404
    use = next(x for x in client.get("/admin/festivals", headers=admin).json()["items"] if x["id"] == "pongal")["use"]; assert use == {"hidden": 1, "card": 1, "sticker": 1}

def test_days_staff_typed_before_still_count(client, riya, admin, monkeypatch):
    _state("TN"); _on(monkeypatch); _at(monkeypatch, "2027-01-15T09:00:00"); now = lambda: F.current(db, db.scalar(select(M.User).where(M.User.email == "riya@vibeloop.app")))
    assert client.put("/admin/season", headers=admin, json={"festival_dates": {"TN": {"Pongal": "2027-01-15"}}}).status_code == 200
    with SessionLocal() as db: assert now() is None and F.pack(db)["half"][0]["id"] == "pongal"      # typed there, but by no name: it waits for a check here
    client.post("/admin/festivals/dates", headers=admin, json={"rows": [{"id": "pongal", "date": "2027-01-15", "states": ["TN"], "source": "The state's list"}]})
    with SessionLocal() as db: assert now()["id"] == "pongal"
    with SessionLocal() as db: db.merge(M.KV(ns=F.NS, key="all", value={"dates": [{"id": "pongal", "date": "2026-01-15", "states": ["TN"], "by": "a", "by2": "b"}]})); db.commit(); assert F.pack(db)["half"][0]["date"] == "2027-01-15"      # another year's day does not hide this one

def test_raji_tells_and_never_switches(client, riya, monkeypatch):
    _fixed(); uid = _state("KL"); _at(monkeypatch, "2027-08-14T09:00:00")
    with SessionLocal() as db:
        u = db.get(M.User, uid); assert F.raji_ask(db, u, "which festival is next") is None
        _on(monkeypatch); db.info.clear(); a = F.raji_ask(db, u, "which festival is next"); assert "Independence Day on 15 August" in a["say"] and a["open"] == "FestivalDays" and F.raji_ask(db, u, "open festival card") is None and not any(F.raji_ask(db, u, q) for q in ("what is the time", "what should I wear for the festival", "what is the story of Diwali festival", "next festival gift ideas to buy"))
        monkeypatch.setattr(realtime, "feature", lambda *_a, **_k: True); assert F.raji_ask(db, u, "open festival card")["params"] == {"kind": "festivalScene"}

def test_the_scene_draws_every_festival():
    js = (ROOT / "backend/app/assets/live/g_fest.js").read_text(); scenes = set(re.findall(r"^SC\.(\w+)=", js, re.M)); arts = set(re.findall(r"^AR\.(\w+)=", js, re.M))
    page = set(re.findall(r"^    (\w+)\(\) \{", js, re.M)); used = {x["scene"] for x in ALL} - {"none"}; assert {q[5:] for q in used if q.startswith("page:")} <= page and {q for q in used if not q.startswith("page:")} <= scenes and {x["art"] for x in ALL if not x["scene"].startswith("page:")} <= arts and ENG.ENGINES[0][0] == "festivalScene"


def test_the_six_things_in_3d_fit_the_day():
    by = F.book()["by"]; t = lambda i: [x.rsplit("/t_", 1)[-1][:-5] for x in F.things(by[i])]; web = L.FILES
    assert {f"a/t_{k}.webp" for k in F.THINGS} <= set(web) and all(len(web[f"a/t_{k}.webp"]) < 15_000 for k in F.THINGS)
    assert t("pongal") == ["pot"] and t("diwali") == ["lamp"] and t("durga-puja") == ["drum"] and t("uttarayan") == ["kite"] and t("christmas") == ["star"] and "basket" in t("bathukamma")
    assert all(len(F.things(x)) <= 2 and (not F.things(x) or (x["kind"] != "remembrance" and not x.get("calm"))) for x in ALL) and t("muharram") == t("good-friday") == [] and sum(bool(F.things(x)) for x in ALL) > 60
