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
                     "allowDuets", "recallClearedAt", "restrictedUntil", "suspendedAt", "deleteAt", "deleteMovedAt", "deletedAt", "deletedBy", "totpLastStep", "guardianConsent"],
        "social": ["privacy", "reactionPack", "lessons", "interests", "feedDial", "adPrefs", "onboarding", "profileMood", "vibe", "vibeQuiz", "savedSearches"]}
DEEP = {"settings": {"hush": ["photoVisibility", "whoCanCall", "notif", "typingVisible", "autoDownload"], "quietHours": ["on", "from", "to", "tzOffsetMin"], "push": ["messages"],
                     "privacyRules": ["hideOnlineFrom", "hideLastSeenFrom", "typingOffChats"], "notifRules": ["priority", "mentionOnly", "sounds", "digest"],
                     "focus": ["active", "until", "stats", "modes"], "storageTools": ["warnBytes", "overrides"], "personalization": ["activity", "at"], "activity": ["likes"]},
        "social": {"privacy": ["commentGuard", "guardWords", "searchEngines"], "feedDial": ["friends", "boosts"], "adPrefs": ["personalized", "hidden"], "onboarding": ["step"], "savedSearches": ["glow", "hush"]}}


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
    def restr(u):
        s = u.settings or {}; n = 10**12
        (s.get("restrictedUntil") or 0) > n; s.get("suspendedAt") and n - s["suspendedAt"] > 5; s.get("deleteAt") and s["deleteAt"] <= n; s.get("totpLastStep", -1) >= 5; int(s.get("recallClearedAt") or 0); s.get("deletedBy")
    def hush(u): h = HS.hush_of(u); h["notif"].get("groups"); h["autoDownload"].get("wifi"); hash(h["photoVisibility"])
    return {"photo in lists": photo, "call permission": call,
            "hush settings": hush, "quiet hours": lambda u: push.in_quiet_hours(u.settings or {}, now), "push gate": lambda u: push.hush_gate(None, u, "call", {}),
            "push category": lambda u: ((u.settings or {}).get("push") or {}).get("messages"), "notif rules": rulesets, "presence": presence, "focus": focus, "storage": lambda u: bool(ST.prefs(u)["warnBytes"]) and 1 >= ST.prefs(u)["warnBytes"],
            "activity": lambda u: ((u.settings or {}).get("activity") or {}).get("likes"), "personalization": RK.personalization, "ads": AA.personalized, "hidden ads": RA.hidden_ads,
            "boosts": lambda u: ((u.social or {}).get("feedDial") or {}).get("boosts"), "public site": PS.indexable_user, "comment guard": comment, "restrictions": restr, "interests": lambda u: {str(x).lower() for x in (u.social or {}).get("interests") or []}}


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
    assert u.settings == {"hush": {"photoVisibility": "friends", "whoCanCall": "nobody"}, "keep": 1}     # the valid choice is kept, the unreadable one is private
    # hide lists lose only what is not text; every name in them stays
    assert load("settings", {"privacyRules": {"hideOnlineFrom": ["u4", 5, None, "u6", {}]}}).settings == {"privacyRules": {"hideOnlineFrom": ["u4", "u6"]}}


def test_a_sub_key_this_code_does_not_know_yet_is_kept():
    """Another branch may store a number or text beside the on/off switches; it must not vanish before its shape is listed here."""
    for v in ({"push": {"social": False, "budgetPerHour": 5}}, {"hush": {"notif": {"groups": False, "style": "soft"}, "autoDownload": {"maxMb": 20}, "allowUrgent": "friends"}},
              {"focus": {"modes": {"sleep": {"mute": {"hush": True, "level": 2}}}}}, {"storageTools": {"overrides": {"chat:c": {"photos": True, "maxMb": 5}}}}):
        assert load("settings", v).settings == v


def test_push_switches_cover_every_category():
    from app.push import CATEGORIES
    from app.user_json import SETTINGS
    assert set(CATEGORIES) <= set(SETTINGS["push"].fields)


def test_selecting_the_column_alone_is_cleaned_too():
    load("settings", {"push": "x", "lang": "ta"})
    with Session(ENG) as db: assert db.execute(select(M.User.settings)).scalar_one() == {"lang": "ta"}


