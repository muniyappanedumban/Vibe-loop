"""users.settings / users.social: wrong types are refused on write and harmless on read, for the person and for everyone else."""
import itertools, json
import pytest
from sqlalchemy import create_engine, select, text
from sqlalchemy.orm import Session
from app import models as M
from app.db import SessionLocal
from tests.conftest import login

JUNK = ["x", "", 0, 1, -1, 1.5, 1e300, True, False, None, [], [1], [None], ["a", 1, None, {}], {}, {"a": 1}, {"x": {"y": "z"}}, [[]], "\x00", 10**18]
KEYS = {"settings": ["hush", "quietHours", "push", "activity", "privacyRules", "notifRules", "focus", "storageTools", "personalization", "nominee", "safeSearch",
                     "allowDuets", "recallClearedAt", "restrictedUntil", "suspendedAt", "guardianConsent"],
        "social": ["privacy", "reactionPack", "lessons", "interests", "feedDial", "adPrefs", "onboarding", "profileMood", "vibe"]}
DEEP = {"settings": {"hush": ["photoVisibility", "whoCanCall", "notif", "typingVisible", "autoDownload"], "quietHours": ["on", "from", "to", "tzOffsetMin"], "push": ["messages"],
                     "privacyRules": ["hideOnlineFrom", "hideLastSeenFrom", "typingOffChats"], "notifRules": ["priority", "mentionOnly", "sounds", "digest"],
                     "focus": ["active", "until", "stats", "modes"], "storageTools": ["warnBytes", "overrides"], "personalization": ["activity", "at"], "activity": ["likes"]},
        "social": {"privacy": ["commentGuard", "guardWords", "searchEngines"], "feedDial": ["friends", "boosts"], "adPrefs": ["personalized", "hidden"], "onboarding": ["step"]}}


def rows():
    for kind in KEYS:
        yield from ((kind, j) for j in JUNK if j is not None)                                             # the whole column
        yield from ((kind, {k: j}) for k, j in itertools.product(KEYS[kind], JUNK))
        for k, subs in DEEP[kind].items(): yield from ((kind, {k: {s: j, "on": True, "from": 22, "to": 7} if k == "quietHours" and s == "tzOffsetMin" else {s: j}}) for s, j in itertools.product(subs, JUNK))
        yield from ((kind, {"focus": {"modes": {"sleep": {f: j}}}}) for f, j in itertools.product(["mute", "allowContacts", "allowChats", "allowGroups", "schedule"], JUNK) if kind == "settings")
        yield from ((kind, {"notifRules": {"sounds": {"chat:c": {"sound": j}}}}) for j in JUNK if kind == "settings")


def load(kind, value):
    """A real round trip: raw insert, ORM read."""
    with Session(ENG) as db:
        db.execute(text("delete from users"))
        db.execute(text("insert into users (id,email,handle,name,role,password_hash,avatar_chat,verified,suspended,settings,social,profile) values ('x','x','@x','x','creator','!','/media/a.png',1,0,:s,:o,'{}')"),
                   {"s": json.dumps(value if kind == "settings" else {}), "o": json.dumps(value if kind == "social" else {})})
        db.commit(); u = db.scalars(select(M.User)).one(); db.expunge_all(); return u


ENG = create_engine("sqlite://")
with ENG.begin() as _c: _c.execute(text("create table users (" + ", ".join(f'"{c.name}"' for c in M.User.__table__.columns) + ")"))


