"""RAJI's private computer (rajiOwnComputer, OFF): admin reads and changes the limits; a person can't; the limits stay inside their bounds."""


def test_own_computer_admin_only(client, riya, admin):
    assert client.get("/admin/rji/own-computer", headers=riya).status_code in (401, 403)
    before = client.get("/admin/rji/own-computer", headers=admin); assert before.status_code == 200
    d = before.json(); assert d["minutesPerTask"] >= 1 and d["tasksPerDay"] >= 0 and d["who"] in ("owner", "staff", "named", "plan")
    assert client.put("/admin/rji/own-computer", json={"minutesPerTask": 500}, headers=admin).status_code == 422
    assert client.put("/admin/rji/own-computer", json={"who": "everyone"}, headers=admin).status_code == 422
    r = client.put("/admin/rji/own-computer", json={"minutesPerTask": 7, "tasksPerDay": 2}, headers=admin)
    assert r.status_code == 200
    after = client.get("/admin/rji/own-computer", headers=admin).json(); assert after["minutesPerTask"] == 7 and after["tasksPerDay"] == 2
