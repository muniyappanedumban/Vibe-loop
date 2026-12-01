"""vibeloop2's V10 question (a8dac4a0): what the shipped app and an older client see at sign-up.
The phone app sends x-device-id on EVERY request (mobile/src/lib/api.ts), so its sign-up is 'surely this phone's' without a ticket.
A client with neither id nor ticket is asked for the prover's own details and is never shown or given anyone else's."""
from tests.test_auth_otp_v2 import signup   # noqa: F401  (also brings the SENT/deliver fixture module in)

DEV = {"x-device-id": "dev-0123456789abcdef01234567"}


def test_the_shipped_app_finishes_without_a_ticket(client):
    r = client.post("/auth/register", headers=DEV, json={"birthDate": "2000-01-01", "handle": "app.person", "name": "App", "email": "app@example.com"}).json()
    v = client.post("/auth/otp/verify", headers=DEV, json={"identifier": "@app.person", "code": r["demoCode"]})
    assert v.status_code == 200 and v.json()["user"]["handle"] == "@app.person", v.text


def test_an_older_client_with_no_id_and_no_ticket_is_asked_its_own_details(client):
    r = client.post("/auth/register", json={"birthDate": "2000-01-01", "handle": "old.client", "name": "Old", "email": "old@example.com"}).json()
    v = client.post("/auth/otp/verify", json={"identifier": "old@example.com", "code": r["demoCode"]})
    assert v.status_code == 409 and v.json()["detail"]["code"] == "own_details", v.text      # safe path: the prover gives their own
    v = client.post("/auth/otp/verify", json={"identifier": "old@example.com", "code": r["demoCode"], "birthDate": "1999-02-02", "name": "Prover", "handle": "prover.own"})
    assert v.status_code == 200 and v.json()["user"]["handle"] == "@prover.own", v.text      # never the registration's own @ID


def test_a_code_from_another_phones_sign_up_opens_nothing_and_shows_nothing(client):
    r = client.post("/auth/register", headers=DEV, json={"birthDate": "2000-01-01", "handle": "app.person2", "name": "Secret Name", "email": "app2@example.com"}).json()
    for h in ({}, {"x-device-id": "dev-another-phone-0000000000"}):
        v = client.post("/auth/otp/verify", headers=h, json={"identifier": "app2@example.com", "code": r["demoCode"]})
        assert v.status_code == 400 and "token" not in v.json(), v.text
        assert "Secret Name" not in v.text and "app.person2" not in v.text and "2000-01-01" not in v.text
