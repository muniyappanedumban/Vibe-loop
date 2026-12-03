"""A chunk sent twice (a phone that retries) stopped the whole server process: the second waited for the row on the event loop, and the first needed that loop to go on."""
import asyncio, inspect, time
import httpx
from tests.conftest import login


def test_a_repeated_chunk_never_stops_the_process(client):
    from app.main import app
    h = login(client, "u1@demo.vibeloop.app"); data = b"hello from a slow phone"
    sid = client.post("/uploads", headers=h, json={"filename": "a.txt", "size": len(data)}).json()["uploadId"]

    async def run():
        go = asyncio.Event()
        async def slow():
            yield data[:5]
            await go.wait()
            yield data[5:]
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app, raise_app_exceptions=False), base_url="http://testserver", headers=h) as c:
            url = f"/uploads/{sid}/chunk?offset=0"
            a = asyncio.create_task(c.put(url, content=slow())); await asyncio.sleep(1)
            b = asyncio.create_task(c.put(url, content=data)); t = time.monotonic(); await asyncio.sleep(1); late = time.monotonic() - t
            go.set(); return late, sorted([(await a).status_code, (await b).status_code])
    late, codes = asyncio.run(run())
    assert late < 5, f"the process stood still for {late:.0f} s"
    assert codes == [200, 409]


def test_no_upload_works_on_the_event_loop():
    from app import routes_media, routes_uploads, trust
    assert not [f for f in (routes_media.upload, routes_uploads.chunk, trust.upload) if inspect.iscoroutinefunction(f)]