# ---------- fail closed ----------
NOT_TEXT = [5, True, [], {}, 1.5, ["everyone"], "junk", "EVERYONE", ""]


@pytest.mark.parametrize("v", NOT_TEXT)
@pytest.mark.parametrize("k", ["photoVisibility", "whoCanCall"])
def test_closed_who(k, v):
    assert load("settings", {"hush": {k: v}}).settings["hush"][k] == "friends"


@pytest.mark.parametrize("v", ["x", 5, {}, [], "false"])
def test_closed_call_address(v):
    assert load("settings", {"hush": {"hideCallAddress": v}}).settings["hush"] == {"hideCallAddress": True}
    assert load("settings", {"hush": {"hideCallAddress": False}}).settings["hush"] == {"hideCallAddress": False}


@pytest.mark.parametrize("v", ["x", 5, [], True])
def test_closed_whole_objects(v):
    h = load("settings", {"hush": v}).settings["hush"]; assert (h["photoVisibility"], h["whoCanCall"], h["typingVisible"], h["notif"]["previews"]) == ("friends", "friends", False, False)
    p = load("social", {"privacy": v}).social["privacy"]; assert p["privateAccount"] and p["teenSpace"] and p["hideLikes"] and not p["searchEngines"]
    assert load("social", {"adPrefs": v}).social["adPrefs"] == {"personalized": False} and load("social", {"feedDial": v}).social["feedDial"] == {"boosts": False}
    assert load("settings", {"personalization": v}).settings["personalization"] == {"activity": False, "crossModule": False}
    s = load("settings", v) if not isinstance(v, bool) else load("settings", [1]); assert s.settings["hush"]["photoVisibility"] == "friends" and s.settings["allowDuets"] is False


@pytest.mark.parametrize("v", ["x", 5, {}, [], 0, "false"])
@pytest.mark.parametrize("k", ["privateAccount", "teenSpace", "hideLikes"])
def test_closed_private_account(k, v): assert load("social", {"privacy": {k: v, "commentGuard": False}}).social["privacy"] == {k: True, "commentGuard": False}


def test_absent_or_null_is_not_wrong():
    for v in ({}, {"hush": {}}, {"hush": None}, {"hush": {"photoVisibility": None}}, {"privacyRules": {"hideOnlineFrom": None}}):
        s = load("settings", v).settings; assert "photoVisibility" not in (s.get("hush") or {}) and "hideOnlineFrom" not in (s.get("privacyRules") or {})


@pytest.mark.parametrize("v", ["x", 5, {}, {"a": 1}, True])
def test_unreadable_hide_list_hides_from_everyone_and_stays_so(v, monkeypatch):
    from app import privacy_rules as PR, user_json as UJ
    monkeypatch.setattr(PR, "on", lambda *a: True)
    u = load("settings", {"privacyRules": {"hideOnlineFrom": v, "hideLastSeenFrom": ["u4"]}}); a, b = PR.hidden_presence(None, u)
    assert "anyone" in a and "u1" in a and b == {"u4"}
    again = load("settings", json.loads(json.dumps(u.settings))); assert "anyone" in PR.hidden_presence(None, again)[0]      # saved and read again
    r = PR.rules(u); r["hideOnlineFrom"] = ["u6"]; assert PR.hidden_presence(None, load("settings", {"privacyRules": json.loads(json.dumps(r))})) == ({"u6"}, {"u4"})   # until set again
    assert PR.typing_off(None, load("settings", {"privacyRules": {"typingOffChats": v}}), "any") and PR.receipts_off(None, load("settings", {"privacyRules": v if v != {"a": 1} and v != {} else "x"}), "any")


# ---------- restrictions ----------
RAW = ["x", {}, [], True, float(1e300), "2026-01-01", {"a": 1}]


def save_and_reload(u, change):
    """The real write path: the value goes through the column type's bind and result sides."""
    t = M.User.__table__.c.settings.type; s = dict(u.settings); change(s)
    return json.loads(json.dumps(t.process_bind_param(s, None)))


