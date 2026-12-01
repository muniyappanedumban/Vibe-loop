"""Owner's 54: who looks at Blinks unseen leaves no trace, now or later; and nobody who is blocked stands in a list of viewers."""
import pytest
from fastapi import HTTPException
from sqlalchemy import select
from app import models as M, routes_v6 as V, routes_hush_settings as H, routes_onboarding as N
A, B, X = "lu_a", "lu_b", "lu_x"
def ask_db(S, f):
    with S() as db: return f(db)
def people(S):
    with S() as db:
        for i in (A, B, X): db.add(M.User(id=i, email=f"{i}@example.com", handle=f"@{i}", name=i, role="creator", hue=1, password_hash="x", verified=True, profile={}, settings={}))
        db.flush(); db.add(M.Spark(id="lu_s", author_id=A, hue=1, text="t", expires_at=M.now_ms() + 9_000_000)); db.commit()
def view(S, who):
    keep, V.need = V.need, lambda *a, **k: None
    try:
        with S() as db: return V.view_spark("lu_s", db.get(M.User, who), db)
    finally: V.need = keep
def viewers(S, who=A):
    keep, V.need = V.need, lambda *a, **k: None
    try:
        with S() as db: return sorted(x["user"]["id"] for x in V.spark_viewers("lu_s", db.get(M.User, who), db))
    finally: V.need = keep
def rows(S):
    with S() as db: return sorted(v.viewer_id for v in db.scalars(select(M.SparkView).where(M.SparkView.spark_id == "lu_s")))
def put(S, who, v):
    with S() as db: u = db.get(M.User, who); u.settings = {"hush": {"blinkUnseen": v}} if v is not None else {}; db.commit()
def without_it_as_before(S):
    people(S)
    for v in (None, False):
        put(S, B, v); assert view(S, B) == {"ok": True}
    assert rows(S) == [B] and viewers(S) == [B] and view(S, A) == {"ok": True} and rows(S) == [B]
def with_it_nothing_is_kept(S):
    people(S); put(S, B, True); assert view(S, B) == {"ok": True} and rows(S) == [] and viewers(S) == [] and ask_db(S, lambda db: V.view_counts(db, ["lu_s"])) == {}
    put(S, B, False); assert rows(S) == []      # nothing shows up later
    view(S, B); assert rows(S) == [B]
    put(S, B, True); assert viewers(S) == [B]      # what was seen before stays as it was
def what_cannot_be_read_is_on(S):
    people(S); from sqlalchemy import text
    for raw in ('{"hush": {"blinkUnseen": "yes"}}', '{"hush": {"blinkUnseen": 1}}'):
        with S() as db: db.execute(text("update users set settings = :s where id = :i"), {"s": raw, "i": B}); db.commit()
        view(S, B); assert rows(S) == [], raw
def it_is_set_in_hush_settings_and_by_ghost(S):
    people(S); get = lambda: ask_db(S, lambda db: H.get_hush(db.get(M.User, B), db)["settings"]["blinkUnseen"])
    save = lambda **k: ask_db(S, lambda db: H.patch_hush(H.HushPatch(**k), db.get(M.User, B), db)["settings"]["blinkUnseen"])
    assert get() is False and save(blinkUnseen=True) is True and get() is True and save(enterToSend=True) is True and save(blinkUnseen=None) is True and save(blinkUnseen=False) is False
    keep = N._need; N._need = lambda *a: None; preset = lambda n: ask_db(S, lambda db: N.privacy_preset(N.PresetIn(preset=n), db.get(M.User, B), db))
    try:
        preset("open"); assert get() is False; preset("ghost"); assert get() is True
        with S() as db: assert N._preset_of(db.get(M.User, B)) == "ghost"
        preset("balanced"); assert get() is True      # another preset doesn't take it away
        with S() as db: u = db.get(M.User, B); u.settings = {"hush": {"whoCanCall": "friends", "photoVisibility": "friends"}}; u.profile = {"social_private": True, "who_can_message": "friends", "hidden": True, "chat_read_receipts": False}; u.last_seen_visible = False; db.commit()
        with S() as db: assert N._preset_of(db.get(M.User, B)) == "ghost"      # a ghost from before is still one
    finally: N._need = keep
def blocked_people_stand_in_no_list(S):
    people(S); view(S, B); view(S, X); assert viewers(S) == [B, X]
    for a, b in ((A, B), (B, A)):
        with S() as db: db.add(M.Edge(user_id=a, kind="block", target=b)); db.commit()
        assert viewers(S) == [X]
        with S() as db: db.delete(db.get(M.Edge, (a, "block", b))); db.commit()
    assert viewers(S) == [B, X]
CASES = [without_it_as_before, with_it_nothing_is_kept, what_cannot_be_read_is_on, it_is_set_in_hush_settings_and_by_ghost, blocked_people_stand_in_no_list]
@pytest.mark.parametrize("case", CASES, ids=lambda f: f.__name__)
def test_rule(client, case):
    from app.db import SessionLocal
    case(SessionLocal)
