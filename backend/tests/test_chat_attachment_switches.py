"""R184 item 4: chat attachments by type. Photos, videos, documents and contacts each have a switch (released surfaces: ON by default).
With the switch OFF the server refuses that attachment with 403. Voice notes already have voiceNotes. Location is a card with its own switch
(placeDrop), not an attachment kind here."""
from app.config_resolver import BASE


def switch(client, admin, **features):
    r = client.put("/admin/config/base", headers=admin, json={"features": features}); assert r.status_code == 200, r.text


def test_the_four_attachment_switches_are_released_and_on():
    for k in ("chatPhotos", "chatVideos", "chatDocuments", "chatContacts"):
        assert BASE["features"][k] is True, k


def friend_conv(client, riya):
    for m in ("u1", "u3", "u4", "u5", "u6", "u7"):
        r = client.post("/conv", headers=riya, json={"members": [m]})
        if r.status_code == 200: return r.json()["id"]
    raise AssertionError("no conv")


def test_a_contact_share_is_refused_when_the_contacts_switch_is_off(client, riya, admin):
    cid = friend_conv(client, riya)
    switch(client, admin, chatContacts=False)
    r = client.post(f"/conv/{cid}/messages", headers=riya, json={"kind": "contact", "contactId": "usr_nobody"})
    assert r.status_code == 403, r.text


def test_the_attachment_flag_is_chosen_by_the_media_kind():
    from app.routes_chat import attachment_flag
    assert attachment_flag("image") == "chatPhotos"
    assert attachment_flag("video") == "chatVideos"
    assert attachment_flag("document") == "chatDocuments"
    assert attachment_flag("file") == "chatDocuments"
    assert attachment_flag("audio") == "voiceNotes"      # a voice note sent as a file: turning documents off must not block it
