"""From a report to its end: staff see it, decide it, both people are told, somebody else decides the appeal, and nothing waits unseen."""
from app import models as M, report_desk as RD
from app.db import SessionLocal
from tests.conftest import login
from tests.test_staff_security import staff

def add(*rows):
    with SessionLocal() as db:
        for r in rows: db.add(r); db.flush()
        db.commit()
def post(i, by="u1", **k): return M.Post(id=i, author_id=by, kind="thought", text="words of " + i, hue=1, mood="Happy", interest="Food", **k)
def notices(uid):
    with SessionLocal() as db: return [n.title for n in db.query(M.Notice).filter_by(user_id=uid)]
def got(m, i):
    with SessionLocal() as db: return db.get(m, i)

def test_removed_takes_it_away_and_tells_both(client, admin):
    from app.routes_blink_stickers import BlinkSticker
    add(post("d_p"), M.Spark(id="d_s", author_id="u1", hue=1, text="blink words"), M.Status(id="d_m", user_id="u1", kind="text", text="mood words", audience="public"),
        M.Comment(id="d_c", post_id="d_p", by="u1", text="comment words"), M.Spark(id="d_s2", author_id="u1", hue=1, text="t")); add(BlinkSticker(id="d_k", spark_id="d_s2", kind="question", config={"q": "sticker words"}))
    for target, words in (("post:d_p", "words of d_p"), ("spark:d_s", "blink words"), ("status:d_m", "mood words"), ("comment:d_c", "comment words"), ("sticker:d_k", "sticker words")):
        add(M.Report(id="r" + target[:6], reporter_id="u3", target=target, reason="Spam"), M.Report(id="q" + target[:6], reporter_id="u4", target=target, reason="Spam"))
        d = client.get("/admin/reports/r" + target[:6], headers=admin).json(); assert words in d["text"] and d["by"]["id"] == "u1", (target, d)
        n, m = len(notices("u1")), len(notices("u4"))
        r = client.patch("/admin/reports/r" + target[:6], headers=admin, json={"status": "removed", "reasonCode": "R-SPAM"}); assert r.status_code == 200 and not r.json()["note"], r.text
        assert len(notices("u1")) == n + 1 and len(notices("u4")) == m + 1 and got(M.Report, "q" + target[:6]).status == "removed"      # the second report of the same thing is decided too
    assert got(M.Post, "d_p").hidden and got(M.Comment, "d_c").held and got(M.Status, "d_m") is None and got(BlinkSticker, "d_k") is None
    from app.blink_rule import Viewer
    with SessionLocal() as db: s = db.get(M.Spark, "d_s"); assert not Viewer(db, db.get(M.User, "u3")).sees(s) and not Viewer(db, db.get(M.User, "u3")).sees(s, kept=True)
    # each of them can be appealed, and comes back
    mine = client.get("/me/standing", headers=login(client, "u1@demo.vibeloop.app")).json()["removedItems"]; assert len(mine) == 4 and "comment words" in str(mine)
    for x in mine:
        a = client.post("/appeals", headers=login(client, "u1@demo.vibeloop.app"), json={"kind": "item", "target": x["id"], "reason": "This follows the rules."}); assert a.status_code == 200, a.text
        assert client.post("/appeals", headers=login(client, "u3@demo.vibeloop.app"), json={"kind": "item", "target": x["id"], "reason": "This isn't mine at all."}).status_code == 404
        r = client.post(f"/admin/appeals/{a.json()['id']}/decide", headers=admin, json={"decision": "reverse"}); assert r.status_code == 200, r.text
    assert got(M.Status, "d_m").text == "mood words" and got(BlinkSticker, "d_k").config == {"q": "sticker words"} and not got(M.Comment, "d_c").held
    with SessionLocal() as db: s = db.get(M.Spark, "d_s"); assert s.include_ids is None and s.expires_at > M.now_ms()
    for target in ("user:u1", "ad:cmp_1", "job:x", "gone1"):      # nothing to take down: staff are told so
        add(M.Report(id="z" + target, reporter_id="u3", target=target, reason="Spam"))
        assert client.patch("/admin/reports/z" + target, headers=admin, json={"status": "removed", "reasonCode": "R-SPAM"}).json()["note"], target

def test_hidden_by_reports_comes_back_once_staff_keep_it(client, admin):
    from tests.test_user_app import put
    put(client, admin, "base", {"limits": {"autoHideReports": 2}}); add(post("k_p"), post("k_q"))
    send = lambda pid, who: client.post("/reports", headers=login(client, f"{who}@demo.vibeloop.app"), json={"target": pid, "reason": "Spam"}).json()["id"]      # noqa: E731
    send("k_p", "u3"); r = send("k_p", "u4"); assert got(M.Post, "k_p").hidden
    ok = {"status": "approved", "reasonCode": "R-SPAM"}
    assert client.patch(f"/admin/reports/{r}", headers=admin, json=ok).status_code == 200 and not got(M.Post, "k_p").hidden
    send("k_p", "u5"); send("k_p", "u6"); assert not got(M.Post, "k_p").hidden      # staff kept it: reports alone don't hide it again
    send("k_q", "u3"); r = send("k_q", "u4"); assert got(M.Post, "k_q").hidden      # its author deletes it meanwhile: it stays deleted
    with SessionLocal() as db: RD.take_post(db, db.get(M.Post, "k_q")); db.commit()
    assert client.patch(f"/admin/reports/{r}", headers=admin, json=ok).status_code == 200 and got(M.Post, "k_q").hidden

