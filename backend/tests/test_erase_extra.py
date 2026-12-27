"""Account erasure: nothing the person wrote, drew or where they were stays on their posts, in KV or in tables without a foreign key; other people's
data, and ids that only look alike, are untouched. The first part runs on a bare SQLAlchemy session (any database)."""
import pytest
from sqlalchemy import select
from app import erase_extra as E, models as M

ME, OTHER = "usr_riya", "usrXriya"      # '_' must not work as a wildcard
FULL = {"text": "words", "media_url": "/media/a.jpg", "media": [{"url": "/media/a.jpg", "alt": "my house"}], "media_kind": "image", "edit": {"captions": [{"text": "spoken"}]}, "canvas": {"caption": {"text": "on photo"}, "link": {"url": "https://x.in"}},
        "place": "Salem", "lat": 11.6, "lng": 78.1, "tags": ["#me"], "collab": "@friend", "sound": "snd_1", "poll": {"q": "which?", "options": [], "voters": {}}, "lens": "warm", "bg": "#fff", "slides": 2, "mood": "Happy", "interest": "Life", "pinned_at": 1, "publish_at": 9, "seed_reactions": {"heart": 1}}


def post(i, who, **k): return M.Post(**{**FULL, "id": i, "author_id": who, "kind": "photo", "hue": 1, "shares": 2, "views": 3, "at": 5, "audience": "public", "hidden": False, **k})

def seed(db):
    """(rows that must go, rows that must stay) by (ns, key)"""
    go, stay = [], []
    def kv(lst, ns, key, value): db.add(M.KV(ns=ns, key=key, value=value)); lst.append((ns, key))
    db.add_all([post("p_mine", ME), post("p_mine2", ME), post("p_other", OTHER)])
    for ns in E.BY_PERSON:
        kv(go, ns, ME, {"x": 1}); kv(go, ns, f"a:{ME}", {"x": 1}); kv(go, ns, f"{ME}:b:c", {"x": 1}); kv(stay, ns, OTHER, {"x": 1}); kv(stay, ns, f"a:{ME}2", {"x": 1}); kv(stay, ns, f"x{ME}", {"x": 1})
    for ns in E.BY_POST: kv(go, ns, f"capt:p_mine", {"x": 1}); kv(go, ns, "p_mine2", {"x": 1}); kv(stay, ns, "p_other", {"x": 1}); kv(stay, ns, "p_mine22", {"x": 1})
    for ns, f in E.BY_OWNER.items(): kv(go, ns, f"{ns}_1", {f: ME, "t": 1}); kv(stay, ns, f"{ns}_2", {f: OTHER}); kv(stay, ns, f"{ns}_3", {"t": ME}); kv(stay, ns, f"{ns}_4", {f: None})
    kv(stay, "money", ME, {"x": 1}); kv(stay, "pro_verify", ME, {"x": 1}); kv(stay, "creator", f"costs:{ME}", {"x": 1}); kv(stay, "config", "erase_probe", {"x": 1})
    for f in set(E.BY_OWNER.values()): kv(stay, "support", f"with_{f}", {f: ME})      # the owner rule is for its own namespaces only
    db.flush(); return go, stay

ODD = [[], ["usr_riya"], "usr_riya", 5, True, {}, {"uid": None}, {"uid": ["usr_riya"]}, {"uid": {"x": 1}}, {"data": {"uid": "usr_riya"}}]

def letters(db):
    """(ids that must go, ids that must stay)"""
    from app.deadletter import DeadLetter as D
    go, stay = [], []
    def add(lst, ref, payload, source="push", status="open"):
        d = D(source=source, ref=ref, payload=payload, status=status, next_at=1, at=1); db.add(d); db.flush(); lst.append(d.id)
    P = lambda u, **k: {"uid": u, "kind": "message", "title": "Asha", "body": "private words", "data": {}, "token": "ExponentPushToken[x]", **k}   # noqa: E731
    for st in ("open", "done", "dropped"): add(go, f"{ME}:message", P(ME), status=st)
    add(go, "r", P(ME)); add(go, f"{ME}:message", P(OTHER)); add(go, ME, {}); add(go, "r", {"userId": ME}, "mail"); add(go, "r", {"user_id": ME}, "sms")
    for o in ODD: add(go, f"{ME}:message", o)
    for o in ODD: add(stay, "r", o)
    add(stay, f"{OTHER}:message", P(OTHER)); add(stay, f"{ME}2:message", P(ME + "2")); add(stay, f"x{ME}:message", P("x" + ME)); add(stay, f"message:{ME}", P(OTHER))
    add(stay, f"{OTHER}:message", P(OTHER, body=f"hello {ME}", data={"params": {"id": ME}}))      # a push to someone else about this person
    return go, stay