@pytest.mark.parametrize("v", RAW)
def test_an_unreadable_restriction_is_still_in_force(v):
    from app import routes_trust as RT
    u = load("settings", {"restrictedUntil": v}); assert RT.restricted(u) > M.now_ms()
    s = load("settings", {"suspendedAt": v, "deleteAt": v, "deletedAt": v, "totpLastStep": v}).settings
    assert s["suspendedAt"] and s["deletedAt"] and s["deleteAt"] > M.now_ms() and s["totpLastStep"] > M.now_ms()             # not lifted, not purged early, codes not replayable
    for at in (5, 8_888_888_888_888): assert load("settings", {"deleteAt": at, "deleteMovedAt": v}).settings["deleteAt"] == at      # when it was moved brings no erasure nearer and puts none off
    assert M.now_ms() - s["suspendedAt"] < 0                                                                                  # and nobody loses their appeal


@pytest.mark.parametrize("v", RAW)
@pytest.mark.parametrize("k", ["restrictedUntil", "suspendedAt", "deleteAt", "deleteRequestedAt", "deleteMovedAt", "deletedAt", "deletedBy", "guardianConsent", "totpLastStep"])
def test_read_change_write_keeps_it_exactly(k, v):
    from app.user_json import SETTINGS
    if SETTINGS[k].ok(v): return
    u = load("settings", {k: v, "keep": 1})
    assert save_and_reload(u, lambda s: s.update(language="ta")) == {k: v, "keep": 1, "language": "ta"}
    import copy
    u.settings = copy.deepcopy(u.settings); assert save_and_reload(u, lambda s: None)[k] == v                                # and after a deep copy
    without = save_and_reload(u, lambda s: s.pop(k)); back = save_and_reload(u, lambda s: s.update({k: 5})); assert without == {"keep": 1} and back[k] == 5     # lifting or setting it on purpose works


def test_the_orm_really_writes_it_back():
    with Session(ENG) as db:
        load("settings", {"restrictedUntil": "x", "a": 1})
        db.execute(M.User.__table__.update().values(settings={**db.execute(select(M.User.settings)).scalar_one(), "b": 2})); db.commit()
        assert json.loads(db.execute(text("select settings from users")).scalar_one()) == {"restrictedUntil": "x", "a": 1, "b": 2}


# ---------- real data is never dropped: every server writer's own code ----------
class FakeDB:
    """Enough of a Session for a writer to run. Everything it looks up exists."""
    def __init__(self, **have): self.have, self.info = have, {}
    no_autoflush = __import__("contextlib").nullcontext()      # money_settled.unsettled reads without flushing
    def get(self, model, k, **kw): return self.have.get(model.__name__)
    def scalar(self, q): return 0
    def scalars(self, q):
        rows = self.have.get("rows", [])
        return type("R", (list,), {"all": lambda s: list(s), "one_or_none": lambda s: s[0] if s else None, "first": lambda s: s[0] if s else None})(rows)
    def execute(self, q, **k): return type("X", (), {"one": lambda s: (0, 0), "all": lambda s: [], "rowcount": 0, "__iter__": lambda s: iter(())})()      # no rows (money_settled iterates)
    def add(self, *a, **k): pass
    add_all = commit = flush = merge = delete = refresh = rollback = add


class Req:
    headers, client, query_params = {}, type("C", (), {"host": "1.1.1.1"})(), {}


