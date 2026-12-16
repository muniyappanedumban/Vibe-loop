"""The load tools' own connection (17 Dec): right codes for answers with a length, in pieces and after the server closed a resting connection."""
import asyncio, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parents[2] / "scripts" / "loadtest"))
from one_connection import person  # noqa: E402


def test_one_connection_reads_every_kind_of_answer():
    seen = []

    async def serve(r, w):
        seen.append("connect")
        try:
            while True:
                head = (await r.readuntil(b"\r\n\r\n")).decode(); path = head.split(" ")[1]; seen.append(path)
                if "Content-Length" in head: seen.append((await r.readexactly(int(head.split("Content-Length: ")[1].split("\r\n")[0]))).decode())
                if path == "/pieces": w.write(b"HTTP/1.1 200 OK\r\nTransfer-Encoding: chunked\r\n\r\n3\r\nabc\r\n2\r\nde\r\n0\r\n\r\n")
                else: w.write(b"HTTP/1.1 404 Not Found\r\ncontent-length: 2\r\n\r\nno")
                await w.drain()
                if path == "/last": return w.close()
        except asyncio.IncompleteReadError: w.close()

    async def run():
        srv = await asyncio.start_server(serve, "127.0.0.1", 0); p = person(f"http://127.0.0.1:{srv.sockets[0].getsockname()[1]}", {"Authorization": "Bearer x"})
        got = [await p.ask("/a"), await p.ask("/pieces"), await p.ask("/say", body={"text": "hi"}), await p.ask("/last")]
        await asyncio.sleep(.05); got.append(await p.ask("/again")); p.close(); srv.close(); return got
    assert asyncio.run(run()) == [404, 200, 404, 404, 404]
    assert seen.count("connect") == 2 and '{"text": "hi"}' in seen