def check_letters(db):
    from app.deadletter import DeadLetter as D
    go, stay = letters(db); assert E.run(db, ME) == []
    db.flush(); db.expire_all(); left = set(db.scalars(select(D.id))); assert left & set(go) == set(), left & set(go)
    assert set(stay) <= left and E.run(db, ME) == []

def keys(db): return {(k.ns, k.key) for k in db.scalars(select(M.KV))}

def check(db):
    go, stay = seed(db); before = keys(db); assert set(go) | set(stay) <= before
    assert E.run(db, ME) == []
    db.flush(); db.expire_all(); now = keys(db)
    assert now & set(go) == set() and set(stay) <= now
    for i in ("p_mine", "p_mine2"):
        p = db.get(M.Post, i); assert p.hidden is True and {c: getattr(p, c) for c in E.POST_EMPTY} == E.POST_EMPTY and (p.kind, p.shares, p.views, p.at) == ("photo", 2, 3, 5)
    o = db.get(M.Post, "p_other"); assert o.hidden is False and {c: getattr(o, c) for c in FULL} == FULL
    assert E.run(db, ME) == [] and keys(db) == now      # again: nothing more

def check_failure_is_reported(db, monkeypatch):
    seed(db); monkeypatch.setattr(E, "posts", lambda d, u: 1 / 0); left = E.run(db, ME); assert left == ["posts"]
    assert not {k for k in keys(db) if k[0] == "notes" and k[1] == ME}      # one failure does not stop the rest


# ---- no database ----
def test_every_post_column_is_decided():
    cols = {c.name for c in M.Post.__table__.columns}; assert set(E.POST_EMPTY) | set(E.POST_KEPT) == cols and not set(E.POST_EMPTY) & set(E.POST_KEPT)