def writers(mp):
    import time
    from app import ads_auction, focus_modes as F, notif_rules as NR, privacy_rules as PR, public_site as PS, push, routes_advertisers as RA, routes_duet as RD, routes_hush_settings as HS, \
        routes_onboarding as OB, interests as INT, routes_ranking as RR, routes_security as SEC, routes_signals as SIG, routes_social2 as S2, routes_trust as RT, safe_search as SS, security, storage_tools as ST
    for mod in (F, NR, PR, ST):
        for n in ("guard", "need"): mp.setattr(mod, n, lambda *a, **k: None, raising=False)
        mp.setattr(mod, "on", lambda *a, **k: True, raising=False)
    for mod in (HS, RT, SEC, RA, RD, RR, OB, S2, SS, PS): mp.setattr(mod, "audit", lambda *a, **k: None, raising=False)
    mp.setattr(security, "audit", lambda *a, **k: None); mp.setattr(HS, "payload", lambda *a: {}); mp.setattr(F, "view", lambda *a: {}); mp.setattr(RT, "sec_event", lambda *a: None, raising=False)
    for mod in (OB, S2, SS): 
        for n in ("_need", "_on"): mp.setattr(mod, n, lambda *a, **k: True, raising=False)
    mp.setattr(RT, "ua", lambda db, k, *a: {"spam.autoRestrict": True, "privacy.deletionGraceDays": 30}.get(k, True)); mp.setattr(SEC, "ua", lambda *a: True); mp.setattr(SEC, "encrypt", lambda x: "enc:" + x); mp.setattr(SEC, "enforce", lambda *a: None)
    mp.setattr(SEC, "event", lambda *a: None); mp.setattr(SEC, "new_recovery_codes", lambda *a: []); mp.setattr(PS, "_visible_user", lambda u: True)
    mp.setattr(INT, "catalog", lambda *a: [])      # the admin's own list of interests isn't what is tested here
    me = M.User(id="u", handle="@u", email="u@u", name="u", role="creator", settings={}, social={}, profile={}, suspended=False)
    conv = M.Conv(id="c1", group=True, members=["u"]); friend = M.User(id="f1"); db = FakeDB(User=friend, Conv=conv, Campaign=object(), rows=["f1"])
    ids = FakeDB(User=friend, Conv=conv, rows=[friend]); convs = FakeDB(User=friend, Conv=conv, rows=[conv]); cid = FakeDB(Conv=conv, rows=["c1"])
    out = [("hush", lambda: HS.patch_hush(HS.HushPatch(typingVisible=False, photoVisibility="nobody", whoCanCall="everyone", callDataSaver=True, notif={"messages": False, "previews": False}, defaultFadeSec=None, bubbleTheme="ink", fontSize="xl",
                                          enterToSend=True, autoDownload={"wifi": False}, chatLock=True, quietHours={"on": True, "from": 22, "to": 7, "tzOffsetMin": 330}), me, db)),
           ("hush fade", lambda: HS.patch_hush(HS.HushPatch(defaultFadeSec=86400), me, db)),
           ("push", lambda: push.put_push_prefs(push.PushPrefs(**{c: (i % 2 == 0) for i, c in enumerate(push.CATEGORIES)}), me, db)),
           ("privacy people", lambda: PR.put_exceptions({"hideOnlineFrom": ["f1"], "hideLastSeenFrom": ["f1"]}, me, ids)), ("privacy chats", lambda: PR.put_exceptions({"typingOffChats": ["c1"], "receiptsOffChats": ["c1"]}, me, convs)),
           ("notif people", lambda: NR.put_rules({"priority": ["f1"], "sound": {"scope": "chat", "id": "c1", "sound": NR.SOUNDS[0], "vibration": NR.VIBES[0]}, "digest": {"on": True, "everyMin": 60}}, me, db)),
           ("notif mention", lambda: NR.put_rules({"mentionOnly": ["c1"]}, me, cid)),
           ("focus on", lambda: F.activate({"mode": "sleep", "minutes": 60}, me, db)), ("focus off", lambda: F.activate({"mode": None}, me, db)),
           ("focus mode", lambda: F.put_mode("custom", {"mute": {"hush": True}, "allowContacts": ["f1"], "allowChats": ["c1"], "allowGroups": ["c1"], "schedule": {"from": 22, "to": 7, "days": [0, 6], "tzOffsetMin": 330}, "name": "Deep"}, me, db)),
           ("focus reset", lambda: F.reset_mode("custom", me, db)), ("focus save", lambda: F.save(me, {**F.data(me), "stats": {"sleep": 3}})),
           ("storage", lambda: ST.put_prefs({"warnBytes": 100 * 1048576, "override": {"scope": "chat", "id": "c1", "photos": True, "videos": False}}, me, db)),
           ("personalization", lambda: RR.put_personalization(RR.PersonalizationIn(crossModule=True), me, db)), ("reset history", lambda: RR.reset_recommendations(me, db)),
           ("nominee", lambda: RT.set_nominee(RT.NomineeIn(name="A B", relationship="sister", contact="a@b.co"), me, db)), ("safe search", lambda: SS.put_mine(SS.MineIn(on=False), me, db)),
           ("duets", lambda: RD.account_setting(RD.AllowIn(allow=True), me, db)), ("recall", lambda: SIG.clear_recently_viewed(me, db)),
           ("restrict", lambda: RT.flag(db, me, "spam", "x")), ("suspend", lambda: me.__setattr__("settings", {**me.settings, "suspendedAt": M.now_ms()})),
           ("delete", lambda: RT.request_delete(RT.DeleteIn(confirm="@u"), Req(), me, FakeDB())),
           ("2fa setup", lambda: (mp.setattr("app.stepup.fresh", lambda *a: True), SEC.mfa_setup(u=me, db=db))), ("2fa on", lambda: (mp.setattr(SEC, "totp_match", lambda *a: 58_000_000), mp.setattr(SEC, "decrypt", lambda x: "S"), mp.setattr(SEC, "enforce", lambda *a, **k: None), mp.setattr("app.kvutil.kv_put", lambda *a, **k: None),
                              me.__setattr__("totp_secret", None), SEC.mfa_enable(SEC.CodeIn(code="123456"), Req(), me, db))),   # a used code is kept in its own row now, not in settings; switching on is what writes them
           ("search engines", lambda: PS.put_seo(PS.SeoIn(indexProfile=True), me, db)), ("hide ad", lambda: RA.hide_ad("c", me, db)), ("unhide ad", lambda: RA.unhide_ad("c", me, db)),
           ("ad prefs", lambda: RA.put_ad_prefs(RA.AdPrefsIn(personalized=False), me, db)), ("feed dial", lambda: S2.put_dial(S2.DialIn(friends=0.4, hype=1.0, boosts=False), me, db) if hasattr(S2, "put_dial") else None),
           ("quiz", lambda: OB.quiz(OB.QuizIn(answers={q["id"]: q["options"][0]["id"] for q in OB.QUIZ}), me, db)), ("interests", lambda: (mp.setattr(INT, "mine", lambda *a: [(None, INT.Interest(id=n.lower(), names={"en": n})) for n in ("Food", "Travel", "Art")]), INT._mirror(db, me))),   # FSI-2 (#185): /me/interests moved to interests.py; it mirrors the Glow picks here
           ("onboarding", lambda: OB.progress(OB.ProgressIn(step="interests", done=True), me, db)), *[(f"preset {p}", lambda p=p: OB.privacy_preset(OB.PresetIn(preset=p), me, db)) for p in OB.PRESETS],
           ("erase", lambda: me.__setattr__("settings", {"deletedAt": M.now_ms(), "deletedBy": "system"}))]
    return me, out


