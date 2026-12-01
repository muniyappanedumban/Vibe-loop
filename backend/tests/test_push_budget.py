"""Proposal P10: personal notification budget — at most N message pushes an hour; the rest stay in-app."""
from tests.test_v6 import u, expo  # noqa: F401


def test_budget(client, riya, expo):
    a1 = u(client, "u1"); client.post("/push/token", headers=a1, json={"token": "ExponentPushToken[b1]", "platform": "ios"})
    assert client.put("/me/push-prefs", headers=a1, json={"budgetPerHour": 2}).json()["budgetPerHour"] == 2
    n = len(expo)
    for i in range(4): client.post("/conv/cv_u1/messages", headers=riya, json={"text": f"m{i}"})
    assert len(expo) - n == 2  # capped
    client.put("/me/push-prefs", headers=a1, json={"budgetPerHour": 0})
    client.post("/conv/cv_u1/messages", headers=riya, json={"text": "free"}); assert len(expo) - n == 3
    assert client.put("/me/push-prefs", headers=a1, json={"budgetPerHour": 99}).status_code == 422
