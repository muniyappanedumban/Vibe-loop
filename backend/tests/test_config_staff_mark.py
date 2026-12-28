"""A page that is off tells staff which switch it is: /app-config says "staff" to staff, and to nobody else."""


def test_only_staff_get_the_mark(client, admin, riya):
    assert client.get("/app-config", headers=admin).json()["staff"] is True
    assert "staff" not in client.get("/app-config", headers=riya).json() and "staff" not in client.get("/app-config").json()
