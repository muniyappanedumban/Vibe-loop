#!/usr/bin/env python3
"""100 made-up people use LoopVib at the same time, on THIS machine only (owner, 16 Dec: "create fake agents, test everything yourself").
No AI: a fixed script. They sign up with the test codes, post, put up a story, like, comment, follow, make friends, chat, make groups, ring each
other, open a Party, search, ask RAJI, write an ad draft, report and block, while the admin switches a feature off and on, and some delete their account.

  SEED_PASSWORD=… python3 scripts/virtual_testers.py --base http://127.0.0.1:58911 --people 100 --json out.json

The server: a local copy on its own empty database (several uvicorn workers on a busy computer: add --timeout-worker-healthcheck 60, else
uvicorn stops a worker that is busy for 5 seconds), seeded, with DEMO_OTP=1, NO SMS/email/payment keys, and TRUST_PROXY=1 (each person comes from
their own made-up address, else the limits per address rightly stop 100 sign-ups from one phone line).
Needs httpx and websockets (backend/requirements). ffmpeg makes the small video for the Party; without it the Party counts as not covered.
Each line: OK / OFF (the admin's switch is off and it could not be switched on) / FAIL. Exit code 1 when anything failed.
NOT covered, and never claimed: the sound and picture of a call, headsets, real SMS and e-mail, payments, pushes on a phone, the screens themselves."""
import argparse, asyncio, json, os, random, shutil, subprocess, sys, tempfile, time, uuid
from collections import defaultdict
from urllib.parse import urlsplit
import httpx, websockets

ap = argparse.ArgumentParser(); ap.add_argument("--base", default="http://127.0.0.1:58911"); ap.add_argument("--people", type=int, default=100)
ap.add_argument("--admin", default="admin@vibeloop.app"); ap.add_argument("--json"); ap.add_argument("--seed", type=int, default=23); A = ap.parse_args()
u_ = urlsplit(A.base)
if u_.scheme != "http" or u_.hostname not in ("127.0.0.1", "localhost", "::1") or u_.username: sys.exit("Refused: this script writes data and only talks to this machine")
if A.people < 8: sys.exit("At least 8 people")
PW = os.environ.get("SEED_PASSWORD") or sys.exit("Set SEED_PASSWORD")
RUN, R = uuid.uuid4().hex[:5], random.Random(A.seed)
ON = ("phoneFirstSignup", "calls", "groupCalls", "watchParty", "rji", "ads", "adsManager", "adsManagerApp", "postsSave", "speakUp", "unifiedSearch", "raji01", "rjiChat", "rjiScheduling", "chatbot")      # what the run needs; put back at the end
STEP: dict[str, dict] = defaultdict(lambda: {"ok": 0, "off": 0, "fail": 0, "ms": [], "why": defaultdict(int)})


class Off(Exception): pass
class Bad(Exception): pass


class Person:
    def __init__(self, i: int, c: httpx.AsyncClient):
        self.i, self.c, self.token, self.id, self.name = i, c, "", "", f"Tester {i}"
        self.handle = f"vt{RUN}{i}"; self.ip = f"10.{i // 250}.{i % 250}.7"; self.ws = None; self.heard: list[dict] = []; self.reader = None; self.post = ""; self.alive = False

    async def req(self, method: str, path: str, body=None, ok=(200, 201), files=None):
        h = {"X-Forwarded-For": self.ip, "x-device-id": f"vt-{RUN}-{self.i}", **({"Authorization": f"Bearer {self.token}"} if self.token else {})}
        r = await self.c.request(method, path, json=body, files=files, headers=h)
        try: d = r.json()
        except ValueError: d = None
        if r.status_code in ok: return d
        why = str(d.get("detail") if isinstance(d, dict) else r.text)[:160]
        if r.status_code in (403, 404) and any(w in why.lower() for w in ("switched off", "not enabled", "turned off", "not available")): raise Off(why)
        raise Bad(f"{method} {path.split('?')[0]} {r.status_code}: {why}")

    async def connect(self):
        self.ws = await websockets.connect(A.base.replace("http", "ws", 1) + f"/ws?token={self.token}", max_size=2 ** 22, open_timeout=30)
        async def read():
            try:
                async for m in self.ws: self.heard.append(json.loads(m))
            except Exception: pass
        self.reader = asyncio.create_task(read()); await self.hear("hello")

    async def say(self, **m): await self.ws.send(json.dumps(m))

    async def hear(self, *types, secs=20, **want):
        end = time.monotonic() + secs
        while time.monotonic() < end:
            for m in self.heard:
                if m.get("type") in types and all(m.get(k) == v for k, v in want.items()): self.heard.remove(m); return m
            for m in self.heard:
                if m.get("type") == "error" and types != ("error",):
                    self.heard.remove(m)
                    if m.get("code") == "disabled": raise Off(m.get("message"))
                    raise Bad(f"live answer {m.get('code')}: {m.get('message')} ({m.get('ref')})")
            await asyncio.sleep(.02)
        raise Bad(f"nothing heard: {'/'.join(types)} in {secs} s")