def test_what_is_erased_is_written_down_twice():
    """A namespace taken off a list by accident fails here."""
    assert set(E.BY_PERSON) == {"contentPlan", "learndone", "moneynext", "staffformans", "myplaces", "handyme", "buzzwait", "townaskme", "townaskday", "townaskh", "carthere", "cartfollow", "areacut", "areacutday", "blooddonor", "bloodday", "bloodtold", "bloodyes", "eldercare", "eldertook", "elderhome", "storybook", "storypage", "shopwords", "shopwordsent", "wabutton", "crossLink", "crossday",
                                "homeoff", "resume", "join", "bizcoming", "billauto", "brief_invites", "family", "creator_rewards_me", "servicepay", "nogift", "income_yes", "msgplan", "msgplan_got", "bizmute", "bizclaim", "bizremove", "bizlists", "sitecheck", "liftwoman", "story3d_me", "ownbills", "ownpeople", "owntogether", "makeroles", "ring", "driverday", "driverhelp", "driverpaper", "helpset", "helpcall", "shopparcel", "shoplivetell", "shoplivetold", "shopguide", "shoppaperask", "shoppaper", "ad_unmarked", "maker_pack", "clean_person", "mood_keep", "ad_picture_drafts", "elder", "liveloc", "walkhome", "fanname", "extras_prefs", "profile_order", "chatmove", "bizapi_me", "bizapi_report", "petplan", "petshare", "petcare", "entSsoLink", "onetapreq", "onetapshop", "hoodmay", "bizstamp", "famshield", "winback", "shopvisit", "myday_ent", "myday_use", "magicedit_day", "magicedit_person", "ownfont", "vibestage", "vibestage_on", "bizinbox", "script", "bridge_in", "handoff", "stickerown", "dropseries", "creator_team", "hushbiz", "hushbiz_day", "hushbiz_ok", "vibelink_of", "friendcode_of", "e2eesign", "e2eevouch", "e2eeroot", "taken_down", "taken_rows", "idea_vote", "flashcards", "study_reminder", "hood_saved", "backup_reminder", "group_notice", "app_feedback_last", "comment_rules", "pwreset", "contact_find", "passkeys", "ent", "access_pref", "ext_layout", "access_groups", "short_id_reissue", "notes", "notes_in", "planner", "planner_in", "col_shared", "notif_digest", "enq_open", "pro_profile", "shield_dismiss", "email_change", "email_own", "late_proof", "recovery_cooldown", "acct_mode", "usage_split",
                                "moment", "flamefreeze", "deck", "deckin",   # social engines (vibeloop10, 26 Dec)
                                "lantern", "stormok", "famphoto",   # live engines, the home part (LoopVib15, 26 Dec)
                                "fairdrawin", "shoproomin", "postpathpick", "streetsay", "streetday", "wallday", "madegamescore", "decktake", "mathsphoto", "studyday", "photolook", "signset",   # engines (vibeloop9, 26 Dec)
                                "helpVotes", "leadinv", "ctool", "loopx", "cheer", "localtalent", "guardian", "org_invite", "totpUsed", "signup_from", "recovered", "r78prof", "r78winner", "r78grant",
                                "audienceReview", "thumbs", "thumbs_busy", "signupReview", "gmatchq", "gmatched", "ghist", "feedlog", "suggestlog",   # R53/R71/R77 (vibeloop2)
                                "hoodrules", "hoodrsvp", "quiet_held", "themereport",   # audit A Hood extras (vibeloop8)
                                "access_uses", "savedpay", "msgkey", "msgkey_try", "postalert", "postalert_me", "postalert_due", "storyhide",   # more_chat, more_glow (vibeloop5)
                                "videolook", "jarshare",   # video colour looks, savings jars kept together (vibeloop10)
                                "acadone", "triptix", "drivertip",   # R90 / My tickets 19 Dec (vibeloop9); Admin Academy passes (vibeloop5)
                                "shareGroups", "friend_ask", "invite_gift", "photostick", "duofeed", "calmtime", "codetry",   # saved groups; photo stickers, feed for two, quiet time, code tries (vibeloop6)
                                "flamewarn",   # L1567 a Flame reminder was sent (vibeloop7)
                                "learnRouteSaved", "learnRoutePlan", "learncert", "special", "specialme",   # R186 Learn Route saved listings and stops (vibeloop5)
                                "frankproof",   # L1531 proven report text (vibeloop7)
                                "trust_file", "reviewer_name",   # paper decisions part C (vibeloop5)
                                "ssaccess", "ssbox", "ssshare",   # L1514 sealed sender (vibeloop7)
                                "blinkrepost",   # R187 s21 Blink reposts (vibeloop7)
                                "hypecircle",   # L731 Hype Circle: the group a creator chose (vibeloop4)
                                "intapp",   # R78 internship applications (vibeloop2)
                                "rji",   # R192 RAJI (vibeloop10)
                                "rate_card", "brandquote", "brandquote_in", "peer_me",   # brand deals, creators like me (vibeloop3)
                                "invite_of", "invited_by",   # L281 invite attribution (vibeloop2)
                                "trust_subject", "trust_views", "trust_profession",
                                "phone_also", "phone_also_of", "phone_key", "phone_ticket",   # R153 accounts that share a phone number (vibeloop7tab)
                                "vibeid", "vibeid_link_of", "echochain", "capsule_drop", "capsule_drop_of", "capsule_place", "vibeflow",   # R167 (tab vibeloop7)
                                "read_hours", "phototag", "ordervar", "phototold",
                                "profile_layout", "worth_ask", "contact_note", "identity",
                                "matchban", "matchside", "matchreacted", "campus_code",
                                "filterhide",
                                "work_meta",   # UX 49: what staff noted on a request of this person (vibeloop8)
                                "app_feedback_any",   # feedback any time, UX lane 2 (vibeloop8)
                                "callpart",   # call parts, 15 Dec (vibeloop2)
                                    "choirhide",   # whose voice they hide for themselves in a choir, 26 Dec (LoopVib15)
                                    "choir",   # that they gave a voice for the choir of a chat, 26 Dec (LoopVib15)
                                "myavatar",   # my own avatar, 26 Dec (LoopVib15)
                                "avataruse",   # which pictures of it are kept, 26 Dec (LoopVib15)
                                    "forge", "forge_off",   # R167-06 VibeForge (vibeloop6tab)   # Glow gaps L67 / L1542 / L1699 (vibeloop7tab)
                                "col_order",   # UX lane 1: the order of a person's collections (vibeloop8)
                                "brand_kit"}   # a person's brand name, colours, logo and words (LoopVib15)

