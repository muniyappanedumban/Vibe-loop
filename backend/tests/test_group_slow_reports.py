"""Curated #063 slow mode + #062 report a message to the group's admins (reporter stays anonymous to admins)."""
from tests.test_addons_b7 import group_conv, hdr


def test_slow_mode(client, riya):
    cid, (a, _b) = group_conv(client, riya); ua = hdr(client, a)
    assert client.patch(f"/conv/{cid}/group", headers=riya, json={"slowModeSec": 7}).status_code == 400
    assert client.patch(f"/conv/{cid}/group", headers=ua, json={"slowModeSec": 30}).status_code == 403  # members can't
    assert client.patch(f"/conv/{cid}/group", headers=riya, json={"slowModeSec": 30}).json()["slowModeSec"] == 30
    assert client.post(f"/conv/{cid}/messages", headers=ua, json={"text": "one"}).status_code == 200
    r = client.post(f"/conv/{cid}/messages", headers=ua, json={"text": "two"})
    assert r.status_code == 429 and r.json()["detail"]["code"] == "slow_mode" and 0 < r.json()["detail"]["retryAfterSec"] <= 30
    assert client.get(f"/conv/{cid}/group", headers=ua).json()["slowWaitSec"] > 0
    # admins/owner are never slowed
    for t in ("a", "b"): assert client.post(f"/conv/{cid}/messages", headers=riya, json={"text": t}).status_code == 200


def test_report_to_group_admins(client, riya):
    cid, (a, b) = group_conv(client, riya); ua, ub = hdr(client, a), hdr(client, b)
    mid = client.post(f"/conv/{cid}/messages", headers=ub, json={"text": "buy cheap followers"}).json()["id"]
    assert client.post(f"/conv/{cid}/group/reports", headers=ub, json={"messageId": mid, "reason": "spam"}).status_code == 400  # own message
    assert client.post(f"/conv/{cid}/group/reports", headers=ua, json={"messageId": mid, "reason": "spam"}).json() == {"ok": True}
    assert client.post(f"/conv/{cid}/group/reports", headers=ua, json={"messageId": mid, "reason": "spam"}).json()["duplicate"] is True
    assert client.get(f"/conv/{cid}/group/reports", headers=ua).status_code == 403  # members can't see the queue
    g = client.get(f"/conv/{cid}/group", headers=riya).json(); assert g["openReports"] == 1
    rep = client.get(f"/conv/{cid}/group/reports", headers=riya).json()["reports"][0]
    assert rep["message"]["text"] == "buy cheap followers" and "by" not in rep and a not in str(rep)  # reporter not revealed
    assert client.post(f"/conv/{cid}/group/reports/{rep['id']}/resolve", headers=riya, json={"action": "remove"}).json()["removed"] is True
    assert client.get(f"/conv/{cid}/group/reports", headers=riya).json()["reports"] == []
    msgs = {m["id"]: m for m in client.get(f"/conv/{cid}/messages", headers=ua).json()}; assert msgs[mid]["deleted"] is True


def test_group_rules(client, riya):
    """Curated #064: admins set house rules; every member reads them."""
    cid, (a, _b) = group_conv(client, riya); ua = hdr(client, a)
    assert client.patch(f"/conv/{cid}/group", headers=ua, json={"rules": "Be kind"}).status_code == 403
    assert client.patch(f"/conv/{cid}/group", headers=riya, json={"rules": "1. Be kind\n2. No spam"}).json()["rules"].startswith("1. Be kind")
    assert client.get(f"/conv/{cid}/group", headers=ua).json()["rules"] == "1. Be kind\n2. No spam"


def test_slow_mode_ignores_scheduled(client, riya):
    """Review fix: a message scheduled for later doesn't keep its sender slowed until then."""
    from app.db import SessionLocal
    from app import models as M
    cid, (a, _b) = group_conv(client, riya); ua = hdr(client, a)
    client.patch(f"/conv/{cid}/group", headers=riya, json={"slowModeSec": 30})
    with SessionLocal() as db:
        db.add(M.ChatMsg(conv_id=cid, sender=a, kind="text", text="later", at=M.now_ms() + 3_600_000, send_at=M.now_ms() + 3_600_000)); db.commit()
    assert client.post(f"/conv/{cid}/messages", headers=ua, json={"text": "now"}).status_code == 200
