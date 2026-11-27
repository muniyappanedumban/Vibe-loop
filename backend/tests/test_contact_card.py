"""EM-12-020: share a contact card in Hush — @ID, name, id only; blocked / hidden people can't be shared."""
from tests.conftest import login


def test_share_contact_card(client, riya):
    r = client.post("/conv/cv_u1/messages", headers=riya, json={"kind": "contact", "contactId": "u2"})
    assert r.status_code == 200, r.text
    m = r.json(); ref = m["ref"]
    assert m["kind"] == "contact" and ref["type"] == "contact" and ref["id"] == "u2" and ref["handle"]
    assert "email" not in ref and "phone" not in ref
    assert client.post("/conv/cv_u1/messages", headers=riya, json={"kind": "contact", "contactId": "nobody"}).status_code == 404