def test_empty_values_fit_the_columns():
    for c, v in E.POST_EMPTY.items(): assert v is not None or M.Post.__table__.columns[c].nullable, c

def test_empty_values_are_not_shared():
    assert E.POST_EMPTY["tags"] == [] and E.POST_EMPTY["seed_reactions"] == {}

@pytest.mark.parametrize("key,yes", [("usr_riya", 1), ("a:usr_riya", 1), ("usr_riya:a", 1), ("a:usr_riya:b", 1), ("usr_riya2", 0), ("xusr_riya", 0), ("usrXriya", 0), ("a:usr_riya2:b", 0), ("", 0)])
def test_whole_parts_only(key, yes): assert E.has_part(key, {ME}) is bool(yes)

def test_tables_and_columns_exist():
    import app.main  # noqa: F401
    from app.db import Base
    for t, c in E.TABLES: assert c in Base.metadata.tables[t].columns, (t, c)

def test_every_table_that_names_a_person_without_a_key_is_decided():
    """A new one must be added to TABLES, or to KEPT with a reason."""
    import app.main  # noqa: F401
    from app.db import Base
    from app.routes_trust import PURGE_DELETE, PURGE_EXTRA, PURGE_KEEP
    named = {"user_id", "owner_id", "author_id", "sender", "sender_id", "from_id", "to_id", "viewer_id", "member_id", "creator_id"}
    done = {t for t, _ in [*PURGE_DELETE, *PURGE_EXTRA, *E.TABLES]} | set(PURGE_KEEP) | {x.strip() for k in E.KEPT for x in k.split(",")}
    loose = {t.name for t in Base.metadata.sorted_tables if any(c.name in named and not c.foreign_keys for c in t.columns) and not any(f.column.table.name == "users" for c in t.columns for f in c.foreign_keys)}
    assert loose - done - CHILD_OF_THE_PERSON == set()

CHILD_OF_THE_PERSON = {"reactions"}      # words in other people's loops: an open question, not decided here


# ---- with the app ----
def test_run(client):
    from app.db import SessionLocal
    with SessionLocal() as db: db.merge(M.User(id=OTHER, email="x@x.in", handle="@xriya", name="X", password_hash="x", hue=1)); db.flush(); check(db)

def test_dead_letters(client):
    from app.db import SessionLocal
    with SessionLocal() as db: check_letters(db)

def test_one_failure(client, monkeypatch):
    from app.db import SessionLocal
    with SessionLocal() as db: db.merge(M.User(id=OTHER, email="x@x.in", handle="@xriya", name="X", password_hash="x", hue=1)); db.flush(); check_failure_is_reported(db, monkeypatch)

def test_the_whole_erasure(client, riya):
    from app.db import SessionLocal
    from app.routes_trust import purge_user
    with SessionLocal() as db: db.add(post("p_mine", ME)); db.add(M.KV(ns="notes", key=ME, value={"items": ["secret"]})); db.commit()
    with SessionLocal() as db: purge_user(db, db.get(M.User, ME), "test"); db.commit()
    with SessionLocal() as db: p = db.get(M.Post, "p_mine"); assert (p.text, p.canvas, p.edit, p.media, p.lat, p.place, p.poll) == ("", None, None, None, None, None, None) and db.get(M.KV, ("notes", ME)) is None


def test_creator_profile_goes(client):
    from app.db import SessionLocal
    with SessionLocal() as db:
        db.merge(M.KV(ns="identity", key=ME, value={"creator": {"name": "R", "bio": "b"}})); db.commit()
    with SessionLocal() as db: assert E.run(db, ME) == []; db.commit()
    with SessionLocal() as db: assert db.get(M.KV, ("identity", ME)) is None