async def step(name: str, go):
    """One thing one person does: timed, counted; a fault never stops the others. → its answer, or None."""
    s = STEP[name]; t = time.perf_counter()
    try: out = await go; s["ok"] += 1; s["ms"].append((time.perf_counter() - t) * 1000); return True if out is None else out
    except Off as e: s["off"] += 1; s["why"][str(e)[:140]] += 1
    except Exception as e: s["fail"] += 1; s["why"][f"{'' if isinstance(e, Bad) else type(e).__name__ + ': '}{e}"[:200]] += 1


async def refused(go, codes=("403", "404")):
    """Something that must NOT work."""
    try: await go
    except Off: return True
    except Bad as e:
        if any(f" {c}:" in str(e) for c in codes): return True
        raise
    raise Bad("it worked, and it must not")


def need(x, why):
    if not x: raise Bad(why)
    return x


def rows(d): return d if isinstance(d, list) else (d or {}).get("items") or (d or {}).get("posts") or []


async def sign_up(p: Person):
    phone = f"9{(int(RUN, 16) * 1000 + p.i) % 10 ** 9:09d}"
    s = await p.req("POST", "/auth/phone/start", {"phone": phone}); need(s.get("demoCode"), "no test code: start the server with DEMO_OTP=1")
    wrong = "000000" if s["demoCode"] != "000000" else "111111"
    if p.i % 10 == 0: await refused(p.req("POST", "/auth/phone/verify", {"phone": phone, "code": wrong}), ("400",))
    v = await p.req("POST", "/auth/phone/verify", {"phone": phone, "code": s["demoCode"]}); proof = need(v.get("phoneProof") or v.get("proof"), f"no proof: {list(v)}")
    mail = f"{p.handle.lstrip('@')}@example.com"
    r = await p.req("POST", "/auth/register", {"handle": p.handle, "name": p.name, "email": mail, "phone": phone, "phoneProof": proof, "birthDate": "1995-04-12"})
    d = await p.req("POST", "/auth/register/verify", {"email": mail, "emailCode": r["demoCode"], "ticket": r.get("signupTicket")})
    p.token = need(d.get("token"), "no session after the codes"); p.id = d["user"]["id"]; p.handle = d["user"].get("handle") or p.handle; p.alive = True


async def glow(p: Person, q: Person):
    d = await step("post", p.req("POST", "/posts", {"kind": "thought", "text": f"Good morning from {p.name} #test{RUN}"}))
    if d: p.post = d["id"]
    await step("story", p.req("POST", "/sparks", {"text": f"Story of {p.name}", "hours": 24}))
    await step("feed", p.req("GET", "/feed?limit=20")); await step("app start", p.req("GET", "/bootstrap"))
    async def follow(): d = await p.req("POST", f"/edges/follow/{q.id}", {"on": True}); need(d.get("on") is True or d.get("state") == "requested", f"follow answered {d}")
    await step("follow", follow())


async def react(p: Person, q: Person):
    if not q.post: return
    await step("like", p.req("POST", f"/posts/{q.post}/react", {"key": "heart", "on": True}))
    await step("comment", p.req("POST", f"/posts/{q.post}/comments", {"text": f"Very nice, {q.name}"}))
    await step("save a post", p.req("POST", f"/edges/save/{q.post}", {"on": True}))
    async def there(): d = await q.req("GET", f"/posts/{q.post}/comments"); need(any(c.get("by") in (p.id, None) or (c.get("user") or c.get("author") or {}).get("id") == p.id for c in rows(d)), "the comment isn't under the post")
    await step("comment is seen by the author", there())


