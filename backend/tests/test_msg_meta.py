"""Curated P02/P18: forwarded label (count only) + edit history (members only, ≤5, cleared on unsend/erasure)."""
from tests.test_v6 import u


def test_forward_and_edit_history(client, riya):
    m = client.post("/conv/cv_u1/messages", headers=riya, json={"text": "v1"}).json()
    for t in ("v2", "v3"): client.patch(f"/messages/{m['id']}", headers=riya, json={"text": t})
    h = client.get(f"/messages/{m['id']}/edits", headers=u(client, "u1")).json()
    assert [v["text"] for v in h["versions"]] == ["v1", "v2"] and h["current"] == "v3"
    assert client.get(f"/messages/{m['id']}/edits", headers=u(client, "u2")).status_code == 404  # not a member
    row = next(x for x in client.get("/conv/cv_u1/messages", headers=riya).json() if x["id"] == m["id"])
    assert row["editCount"] == 2 and row["edited"] and row["forwarded"] is False
    other = next(c["id"] for c in client.get("/conv", headers=riya).json() if c["id"] != "cv_u1" and not c.get("request"))
    f = client.post(f"/messages/{m['id']}/forward", headers=riya, json={"convId": other}).json()
    assert f["forwarded"] is True and "from" not in str(f.get("forwardedFrom", ""))
    for _ in range(6): client.patch(f"/messages/{m['id']}", headers=riya, json={"text": "again"})
    assert len(client.get(f"/messages/{m['id']}/edits", headers=riya).json()["versions"]) == 5  # capped
    client.delete(f"/messages/{m['id']}", headers=riya)
    assert client.get(f"/messages/{m['id']}/edits", headers=riya).json()["versions"] == []
