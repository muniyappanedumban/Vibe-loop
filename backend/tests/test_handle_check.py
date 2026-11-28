# EM-17-008 live @ID availability: taken / reserved / bad format / free.
def test_handle_check(client, riya):
    me = client.get("/me", headers=riya).json()["handle"].lstrip("@")
    assert client.get(f"/handles/check?h={me}").json() == {"available": False, "reason": "That @ID is taken"}
    assert client.get("/handles/check?h=a!").json()["available"] is False
    r = client.get("/handles/check?h=fresh_name_9921").json(); assert r == {"available": True, "reason": None}