def readers():
    from app import ads_auction as AA, calls, focus_modes as F, notif_rules as NR, privacy_rules as PR, public_site as PS, push, ranking as RK, routes_advertisers as RA, routes_hush_settings as HS, spark_boost as SB, storage_tools as ST, v2common as V
    import datetime as dt
    now = dt.datetime(2026, 1, 5, 23, tzinfo=dt.timezone.utc)
    def comment(u): g = (u.social or {}).get("privacy") or {}; return any(w.lower() in "t" for w in g.get("guardWords", ["spam"])) and g.get("commentGuard", True)
    def presence(u): r = PR.rules(u); return set(r["hideOnlineFrom"]), set(r["hideLastSeenFrom"]), "c" in r["typingOffChats"]
    def rulesets(u): r = NR.rules(u); return "x" in r["priority"], "c" in r["mentionOnly"], (r["sounds"].get("chat:c") or {}).get("sound"), r["digest"].get("on")
    def focus(u):
        d = F.data(u); hash(d["active"]); int(d["stats"].get("sleep", 0)); (d["until"] or 0) > 1
        for m in d["modes"].values(): F._sched_on(m.get("schedule"), now); m["mute"].get("hush"); "x" in m["allowContacts"]; "c" in m["allowChats"] or "c" in m["allowGroups"]; set(m["allowContacts"])
    def photo(u): V.VIEWER.set({"id": "other", "lsv": True}); return V.photo_visible(u)
    def call(u):
        keep = calls.blocked_between, calls.are_friends
        calls.blocked_between, calls.are_friends = (lambda *a: False), (lambda *a: True)
        try: return calls.can_call(None, M.User(id="a", suspended=False), u)
        finally: calls.blocked_between, calls.are_friends = keep
    def hush(u): h = HS.hush_of(u); h["notif"].get("groups"); h["autoDownload"].get("wifi"); hash(h["photoVisibility"])
    return {"photo in lists": photo, "call permission": call,
            "hush settings": hush, "quiet hours": lambda u: push.in_quiet_hours(u.settings or {}, now), "push gate": lambda u: push.hush_gate(None, u, "call", {}),
            "push category": lambda u: ((u.settings or {}).get("push") or {}).get("messages"), "notif rules": rulesets, "presence": presence, "focus": focus, "storage": lambda u: bool(ST.prefs(u)["warnBytes"]) and 1 >= ST.prefs(u)["warnBytes"],
            "activity": lambda u: ((u.settings or {}).get("activity") or {}).get("likes"), "personalization": RK.personalization, "ads": AA.personalized, "hidden ads": RA.hidden_ads,
            "boosts": lambda u: ((u.social or {}).get("feedDial") or {}).get("boosts"), "public site": PS.indexable_user, "comment guard": comment, "interests": lambda u: {str(x).lower() for x in (u.social or {}).get("interests") or []}}


def test_no_stored_value_can_break_any_reader():
    R, n, bad = readers(), 0, {}
    for kind, v in rows():
        u = load(kind, v); n += 1
        for name, f in R.items():
            try: f(u)
            except Exception as e: bad.setdefault(name, f"{kind} {str(v)[:60]}: {type(e).__name__}")
    assert n > 800 and not bad, (n, bad)


def test_good_values_come_through_untouched():
    good = {"hush": {"photoVisibility": "friends", "whoCanCall": "nobody", "notif": {"groups": False}, "future": [1]}, "quietHours": {"on": True, "from": 22, "to": 7, "tzOffsetMin": 330},
            "push": {"social": False}, "notifRules": {"priority": ["u1"], "sounds": {"chat:c": {"sound": "bell"}}, "digest": {"on": True, "everyMin": 60}},
            "focus": {"active": "sleep", "modes": {"sleep": {"allowContacts": ["u1"], "schedule": {"on": True, "from": 22, "to": 7, "days": [0, 6]}}}, "stats": {"sleep": 3}},
            "privacyRules": {"hideOnlineFrom": ["u4"]}, "quickTaps": ["a"], "aiMonthlyCap": 500, "language": "Hinglish", "someFutureKey": {"a": [1, "b"]}}
    assert load("settings", good).settings == good
    soc = {"privacy": {"commentGuard": True, "guardWords": ["spam"], "searchEngines": True}, "reactionPack": [7, 42], "feedDial": {"friends": 0.5, "hype": 1}, "adPrefs": {"personalized": False, "hidden": ["c1"]}}
    assert load("social", soc).social == soc


def test_a_bad_part_does_not_take_the_good_parts_with_it():
    u = load("settings", {"hush": {"photoVisibility": 5, "whoCanCall": "nobody"}, "quietHours": "x", "keep": 1})
    assert u.settings == {"hush": {"whoCanCall": "nobody"}, "keep": 1}                                   # the privacy choice that was valid is kept
    assert load("settings", {"privacyRules": {"hideOnlineFrom": ["u4", 5, None]}}).settings == {"privacyRules": {"hideOnlineFrom": ["u4"]}}


