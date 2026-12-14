"""R94 S19 (bg vibeloop2): the live socket /ws checks its sign-in when it connects, end to end. No token, a made-up one, an expired or
signed-out one, a suspended or deleted account: the socket is closed with 4401/4403 before any "hello", and nothing about the person
is sent. A good one gets its hello. (An OPEN socket that is signed out later is closed too: test_one_signed_in_check, test_socket_ended.)"""
import pytest
from starlette.websockets import WebSocketDisconnect
from tests.test_one_signed_in_check import HOW, _do, _tok


def _refused(client, path: str) -> int:
    with pytest.raises(WebSocketDisconnect) as e:
        with client.websocket_connect(path) as ws: ws.receive_json()      # a hello here would be a sign-in that wasn't checked
    return e.value.code


@pytest.mark.parametrize("path", ["/ws", "/ws?token=", "/ws?token=x", "/ws?token=a.b.c"])
def test_no_or_made_up_token_is_refused(client, path):
    assert _refused(client, path) == 4401


def test_a_good_token_gets_its_hello(client, riya):
    with client.websocket_connect(f"/ws?token={_tok(riya)[7:]}") as ws: assert ws.receive_json()["type"] == "hello"


@pytest.mark.parametrize("how", HOW)
def test_an_ended_sign_in_cannot_connect(client, riya, how):
    t = _tok(riya)[7:]; _do(how, "usr_riya", "Bearer " + t)
    assert _refused(client, f"/ws?token={t}") == (4403 if how == "suspended" else 4401)