async def chat(p: Person, q: Person):
    async def friends():
        await p.req("POST", "/friends/request", {"handle": q.handle}); inc = (await q.req("GET", "/friends"))["incoming"]
        r = need(next((x for x in inc if x["from"]["id"] == p.id), None), "the request didn't arrive"); await q.req("POST", f"/friends/requests/{r['id']}/accept")
    if not await step("friend request and yes", friends()): return None
    c = await step("open a chat", p.req("POST", "/conv", {"members": [q.id]}))
    if not c: return None
    word = f"hello {uuid.uuid4().hex[:8]}"
    async def live():
        m = await p.req("POST", f"/conv/{c['id']}/messages", {"text": word, "id": f"vt{uuid.uuid4().hex[:12]}"}); await q.hear("message", "message.new", "msg", "conv.message", secs=20)
        need(any(x["id"] == m["id"] and x.get("text") == word for x in rows(await q.req("GET", f"/conv/{c['id']}/messages"))), "the message isn't in the other person's chat")
    await step("message arrives live", live())
    async def once():
        i = f"vt{uuid.uuid4().hex[:12]}"
        for _ in range(2): await p.req("POST", f"/conv/{c['id']}/messages", {"text": "sent twice", "id": i})
        need(sum(x["id"] == i for x in rows(await q.req("GET", f"/conv/{c['id']}/messages"))) == 1, "a message sent twice is there twice")
    await step("a message sent twice is there once", once())
    return c["id"]


async def call(p: Person, q: Person):
    cid = f"call_{uuid.uuid4().hex[:12]}"
    await p.say(type="call.invite", to=q.id, media="audio", callId=cid, sdp="v=0 test"); await p.hear("call.ringing", callId=cid); await q.hear("call.invite", callId=cid)
    await q.say(type="call.answer", callId=cid, sdp="v=0 test"); await p.hear("call.answer", callId=cid)
    await p.say(type="call.ice", callId=cid, candidate={"candidate": "test"}); await q.hear("call.ice", callId=cid)
    await p.say(type="call.end", callId=cid); await q.hear("call.end", callId=cid)
    need(any(x["id"] == cid for x in rows(await q.req("GET", "/calls")) or (await q.req("GET", "/calls")).get("calls", [])), "the call isn't in the call list")


async def group_call(p: Person, g: str, others: list[Person]):
    await p.say(type="call.group.start", convId=g, media="audio"); s = await p.hear("call.group.state", "call.group.exists"); cid = s.get("callId") or (s.get("call") or {}).get("id")
    for q in others:
        await q.hear("call.group.ring", callId=cid); await q.say(type="call.group.join", callId=cid); await q.hear("call.group.state"); await p.hear("call.group.joined", callId=cid)
    for q in (p, *others): await q.say(type="call.group.leave", callId=cid)
    await others[-1].hear("call.group.left", "call.group.ended", callId=cid)


async def party(p: Person, g: str, others: list[Person], video: str):
    await p.say(type="party.start", convId=g, postId=video); await p.hear("party.state", convId=g)
    for q in others: await q.hear("party.start", convId=g)
    await p.say(type="party.sync", convId=g, playing=True, pos=3.5)
    for q in others: need((await q.hear("party.sync", convId=g))["state"].get("playing") is True, "the film didn't start for the others")
    await p.say(type="party.end", convId=g); await others[0].hear("party.end", convId=g)


