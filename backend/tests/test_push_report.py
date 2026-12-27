"""The delivery report of notices: counts by kind and day, reasons in plain words, never a title or a name."""
import pytest
from app import models as M, push_report as R
from app.db import SessionLocal
from app.deadletter import DeadLetter

@pytest.fixture()
def sends(client):
    now = M.now_ms(); row = lambda kind, st, err="", ago=0: M.PushSend(user_id="u4", kind=kind, provider="expo", status=st, error=err, at=now - ago * R.DAY)  # noqa: E731
    with SessionLocal() as db:
        db.query(M.PushSend).delete(); db.query(DeadLetter).delete()
        db.add_all([row("message", "delivered"), row("message", "delivered", ago=2), row("message", "sent"), row("message", "failed", "MessageRateExceeded"), row("c:one", "skipped", "quiet_hours"), row("c:two", "skipped", "no_device"),
                    row("like", "capped", "social: A private title"), row("like", "failed", "Expo unreachable (ConnectTimeout)"), row("like", "failed", "HTTP 502"), row("like", "failed", "something with a name in it"), row("message", "delivered", ago=40)])
        db.add_all([DeadLetter(source="push", payload={}, status="open", at=now - 40 * R.DAY), DeadLetter(source="push", payload={}, status="done"), DeadLetter(source="push", payload={}, status="dropped"), DeadLetter(source="push", payload={}, status="dropped", at=now - 40 * R.DAY), DeadLetter(source="mail", payload={}, status="open")]); db.commit()

def test_counts_days_and_reasons(client, admin, sends):
    r = client.get("/admin/push/report?days=7", headers=admin); assert r.status_code == 200, r.text; j = r.json(); k = {x["kind"]: x for x in j["kinds"]}
    assert {x: k["message"][x] for x in ("delivered", "waiting", "failed", "skipped", "held")} == {"delivered": 2, "waiting": 1, "failed": 1, "skipped": 0, "held": 0}
    assert k["campaign"]["skipped"] == 2 and k["campaign"]["group"] == "marketing" and k["like"]["held"] == 1 and not any(x.startswith("c:") for x in k)
    assert len(j["byDay"]) == 7 and sum(d["delivered"] for d in j["byDay"]) == 2 and j["byDay"][-1]["delivered"] == 1 and j["byDay"][-3]["delivered"] == 1
    why = {(x["state"], x["why"]): x["count"] for x in j["reasons"]}
    assert why[("failed", "The notice service did not answer")] == 2 and why[("skipped", "Quiet hours")] == 1 and why[("held", "The daily limit for one person")] == 1 and why[("failed", "Another reason")] == 1
    assert j["tries"] == {"open": 1, "arrived": 1, "givenUp": 1}; assert "private title" not in r.text and "a name in it" not in r.text

def test_today_only_and_wrong_days(client, admin, sends):
    j = client.get("/admin/push/report?days=1", headers=admin).json(); assert len(j["byDay"]) == 1 and next(x for x in j["kinds"] if x["kind"] == "message")["delivered"] == 1
    for n in (0, 31, "x"): assert client.get(f"/admin/push/report?days={n}", headers=admin).status_code == 422

def test_only_staff(client, riya, sends):
    assert client.get("/admin/push/report").status_code == 401
    assert client.get("/admin/push/report", headers=riya).status_code == 403

def test_every_reason_push_uses_has_words():
    import inspect, re
    from app import push
    used = set(re.findall(r'return "([a-z]+_?[a-z]+)", title', inspect.getsource(push))) | {"no_device", "account_unavailable", "DeviceNotRegistered"}
    assert len(used) > 9 and not [u for u in used if R.why("skipped", u) == "Another reason"]
