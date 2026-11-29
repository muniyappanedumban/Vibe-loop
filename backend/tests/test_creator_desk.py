"""EM-02-019 creator desk: list + 360 view, money only with finance.read, read-only."""
from tests.conftest import login


def test_list_and_detail(client, admin, riya):
    client.post("/speakup", headers=login(client, "u4@demo.vibeloop.app"), json={"category": "harassment", "targetType": "user", "targetId": "usr_riya", "details": "rude"})
    rows = client.get("/admin/creators?sort=reports", headers=admin).json()
    assert rows and rows[0]["id"] == "usr_riya" and rows[0]["openReports"] >= 1
    assert client.get("/admin/creators?q=riya", headers=admin).json()[0]["handle"].lstrip("@").startswith("riya")
    d = client.get("/admin/creators/usr_riya", headers=admin).json()
    assert d["profile"]["id"] == "usr_riya" and d["safety"]["openReports"] >= 1 and d["money"] is not None and "balances" in d["money"]
    assert client.get("/admin/creators", headers=riya).status_code == 403
    assert client.get("/admin/creators/nope", headers=admin).status_code == 404
