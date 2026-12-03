"""A chat notice never shows a sticker's code, a Mystery Drop's secret or a place's coordinates."""
from app.routes_chat import notice_words


def test_codes_and_secrets_stay_out_of_notices():
    for t, w in (("[[b:7]]", "Sent a sticker"), ("[[s:0.3.வணக்கம் 5%25%5D]]", "Sent a sticker"), ("[[mystery:my\nsecret]]", "Sent a card"), ("[[place:11.0000,77.0000|Home]]", "Sent a card"),
                 ("[[timer:1764700000000|x]]", "Sent a card"), ("[[id:@a|A]]", "Sent a card"), ("see [[b:7]]", "see [[b:7]]"), ("", "New message"), (None, "New message"), ("x" * 200, "x" * 80)):
        assert notice_words(t) == w, t


def test_the_notice_itself(client, riya):
    from app.db import SessionLocal
    from app import models as M
    from sqlalchemy import select
    r = client.post("/conv/cv_u1/messages", headers=riya, json={"text": "[[mystery:my secret]]"}); assert r.status_code == 200, r.text
    with SessionLocal() as db: bodies = [n.body for n in db.scalars(select(M.Notice).order_by(M.Notice.at.desc()).limit(5))]
    assert "Sent a card" in bodies and not any("secret" in b for b in bodies)