def test_a_moderator_decides_speak_up_reports(client, admin):
    h, uid = staff(client, "u2@demo.vibeloop.app", "moderator"); add(post("s_p"), post("s_own", uid))
    t = lambda i, **k: M.Ticket(id=i, code=i[:12], reporter_id="u3", at=M.now_ms(), history=[], **{"category": "harassment", "target_type": "post", "target_id": "s_p", **k})      # noqa: E731
    add(t("sd_1"), t("sd_2", category="refund", target_type="none", target_id=None), t("sd_3", target_id="s_own"))
    go = lambda i, b: client.patch(f"/admin/speakup/{i}", headers=h, json=b).status_code      # noqa: E731
    assert go("sd_1", {"action": "remove_content"}) == 403      # OFF until the owner says yes
    from tests.test_user_app import put
    put(client, admin, "base", {"safety": {"moderatorsSpeakUp": True}})
    assert go("sd_1", {"action": "remove_content"}) == 200 and got(M.Post, "s_p").hidden and "Something you shared was taken down" in notices("u1")
    assert go("sd_2", {"status": "closed"}) == 403 and go("sd_3", {"status": "closed"}) == 403      # money questions; a report about themselves
    assert client.patch("/admin/speakup/sd_1", headers=login(client, "u3@demo.vibeloop.app"), json={"status": "closed"}).status_code == 403

def test_somebody_else_decides_the_appeal(client, admin):
    h, uid = staff(client, "u2@demo.vibeloop.app", "moderator"); h2, _ = staff(client, "u5@demo.vibeloop.app", "moderator"); add(post("a_p"), M.Report(id="a_r", reporter_id="u3", target="a_p", reason="Spam"))
    assert client.patch("/admin/reports/a_r", headers=h, json={"status": "removed", "reasonCode": "R-SPAM"}).status_code == 200
    a = client.post("/appeals", headers=login(client, "u1@demo.vibeloop.app"), json={"kind": "post", "target": "a_p", "reason": "This post follows the rules."}).json()["id"]
    assert client.post(f"/admin/appeals/{a}/decide", headers=h, json={"decision": "uphold"}).status_code == 403
    assert client.post(f"/admin/appeals/{a}/decide", headers=h2, json={"decision": "reverse"}).status_code == 200 and not got(M.Post, "a_p").hidden

def test_the_urgent_and_the_late_come_first_and_waiting_is_told(client, admin):
    now = M.now_ms(); H = 3_600_000
    add(*[M.Ticket(id=f"w_{i}", code=f"W{i}", reporter_id="u3", category="other", at=now - i, history=[]) for i in range(120)],
        M.Ticket(id="w_u", code="WU", reporter_id="u3", category="self_harm", priority="urgent", at=now - 5 * H, history=[]), M.Ticket(id="w_old", code="WO", reporter_id="u3", category="other", at=now - 30 * H, history=[]))
    ids = [x["id"] for x in client.get("/admin/speakup", headers=admin).json()["items"]]; assert {"w_u", "w_old"} <= set(ids[:3]), ids[:5]
    with SessionLocal() as db:
        al = RD.waiting(db); assert {a["key"] for a in al if a["firing"]} == {"reports_urgent", "reports_waiting"}
        RD.tell_staff(db, al); db.commit(); RD.tell_staff(db, al); db.commit()
    assert notices("usr_admin").count("Urgent reports are waiting") == 1      # once a day

def test_a_removed_question_comes_back_with_its_answers_and_a_report_about_children_tells_nobody(client, admin):
    from app.addons.routes_addons_b13 import B13Answer, B13Question
    need = lambda C, **k: C(**k)      # noqa: E731
    add(need(B13Question, id="tb_q", user_id="u1", title="Where to eat?", body="In Salem"), need(B13Answer, id="tb_a", question_id="tb_q", user_id="u4", text="At my aunt's"),
        M.Ticket(id="tb_t", code="TB1", reporter_id="u3", category="harassment", target_type="item", target_id="question:tb_q", at=M.now_ms(), history=[]))
    assert client.patch("/admin/speakup/tb_t", headers=admin, json={"action": "remove_content"}).status_code == 200 and got(B13Question, "tb_q") is None
    h = login(client, "u1@demo.vibeloop.app"); x, = client.get("/me/standing", headers=h).json()["removedItems"]
    a = client.post("/appeals", headers=h, json={"kind": "item", "target": x["id"], "reason": "A harmless question."}).json()["id"]
    assert client.post(f"/admin/appeals/{a}/decide", headers=admin, json={"decision": "reverse"}).status_code == 200
    assert got(B13Question, "tb_q").title == "Where to eat?" and got(B13Answer, "tb_a").text == "At my aunt's"
    n = len(notices("u1")); add(post("ch_p"), M.Report(id="ch_r", reporter_id="u3", target="ch_p", reason="Child safety"))
    assert client.patch("/admin/reports/ch_r", headers=admin, json={"status": "removed", "reasonCode": "R-CSAM"}).status_code == 200 and got(M.Post, "ch_p").hidden and len(notices("u1")) == n