async def make_video(p: Person) -> str:
    if not shutil.which("ffmpeg"): raise Off("ffmpeg isn't here: the Party needs a video")
    with tempfile.TemporaryDirectory() as d:
        f = os.path.join(d, "t.mp4")
        await asyncio.to_thread(subprocess.run, ["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "testsrc=size=360x640:rate=15:duration=2", "-pix_fmt", "yuv420p", f], check=True)
        m = await p.req("POST", "/media", files={"file": ("t.mp4", open(f, "rb").read(), "video/mp4")})
    return (await p.req("POST", "/posts", {"kind": "motion", "text": "A small test film", "mediaUrl": m["url"]}))["id"]


async def advert(p: Person):
    await p.req("POST", "/business/account", {"businessName": f"Test Shop {p.i}", "email": f"shop{RUN}{p.i}@example.com"}); now = int(time.time() * 1000)
    c = await p.req("POST", "/business/campaigns", {"name": "Test ad", "objective": "reach", "postId": p.post, "budget": 50000, "startAt": now + 3600_000, "endAt": now + 7 * 86400_000})
    need(c.get("status") == "draft", f"a new campaign is {c.get('status')}, not a draft")


class Admin(Person):
    async def enter(self): d = await self.req("POST", "/auth/login", {"email": A.admin, "password": PW}); self.token = need(d.get("token"), "the admin got no session (second step on?)"); self.id = d["user"]["id"]
    async def turn(self, key: str, on: bool):
        d = await self.req("PUT", f"/admin/features/center/{key}/switch", {"on": on, "reason": "virtual testers, local copy"}, ok=(200, 202)); need("version" in d, f"the switch waits for a second person: {d}")


async def switches(a: Admin, people: list[Person], other_post: str):
    """The admin switches saving off for everyone while people work, then for one person only."""
    p, q = people[0], people[1]
    async def save(x, want): await x.req("POST", f"/edges/save/{other_post}", {"on": want})
    async def all_off():
        for x in (p, q): await save(x, False)
        await a.turn("postsSave", False)
        try:
            for x in (p, q): await refused(save(x, True))
        finally: await a.turn("postsSave", True)
        await save(p, True); await save(p, False)
    await step("admin: off for everyone, then on again", all_off())
    async def one_off():
        await a.req("PUT", f"/admin/config/user:{p.id}", {"features": {"postsSave": False}})
        try: await refused(save(p, True)); await save(q, True)
        finally: await a.req("PUT", f"/admin/config/user:{p.id}", {})
        await save(p, True)
    await step("admin: off for one person only", one_off())
    await step("a person can't use the admin's switch", refused(p.req("PUT", "/admin/features/center/postsSave/switch", {"on": False, "reason": "not an admin"}), ("401", "403", "404")))


async def safety(p: Person, q: Person, cid: str | None):
    await step("report a post", p.req("POST", "/speakup", {"category": "complaint", "targetType": "post", "targetId": q.post, "details": "Test report by a virtual tester"}))
    async def block():
        await p.req("POST", f"/edges/block/{q.id}", {"on": True})
        if cid: await refused(q.req("POST", f"/conv/{cid}/messages", {"text": "can you hear me"}))
        await refused(q.req("POST", "/friends/request", {"handle": p.handle}), ("403", "404", "409"))
        await refused(q.req("GET", f"/posts/{p.post}"), ("403", "404"))
        need(p.id not in json.dumps((await q.req("GET", f"/search/v2?q={p.handle.lstrip('@')}")).get("people")), "a blocked person still finds them in the search")
    await step("a blocked person reaches nothing", block())


async def leave(p: Person, q: Person):
    async def go():
        await refused(p.req("POST", "/me/delete", {"confirm": "wrong"}), ("400",)); d = await p.req("POST", "/me/delete", {"confirm": p.handle}); need(d.get("scheduled") or d.get("deleted"), f"answered {d}")
        await refused(p.req("GET", "/me"), ("401", "403")); p.alive = False
    await step("delete the account", go())


async def main():
    t0 = time.time(); lim = httpx.Limits(max_connections=A.people * 2)
    async with httpx.AsyncClient(base_url=A.base, timeout=90, limits=lim) as c:
        a = Admin(9999, c); await a.enter()
        center = (await a.req("GET", "/admin/features/center"))["items"]; was = {x.get("key") or x.get("id"): x.get("switchOn") for x in center}
        turned = [k for k in ON if was.get(k) is False]      # only these are touched, and put back at the end
        for k in turned: await step(f"admin: {k} on", a.turn(k, True))
        gate = asyncio.Semaphore(20)
        async def in_turn(go):
            async with gate: return await go
        all_ = [Person(i, c) for i in range(A.people)]
        await asyncio.gather(*[in_turn(step("sign up", sign_up(p))) for p in all_]); ps = [p for p in all_ if p.alive]
        print(f"{len(ps)} of {A.people} are in after {time.time() - t0:.0f} s", flush=True)
        if len(ps) < 8: return report(t0)
        await asyncio.gather(*[in_turn(step("live connection", p.connect())) for p in ps]); ps = [p for p in ps if p.ws]
        pairs = [(ps[i], ps[i + 1]) for i in range(0, len(ps) - 1, 2)]
        await asyncio.gather(*[glow(p, R.choice([x for x in ps if x is not p])) for p in ps])
        await asyncio.gather(*[react(p, q) for p, q in pairs], *[react(q, p) for p, q in pairs])
        convs = await asyncio.gather(*[chat(p, q) for p, q in pairs]); print(f"chats done after {time.time() - t0:.0f} s", flush=True)
        async def lot(i):
            four = [x for pr in pairs[i:i + 2] for x in pr]
            if len(four) < 4: return
            g = await step("make a group", four[0].req("POST", "/conv", {"members": [x.id for x in four[1:]], "title": f"Group {i}"}))
            if not g: return
            word = f"group {uuid.uuid4().hex[:6]}"
            async def msg():
                await four[0].req("POST", f"/conv/{g['id']}/messages", {"text": word})
                for x in four[1:]: need(any(m.get("text") == word for m in rows(await x.req("GET", f"/conv/{g['id']}/messages"))), "a member doesn't see the group's message")
            await step("a group message reaches everyone", msg())
            friend = four[1]
            await step("group call (signals only)", group_call(four[0], g["id"], [friend]))
            if i % 8 == 0 and (v := await step("post a video", make_video(four[0]))): await step("Party", party(four[0], g["id"], four[1:], v))
        await asyncio.gather(*[step("call (signals only)", call(p, q)) for p, q in pairs])
        await asyncio.gather(*[lot(i) for i in range(0, len(pairs), 2)]); print(f"groups, calls and Party done after {time.time() - t0:.0f} s", flush=True)
        async def ask(p): d = await p.req("POST", "/raji/ask", {"text": "How do I change my password?"}); need(d.get("say") or d.get("kind"), f"an empty answer: {d}")
        async def remind(p):
            d = await p.req("POST", "/rji/chat", {"text": "remind me to drink water tomorrow at 8 am"}); need("Reminder set" in ((d.get("reply") or {}).get("text") or ""), f"no reminder was set: {(d.get('reply') or {}).get('text')}")
        async def find(p, q, path): need(q.id in json.dumps(await p.req("GET", f"{path}?q={q.handle.lstrip('@')}")), "a person can't be found by their @ID")
        async def working():      # ordinary use goes on while the admin switches
            for _ in range(3):
                for p in ps[8:]: await p.req("GET", "/feed?limit=10")
        busy = asyncio.create_task(step("feeds keep working while the admin switches", working()))
        await switches(a, ps[:2], ps[3].post); await busy
        await asyncio.gather(*[in_turn(step("search", find(p, q, "/search/v2"))) for p, q in pairs], *[in_turn(step("search everything", find(p, q, "/search/all"))) for p, q in pairs[:20]],
                             *[in_turn(step("RAJI answers", ask(p))) for p in ps[:40]], *[in_turn(step("RAJI sets a reminder", remind(p))) for p in ps[:20]], *[in_turn(step("ad draft (nothing paid)", advert(p))) for p in ps[:20] if p.post])
        n = max(2, len(pairs) // 5)
        await asyncio.gather(*[safety(*pairs[k], convs[k]) for k in range(len(pairs) - n, len(pairs)) if pairs[k][0].post and pairs[k][1].post])      # a post that failed is counted once, above
        await asyncio.gather(*[leave(p, q) for p, q in pairs[:n]])
        for k in turned: await step("admin: put back", a.turn(k, False))
        for p in ps:
            if p.ws: await p.ws.close()
    return report(t0)


def report(t0) -> int:
    out = []
    for n, s in STEP.items():
        ms = sorted(s["ms"]); out.append({"step": n, "ok": s["ok"], "off": s["off"], "fail": s["fail"], "p95ms": round(ms[int(len(ms) * .95) - (len(ms) == 1)]) if ms else None, "why": dict(sorted(s["why"].items(), key=lambda x: -x[1])[:5])})
        print(f"{'FAIL' if s['fail'] else 'OFF ' if s['off'] else 'OK  '} {n:46} ok {s['ok']:4}  off {s['off']:3}  fail {s['fail']:3}  95% within {out[-1]['p95ms']} ms")
        for w, k in out[-1]["why"].items(): print(f"       {k} × {w}")
    f = sum(x["fail"] for x in out); print(f"\n{sum(x['ok'] for x in out)} done, {f} failed, {sum(x['off'] for x in out)} switched off, in {time.time() - t0:.0f} s")
    if A.json: json.dump({"people": A.people, "steps": out}, open(A.json, "w"), indent=1)
    return 1 if f else 0


if __name__ == "__main__": sys.exit(asyncio.run(main()))
