"""Remove on a report takes down what was reported, not only posts; the author is told once, and nobody decides about their own words."""
import pytest
from app import models as M
from app.db import SessionLocal


def report(client, riya, admin, target, status="removed"):
    assert client.post("/reports", headers=riya, json={"target": target, "reason": "Spam"}).status_code == 200
    rid = next(x["id"] for x in client.get("/admin/reports", headers=admin).json() if x["target"] == target and x["status"] == "open")
    return client.patch(f"/admin/reports/{rid}", headers=admin, json={"status": status, "reasonCode": "R-SPAM"})

def put(row):
    with SessionLocal() as db: db.add(row); db.commit()

NOW = M.now_ms
CASES = {
    "comment": (lambda: M.Comment(id="cm_rr", post_id="p1", by="u2", text="x"), lambda db: db.get(M.Comment, "cm_rr").held is True),
    "review": (lambda: M.Review(id="rv_rr", type="vouch", author_id="u2", target_id="u3", rating=1), lambda db: db.get(M.Review, "rv_rr").status == "hidden"),
    "job": (lambda: M.JobPost(id="jb_rr", owner_id="u2", title="x", status="open"), lambda db: db.get(M.JobPost, "jb_rr").status == "removed"),
    "spark": (lambda: M.Spark(id="sp_rr", author_id="u2", hue=1, text="x"), lambda db: db.get(M.Spark, "sp_rr").expires_at <= NOW()),
    "idea": (lambda: M.KV(ns="idea", key="id_rr", value={"by": "u2", "status": "open", "title": "x", "votes": 0}), lambda db: db.get(M.KV, ("idea", "id_rr")).value["status"] == "hidden"),
    "biz_update": (lambda: M.KV(ns="biz_update", key="o1:rr", value={"by": "u2", "text": "x"}), lambda db: db.get(M.KV, ("biz_update", "o1:rr")) is None),
}

@pytest.mark.parametrize("kind", CASES)
def test_removed_means_gone(client, riya, admin, kind):
    make, gone = CASES[kind]; row = make(); i = row.key if isinstance(row, M.KV) else row.id; put(row)
    r = report(client, riya, admin, f"{kind}:{i}"); assert r.status_code == 200 and not r.json()["note"], r.text
    with SessionLocal() as db:
        assert gone(db)
        assert db.query(M.Notice).filter(M.Notice.user_id == "u2", M.Notice.title == "Something you shared was taken down").count() >= 1

def test_a_removed_blink_leaves_highlights(client, riya, admin):
    from app.routes_highlights import Highlight
    from tests.conftest import login
    put(M.Spark(id="sp_hl", author_id="u2", hue=1, text="x")); put(Highlight(id="hl_rr", owner_id="u2", title="Kept", spark_ids=["sp_hl"]))
    seen = lambda: "sp_hl" in str(client.get("/users/u2/highlights", headers=riya).json())  # noqa: E731
    assert seen() and report(client, riya, admin, "spark:sp_hl").status_code == 200 and not seen()
    h = login(client, "u2@demo.vibeloop.app"); client.post("/me/highlights", headers=h, json={"title": "Again", "sparkIds": ["sp_hl"]}); assert not seen()

def test_a_business_update_needs_content_rights(client, riya, admin):
    from app.perms import user_perms
    from app import perms as P
    put(M.KV(ns="biz_update", key="o1:rights", value={"by": "u2", "text": "x"}))
    with pytest.MonkeyPatch.context() as m:
        m.setattr(P, "user_perms", lambda db, u: user_perms(db, u) - {"content.write"}); assert report(client, riya, admin, "biz_update:o1:rights").status_code == 403
    with SessionLocal() as db: assert db.get(M.KV, ("biz_update", "o1:rights"))

def test_approved_or_a_person_removes_nothing(client, riya, admin):
    put(M.Comment(id="cm_ok", post_id="p1", by="u2", text="x"))
    assert report(client, riya, admin, "comment:cm_ok", "approved").status_code == 200
    with SessionLocal() as db: assert db.get(M.Comment, "cm_ok").held is False
    assert report(client, riya, admin, "user:u3").json()["note"]

def test_not_about_your_own_words(client, riya, admin):
    from tests.test_staff_security import staff
    h, uid = staff(client, "u5@demo.vibeloop.app", "moderator"); put(M.Comment(id="cm_own", post_id="p1", by=uid, text="x"))
    assert client.post("/reports", headers=riya, json={"target": "comment:cm_own", "reason": "Spam"}).status_code == 200
    rid = next(x["id"] for x in client.get("/admin/reports", headers=admin).json() if x["target"] == "comment:cm_own")
    assert client.patch(f"/admin/reports/{rid}", headers=h, json={"status": "removed", "reasonCode": "R-SPAM"}).status_code == 403
    with SessionLocal() as db:
        assert db.get(M.Comment, "cm_own").held is False
        assert db.query(M.Report).filter(M.Report.target == "comment:cm_own").one().status == "open"


def test_a_sticker_goes_alone(client, riya, admin):
    from app.routes_blink_stickers import BlinkSticker
    put(M.Spark(id="sp_rs", author_id="u2", hue=1, text="x")); put(BlinkSticker(id="stk_rr", spark_id="sp_rs", kind="poll"))
    r = report(client, riya, admin, "sticker:stk_rr"); assert r.status_code == 200 and not r.json()["note"], r.text
    with SessionLocal() as db: exp = db.get(M.Spark, "sp_rs").expires_at; assert db.get(BlinkSticker, "stk_rr") is None and (exp is None or exp > NOW())   # the spark lives on: no end, or an end still ahead
