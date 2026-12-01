"""ONE LIST row 1609: a paid-only Loop needs features.paidLoops; switched off, nobody can make one (or turn one into it),
and a Loop that already is paid-only may stay so or stop being it."""
from tests.test_v5 import set_features


def test_paid_only_needs_the_switch(client, riya, admin):
    set_features(client, admin, paidLoops=False)
    body = {"title": "Members only", "template": "short", "draft": {"text": "a"}}
    assert client.post("/loops", headers=riya, json={**body, "id": "lp_paid_off", "paidOnly": True}).status_code == 403
    l = client.post("/loops", headers=riya, json={**body, "id": "lp_paid_ok"}).json()
    assert client.patch(f"/loops/{l['id']}", headers=riya, json={"paidOnly": True}).status_code == 403
    set_features(client, admin, paidLoops=True)
    assert client.patch(f"/loops/{l['id']}", headers=riya, json={"paidOnly": True}).status_code == 200
    set_features(client, admin, paidLoops=False)
    assert client.patch(f"/loops/{l['id']}", headers=riya, json={"paidOnly": True}).status_code == 200      # already paid-only: may say so again
    assert client.patch(f"/loops/{l['id']}", headers=riya, json={"paidOnly": False}).status_code == 200     # and may stop
