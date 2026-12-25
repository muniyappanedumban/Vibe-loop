"""No test loads a real model (conftest closes port 11434), and RAJI without a model answers by its rules at once."""
import time
import httpx, pytest


@pytest.mark.parametrize("host", ["127.0.0.1", "localhost"])
def test_the_model_server_of_this_computer_is_out_of_reach(host):
    with pytest.raises(httpx.ConnectError): httpx.get(f"http://{host}:11434/api/tags", timeout=2, trust_env=False)

def test_without_a_model_the_answer_is_none_at_once():
    from app import rji_models as R
    t0 = time.monotonic(); assert R.server_reply({**R.DEFAULTS, "serverOn": True, "serverModel": "qwen2.5:7b"}, [{"from": "user", "text": "Where is my order?"}]) is None and time.monotonic() - t0 < 5
