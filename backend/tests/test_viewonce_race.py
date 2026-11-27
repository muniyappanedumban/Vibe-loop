"""HGV2-D3: opening a view-once message is atomic — two concurrent opens by the same person reveal it once."""
from concurrent.futures import ThreadPoolExecutor
from tests.test_v2 import u


def test_concurrent_open_reveals_once(client, riya):
    u1 = u(client, "u1")
    v = client.post("/conv/cv_u1/messages", headers=riya, json={"text": "secret", "viewOnce": True}).json()
    with ThreadPoolExecutor(4) as ex:
        codes = list(ex.map(lambda _: client.post(f"/messages/{v['id']}/open", headers=u1).status_code, range(4)))
    assert sorted(codes) == [200, 409, 409, 409], codes
