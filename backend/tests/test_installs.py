from tests.conftest import login

def test_installs_measured(client, admin, riya):
    client.post("/push/token", headers=riya, json={"token": "ExponentPushToken[inst1234]", "platform": "android"})
    r = client.get("/admin/installs", headers=admin).json()
    assert r["pushDevices"]["android"] >= 1 and r["accounts"]["total"] >= 2 and len(r["newDevicesByDay"]) == 14
    assert r["activeDevices"]["month"] >= r["activeDevices"]["day"] >= 0
    assert client.get("/admin/installs", headers=riya).status_code == 403