def without_null(v): return {k: without_null(x) for k, x in v.items() if x is not None} if isinstance(v, dict) else v


def test_every_server_writer_survives_a_round_trip(monkeypatch):
    from app.user_json import problem
    me, ws = writers(monkeypatch); wrote = {"settings": set(), "social": set()}
    for name, run in ws:
        before = json.dumps([me.settings, me.social], sort_keys=True); run()
        assert json.dumps([me.settings, me.social], sort_keys=True) != before or name in ("focus off", "unhide ad"), f"{name} wrote nothing: the test no longer covers it"
        for kind in wrote:
            v = json.loads(json.dumps(getattr(me, kind))); wrote[kind] |= set(v)
            assert problem(kind, v) is None, (name, problem(kind, v))
            assert getattr(load(kind, v), kind) == without_null(v), name
    return wrote


# ---------- who may write a key ----------
def a_store(p, name): return name not in ("u", "me", "user") and (p.name.startswith(("shop_", "routes_shop")) or "models_shop" in p.read_text())      # in the shop's files `s` is a store with its own settings; a person is always `u`

def keys_written():
    """Every key server code puts into a user's settings/social, read from the syntax tree."""
    import ast, pathlib
    found, unknown = {}, set()
    root = pathlib.Path(M.__file__).parent
    for p in sorted(root.rglob("*.py")):
        tree = ast.parse(p.read_text()); const = {t.id: n.value.value for n in tree.body if isinstance(n, ast.Assign) and isinstance(n.value, ast.Constant) for t in n.targets if isinstance(t, ast.Name)}
        def note(kind, node, fn):
            k = node.value if isinstance(node, ast.Constant) else const.get(node.id) if isinstance(node, ast.Name) else None
            if isinstance(k, str): found.setdefault((kind, k), set()).add(f"{p.name}:{fn}")
            else: unknown.add((p.name, fn, kind))
        for fn in [n for n in ast.walk(tree) if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))]:
            names = {}
            for n in ast.walk(fn):
                if isinstance(n, ast.Assign):
                    for t in n.targets:
                        if isinstance(t, ast.Attribute) and t.attr in ("settings", "social") and not (isinstance(t.value, ast.Name) and (t.value.id == "self" or a_store(p, t.value.id))):
                            src = n.value.args if isinstance(n.value, ast.Call) else [v for k, v in zip(n.value.keys, n.value.values) if k is None] if isinstance(n.value, ast.Dict) else [n.value]
                            names.update({x.id: t.attr for x in src if isinstance(x, ast.Name)})
                            v = n.value.args[0] if isinstance(n.value, ast.Call) and n.value.args else n.value
                            if isinstance(v, ast.Dict):
                                for k in v.keys:
                                    if k is not None: note(t.attr, k, fn.name)
                if isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id in ("_social", "User"):
                    for kw in n.keywords:
                        if kw.arg and n.func.id == "_social": note("social", ast.Constant(kw.arg), fn.name)
            for n in ast.walk(fn):
                if isinstance(n, ast.Assign):
                    for t in n.targets:
                        if isinstance(t, ast.Subscript) and isinstance(t.value, ast.Name) and t.value.id in names: note(names[t.value.id], t.slice, fn.name)
                if isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute) and n.func.attr in ("update", "setdefault") and isinstance(n.func.value, ast.Name) and n.func.value.id in names:
                    for kw in n.keywords:
                        if kw.arg: note(names[n.func.value.id], ast.Constant(kw.arg), fn.name)
    return found, unknown