def test_selecting_the_column_alone_is_cleaned_too():
    load("settings", {"hush": "x", "lang": "ta"})
    with Session(ENG) as db: assert db.execute(select(M.User.settings)).scalar_one() == {"lang": "ta"}


# what the app in this repo really sends (useStore.setSetting, QuickTaps, useSocial.prefs) and the older whole-object echo
APP = [{"biometric": True}, {"whoCanJoin": "invite"}, {"defaultVisibility": "unlisted"}, {"aiEnabled": True}, {"aiMonthlyCap": 500}, {"renderQuality": "1080p"}, {"autosaveSec": 15}, {"language": "Hinglish"},
       {"minPayout": 500}, {"currency": "INR"}, {"quickTaps": ["a", "b"]}, {"quietHours": {"on": True, "from": 22, "to": 7}}, {"quietHours": False},
       {"pushLoops": True, "pushReactions": True, "pushEarnings": True, "pushSystem": True, "quietHours": False, "biometric": True, "mfa": False, "whoCanJoin": "invite", "minPayout": 500, "dark": False}]
SOC = [{"privacy": {"privateAccount": False, "teenSpace": False, "hideLikes": False, "commentGuard": True, "guardWords": ["spam"], "msgRequests": True}, "reactionPack": [7, 42], "lessons": [], "profileMood": 118, "bio": "hi"},
       {"privacy": None, "reactionPack": None, "lessons": [], "profileMood": None}]


def test_unit_everything_the_app_sends_is_accepted():
    from app.user_json import accept
    for b in APP: accept("settings", dict(b))
    for b in SOC: accept("social", {k: v for k, v in b.items() if k != "bio"})
    assert "quietHours" not in accept("settings", {"quietHours": False, "biometric": True})


def test_unit_wrong_types_are_refused_without_repeating_the_value():
    from fastapi import HTTPException
    from app.user_json import accept
    for kind, k, v in [("settings", "hush", "s3cret"), ("settings", "quietHours", {"from": "22"}), ("settings", "privacyRules", {"hideOnlineFrom": "u1"}), ("settings", "notifRules", []), ("settings", "focus", {"modes": {"x": 1}}),
                       ("settings", "quietHours", {"tzOffsetMin": 10**12}), ("social", "privacy", {"guardWords": [1]}), ("social", "interests", "x"), ("social", "feedDial", {"friends": float("inf")})]:
        with pytest.raises(HTTPException) as e: accept(kind, {k: v})
        assert e.value.status_code == 422 and "s3cret" not in str(e.value.detail) and k in e.value.detail


def test_unit_keys_with_their_own_route_are_left_to_it():
    from app.user_json import accept
    assert accept("settings", {"nominee": {"name": "x"}, "personalization": {"crossModule": True}, "a": 1}) == {"a": 1}
    assert accept("social", {"adPrefs": {"personalized": True}, "vibe": "chill"}) == {"vibe": "chill"}


def test_the_repair_finds_exactly_the_bad_rows_and_changes_nothing_by_itself(monkeypatch, capsys):
    import scripts.repair_user_json as R
    rows = {"good": ({"hush": {"whoCanCall": "nobody"}}, {}), "bad1": ({"hush": "SECRET", "keep": 1}, {}), "bad2": ({}, {"privacy": []}), "bad3": ([], "x")}
    eng = create_engine("sqlite://")
    with eng.begin() as c:
        c.execute(text("create table users (id, settings, social)"))
        for i, (a, b) in rows.items(): c.execute(text("insert into users values (:i,:a,:b)"), {"i": i, "a": json.dumps(a), "b": json.dumps(b)})
    class Conn:                                                                        # Postgres hands JSON over already decoded; SQLite gives text
        def execute(self, q, p=None): return type("R", (), {"all": lambda s, r=ENG2(eng, q, p): r})()
    def ENG2(e, q, p):
        with e.connect() as c: return [(i, json.loads(a), json.loads(b)) for i, a, b in c.execute(q, p)]
    found = {(u, k): w for u, k, w in R.scan(Conn())}
    assert found == {("bad1", "settings"): ["hush"], ("bad2", "social"): ["privacy"], ("bad3", "settings"): ["(whole value)"], ("bad3", "social"): ["(whole value)"]}
    class Eng:
        def connect(self): return self
        def __enter__(self): return Conn()
        def __exit__(self, *a): return False
        def begin(self): raise AssertionError("must not write without --apply")
    monkeypatch.setattr(R, "engine", Eng()); assert R.main(False) == 0
    out = capsys.readouterr().out; assert "nothing changed" in out and "3 account(s)" in out and "SECRET" not in out and "bad1" not in out


