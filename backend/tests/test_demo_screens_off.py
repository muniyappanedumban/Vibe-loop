from app.config_resolver import DEMO_ONLY_SCREENS


def test_demo_screens_hidden_by_default_and_switchable(client, admin, riya):
    s = client.get("/app-config", headers=riya).json()["screens"]
    for k in DEMO_ONLY_SCREENS: assert s[k] is False, k
    assert s["Loops"] is True and s["Audio"] is True           # real screens stay on
    r = client.put("/admin/config/base", headers=admin, json={"screens": {"Editor": True}}); assert r.status_code == 200, r.text
    assert client.get("/app-config", headers=riya).json()["screens"]["Editor"] is True   # testers can turn one back on