def keys_read():
    """Every key server code reads from a user's settings/social: .get(), [..], pop(), through names, copies, st() and nested helpers."""
    import ast, pathlib
    found, unknown = {}, set()
    for p in sorted(pathlib.Path(M.__file__).parent.rglob("*.py")):
        if p.name == "user_json.py": continue
        tree = ast.parse(p.read_text()); const = {t.id: n.value.value for n in tree.body if isinstance(n, ast.Assign) and isinstance(n.value, ast.Constant) for t in n.targets if isinstance(t, ast.Name)}
        def root(n, names):
            if isinstance(n, ast.Attribute) and n.attr in ("settings", "social") and getattr(n.value, "attr", "") != "ShopStore" and not (isinstance(n.value, ast.Name) and (n.value.id in ("self", "router", "app", "ST", "PS") or a_store(p, n.value.id))): return n.attr
            if isinstance(n, ast.Name): return names.get(n.id)
            if isinstance(n, ast.BoolOp): return next((r for v in n.values if (r := root(v, names))), None)
            if isinstance(n, ast.IfExp): return root(n.body, names) or root(n.orelse, names)
            if isinstance(n, ast.Call) and n.args and (isinstance(n.func, ast.Name) and n.func.id in ("dict", "st", "deepcopy") or isinstance(n.func, ast.Attribute) and n.func.attr == "deepcopy"):
                return root(n.args[0], names) or ("settings" if isinstance(n.func, ast.Name) and n.func.id == "st" and p.name == "routes_trust.py" else None)
            return None
        for fn in [n for n in ast.walk(tree) if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))]:
            names = {}
            for n in ast.walk(fn):
                if isinstance(n, ast.Assign) and len(n.targets) == 1 and isinstance(n.targets[0], ast.Name) and (r := root(n.value, names)): names[n.targets[0].id] = r
                if isinstance(n, ast.NamedExpr) and (r := root(n.value, names)): names[n.target.id] = r
            for n in ast.walk(fn):
                r = k = None
                if isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute) and n.func.attr in ("get", "pop") and n.args: r, k = root(n.func.value, names), n.args[0]
                elif isinstance(n, ast.Subscript) and isinstance(n.ctx, ast.Load): r, k = root(n.value, names), n.slice
                elif isinstance(n, ast.Compare) and isinstance(n.ops[0], (ast.In, ast.NotIn)) and isinstance(n.left, ast.Constant): r, k = root(n.comparators[0], names), n.left
                if not r: continue
                name = k.value if isinstance(k, ast.Constant) else const.get(k.id) if isinstance(k, ast.Name) else None
                if isinstance(name, str): found.setdefault((r, name), set()).add(f"{p.name}:{fn.name}")
                else: unknown.add((p.name, fn.name, r))
    return found, unknown