# ---------- over HTTP ----------
def store_raw(uid, **cols):
    with SessionLocal() as db:
        for c, v in cols.items(): db.execute(text(f"update users set {c} = cast(:v as json) where id = :i"), {"v": json.dumps(v), "i": uid})
        db.commit()


@pytest.mark.parametrize("bad", [{"settings": {"hush": "x", "privacyRules": "x", "push": "x", "notifRules": [], "quietHours": "x", "focus": 1}, "social": {"privacy": "x", "adPrefs": [], "interests": 5, "feedDial": "x"}},
                                 {"settings": {"hush": {"photoVisibility": {}, "notif": "x"}, "quietHours": {"on": True, "tzOffsetMin": 10**15}}, "social": {"privacy": {"guardWords": [1, None]}}},
                                 {"settings": [], "social": "x"}])
def test_a_bad_row_in_a_shared_group_hurts_nobody(client, riya, bad):
    with SessionLocal() as db: db.get(M.User, "u4").avatar_chat = "/media/a.png"; db.commit()
    store_raw("u4", **bad); u1 = login(client, "u1@demo.vibeloop.app")
    for who in (riya, u1):
        for path in ("/conv", "/conv/cv_weekend/messages", "/conv/cv_weekend/group", "/friends", "/feed", "/bootstrap", "/notices"):
            r = client.get(path, headers=who); assert r.status_code == 200, (path, r.status_code, r.text[:120])
        assert client.post("/conv/cv_weekend/messages", headers=who, json={"text": "still fine"}).status_code == 200
    own = login(client, "u4@demo.vibeloop.app")                                                            # and that person can still use the app
    for path in ("/conv", "/me/hush-settings", "/me/focus", "/me/push-prefs", "/me/personalization", "/bootstrap"): assert client.get(path, headers=own).status_code == 200, path


def test_writes_refuse_wrong_types_and_keep_the_old_value(client, riya):
    assert client.put("/settings", headers=riya, json={"hush": {"whoCanCall": "nobody"}}).status_code == 200
    r = client.put("/settings", headers=riya, json={"hush": "x"}); assert r.status_code == 422
    with SessionLocal() as db: assert db.get(M.User, "usr_riya").settings["hush"] == {"whoCanCall": "nobody"}
    assert client.put("/social-prefs", headers=riya, json={"privacy": []}).status_code == 422


def test_the_app_is_not_refused(client, riya):
    for b in APP: assert client.put("/settings", headers=riya, json=b).status_code == 200, b
    for b in SOC: assert client.put("/social-prefs", headers=riya, json=b).status_code == 200, b


def test_only_the_audited_routes_write_these(client, riya):
    client.put("/settings", headers=riya, json={"nominee": {"name": "x", "relationship": "y", "contact": "zzzzz"}, "personalization": {"crossModule": True}})
    client.put("/social-prefs", headers=riya, json={"adPrefs": {"personalized": False}})
    with SessionLocal() as db: u = db.get(M.User, "usr_riya"); assert "nominee" not in u.settings and "personalization" not in u.settings and "adPrefs" not in u.social
    assert client.put("/me/personalization", headers=riya, json={"crossModule": True}).json()["crossModule"] is True
    assert client.put("/settings", headers=riya, json={"personalization": {"crossModule": False}, "language": "en"}).status_code == 200   # an old echo changes nothing
    with SessionLocal() as db: assert db.get(M.User, "usr_riya").settings["personalization"]["crossModule"] is True
