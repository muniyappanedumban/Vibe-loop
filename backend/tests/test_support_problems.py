"""R67 section 10: repeated support problems become an article or a task; OFF by default."""
from app import models as M
from app.db import SessionLocal
from app.support_problems import group, words


def row(i, person, subject, cat="login", at=None): return {"id": f"t{i}", "code": f"SU-{i}", "person": person, "category": cat, "module": "hush", "subject": subject, "open": True, "at": at or 100 - i}

def test_only_several_people_make_a_repeated_problem():
    rows = [row(1, "a", "OTP code not coming"), row(2, "b", "otp code not coming!"), row(3, "c", "OTP code never coming"), row(4, "a", "Payment stuck", "payment"), row(5, "a", "Payment stuck", "payment"), row(6, "a", "payment stuck", "payment")]
    g = group(rows); assert len(g) == 1 and g[0]["people"] == 3 and [t["id"] for t in g[0]["tickets"]] == ["t1", "t2", "t3"]
    assert group([row(1, "a", "OTP not coming"), row(2, "b", "OTP not coming"), row(3, "c", "OTP not coming", "payment")]) == []

def test_tamil_and_hindi_words_stay_whole():
    assert words("கடவுச்சொல் மறந்துவிட்டது") == {"கடவுச்சொல்", "மறந்துவிட்டது"} and "पासवर्ड" in words("मेरा पासवर्ड, भूल गया")
    assert len(group([row(i, p, "கடவுச்சொல் மறந்துவிட்டது") for i, p in enumerate("abc")])) == 1

def test_off_then_a_task(client, admin, riya):
    url = "/admin/support/problems"
    assert client.get(url, headers=admin).json() == {"on": False, "groups": [], "tasks": []} and client.get(url, headers=riya).status_code == 403
    ids = []
    with SessionLocal() as db:
        for i, u in enumerate(("u1", "u2", "u3")):
            t = M.Ticket(code=f"SP-{i}", reporter_id=u, category="login", details="x"); db.add(t); db.flush(); ids.append(t.id)
            db.add(M.KV(ns="ticketMeta", key=t.id, value={"module": "hush", "subject": "Zebra code not coming"}))
        db.commit()
    body = {"title": "Codes do not arrive", "tickets": ids}
    assert client.post(url, headers=admin, json=body).status_code == 403
    assert client.put("/admin/config/base", headers=admin, json={"features": {"supportProblems": True}}).status_code == 200
    mine = lambda: next(g for g in client.get(url, headers=admin).json()["groups"] if g["subject"] == "Zebra code not coming")
    assert mine()["people"] == 3 and mine()["taskId"] is None
    assert client.post(url, headers=admin, json={**body, "tickets": ["nope"]}).status_code == 400
    assert client.post(url, headers=admin, json={**body, "assignee": "@nobody_here"}).status_code == 400
    k = client.post(url, headers=admin, json=body).json()["id"]; assert mine()["taskId"] == k
    assert client.post(f"{url}/{k}", headers=admin, json={"article": "no-such-page"}).status_code == 400
    assert client.post(f"{url}/{k}", headers=admin, json={"done": True}).json()["done"] is True