def owners(kind, k):
    from app.main import server_owned
    from app.user_json import CLIENT, OWN_ROUTE, SERVER
    return [n for n, yes in (("server", k in SERVER[kind] or (kind == "settings" and server_owned(k))), ("own route", k in OWN_ROUTE[kind]), ("client", k in CLIENT[kind])) if yes]


@pytest.mark.parametrize("scan", [keys_written, keys_read])
def test_every_key_the_server_uses_is_in_the_registry(scan):
    from app.user_json import SHAPES
    found, unknown = scan()
    assert len(found) > 25 and not unknown, (len(found), unknown)
    for (kind, k), where in found.items():
        assert len(owners(kind, k)) == 1, f"{kind}.{k} is used by {sorted(where)}: put it in ONE of SERVER, OWN_ROUTE, CLIENT in app/user_json.py (found in {owners(kind, k)}). Secrets and limits are SERVER"
        assert k in SHAPES[kind].fields or k.startswith("_"), f"{kind}.{k} has no shape"


def test_lists_do_not_overlap_and_have_shapes():
    from app.user_json import CLIENT, OWN_ROUTE, RESTRICTIONS, SERVER, SHAPES
    for kind in SHAPES:
        assert (CLIENT[kind] | OWN_ROUTE[kind] | SERVER[kind]) <= set(SHAPES[kind].fields) and all(len(owners(kind, k)) == 1 for k in SHAPES[kind].fields), kind
    assert all(owners("settings", k) == ["server"] for k in RESTRICTIONS)


def test_server_keys_are_refused_on_write_and_never_returned():
    from app.main import public_settings, server_owned
    from app.user_json import SERVER
    assert SERVER["settings"] and all(server_owned(k) for k in SERVER["settings"])
    assert public_settings({**{k: 1 for k in SERVER["settings"]}, "totpX": 1, "_x": 1, "language": "ta"}) == {"language": "ta"}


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
    for kind, k, v in [("settings", "quietHours", "s3cret"), ("settings", "quietHours", {"from": "22"}), ("settings", "activity", "s3cret"),
                       ("settings", "quietHours", {"tzOffsetMin": 10**12}), ("social", "privacy", {"guardWords": [1]}), ("social", "interests", "x"), ("social", "feedDial", {"friends": float("inf")})]:
        with pytest.raises(HTTPException) as e: accept(kind, {k: v})
        assert e.value.status_code == 422 and "s3cret" not in str(e.value.detail) and k in e.value.detail


def test_unit_keys_with_their_own_route_are_left_to_it():
    from app.user_json import accept
    assert accept("settings", {"hush": "x", "push": {}, "privacyRules": {"hideOnlineFrom": "u1"}, "notifRules": [], "focus": {"modes": {"x": 1}}, "storageTools": 1, "safeSearch": False, "allowDuets": True, "recallClearedAt": 0, "a": 1}) == {"a": 1}
    assert accept("settings", {"nominee": {"name": "x"}, "personalization": {"crossModule": True}, "a": 1}) == {"a": 1}
    assert accept("social", {"adPrefs": {"personalized": True}, "interests": ["Food"]}) == {"interests": ["Food"]}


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
    assert client.patch("/me/hush-settings", headers=riya, json={"whoCanCall": "nobody"}).status_code == 200
    assert client.put("/settings", headers=riya, json={"hush": {"whoCanCall": "everyone"}}).status_code == 200 and client.put("/settings", headers=riya, json={"hush": "x"}).status_code == 200   # an old echo is dropped
    r = client.put("/settings", headers=riya, json={"quietHours": "x"}); assert r.status_code == 422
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


def test_show_settings_search_is_a_kept_yes_no():
    """The person's own switch for settings search: stored as a bool, read back the same, a wrong type is refused (vibeloop5 S2)."""
    from fastapi import HTTPException
    from app import user_json as UJ
    assert UJ.accept("settings", {"showSettingsSearch": False}) == {"showSettingsSearch": False}
    assert UJ.clean("settings", {"showSettingsSearch": False})["showSettingsSearch"] is False
    with pytest.raises(HTTPException) as e: UJ.accept("settings", {"showSettingsSearch": "no"})
    assert e.value.status_code == 422

