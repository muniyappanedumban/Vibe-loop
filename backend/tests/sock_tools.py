"""For tests with a live socket. Nothing here waits without a limit, and no reader thread stays behind."""
import json
import time
import uuid
import anyio

def recv(ws, secs=10):
    """As receive_json, but TimeoutError after `secs` (the wait itself is cancelled, in the socket's own loop)."""
    async def one():
        with anyio.fail_after(secs): return await ws._send_rx.receive()
    m = ws.portal.call(one); ws._raise_on_close(m); return json.loads(m["text"])

def until(f, secs=5):
    end = time.time() + secs
    while time.time() < end and not f(): time.sleep(0.02)
    return f()

def up_to_canary(ws, uid, secs=10):
    """What this socket was sent before a marker that is delivered to it now, the same way as every event. Call it when the action is over: events are sent by another thread, so a
    pong says nothing about them. One process only."""
    from app import realtime as RT
    name, out, end = "canary." + uuid.uuid4().hex, [], time.time() + secs
    RT.hub.deliver_local([uid], {"type": name})
    while (e := recv(ws, max(0.1, end - time.time())))["type"] != name: out.append(e)
    return out
