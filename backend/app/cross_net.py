"""The five outside apps of "Post once everywhere" (cross_post.py): how each is asked. Only these fixed addresses are called, always with the person's own link.
Nothing here reads the database. Every call either gives what the service itself confirmed or raises Refused with plain words; a success is never assumed.
NOT TRIED AGAINST THE REAL SERVICES YET: that needs the app keys and reviews of Meta and Google (the tests answer in their place)."""
import os, re, time
from urllib.parse import urlsplit
import httpx

GRAPH, THREADS, GOOGLE, TG = "https://graph.facebook.com", "https://graph.threads.net", "https://www.googleapis.com", "https://api.telegram.org"
HOSTS = frozenset({"graph.facebook.com", "graph.threads.net", "www.googleapis.com", "oauth2.googleapis.com", "api.telegram.org"})
WAIT = httpx.Timeout(20.0)
NAMES = {"telegram": "Telegram", "instagram": "Instagram", "facebook": "Facebook Page", "threads": "Threads", "youtube": "YouTube"}
OAUTH = {
    "facebook": {"auth": "https://www.facebook.com/{v}/dialog/oauth", "token": GRAPH + "/{v}/oauth/access_token", "scope": "pages_show_list,pages_manage_posts,pages_read_engagement,pages_manage_engagement,pages_read_user_content,pages_messaging"},
    "instagram": {"auth": "https://www.facebook.com/{v}/dialog/oauth", "token": GRAPH + "/{v}/oauth/access_token", "scope": "pages_show_list,pages_read_engagement,instagram_basic,instagram_content_publish,instagram_manage_comments,instagram_manage_messages"},
    "threads": {"auth": "https://threads.net/oauth/authorize", "token": THREADS + "/oauth/access_token", "scope": "threads_basic,threads_content_publish,threads_read_replies,threads_manage_replies"},
    "youtube": {"auth": "https://accounts.google.com/o/oauth2/v2/auth", "token": "https://oauth2.googleapis.com/token", "scope": "https://www.googleapis.com/auth/youtube.upload https://www.googleapis.com/auth/youtube.force-ssl https://www.googleapis.com/auth/youtube.readonly", "extra": {"access_type": "offline", "prompt": "consent"}},
}
LONGEST = {"telegram": 1000, "instagram": 2200, "facebook": 5000, "threads": 500, "youtube": 4900}


class Refused(Exception):
    """again: trying later may work. relink: the person must link the app again."""
    def __init__(self, why: str, again: bool = False, relink: bool = False): super().__init__(why); self.why, self.again, self.relink = why, again, relink


def part(x) -> str:
    """One piece of an address (a version, an id, a bot's token): only letters, numbers and _ . : - may go in, so it can never lead to another place."""
    s = str(x)
    if not re.match(r"^[A-Za-z0-9_.:-]+$", s) or s.endswith("\n") or not s.strip("."): raise Refused("That address is not right")
    return s

def ask(method: str, url: str, **kw) -> dict:
    """One call, only by https and only to the five services. The address with its token never goes into an error or a log."""
    at = urlsplit(url)
    if at.scheme != "https" or at.netloc not in HOSTS: raise Refused("That address is not one of the other apps")
    try: r = httpx.request(method, url, timeout=kw.pop("timeout", WAIT), follow_redirects=False, **kw)
    except httpx.HTTPError: raise Refused("The other app did not answer", again=True) from None
    try: j = r.json()
    except ValueError: j = {}
    j = j if isinstance(j, dict) else {}
    e = j.get("error"); code = e.get("code") if isinstance(e, dict) else None
    if r.status_code == 401 or code in (190, 102): raise Refused("The link has ended. Link the app again", relink=True)
    if r.status_code == 429 or code in (4, 17, 32, 613): raise Refused("The other app says: too many for now", again=True)
    if r.status_code >= 500: raise Refused("The other app has a problem", again=True)
    if r.status_code >= 400 or (e and method != "GET") or j.get("ok") is False:
        words = (e.get("error_user_msg") or e.get("message")) if isinstance(e, dict) else j.get("description") or (e if isinstance(e, str) else None)
        raise Refused(f"The other app refused: {str(words or r.status_code)[:160]}")
    j["_headers"] = dict(r.headers) if hasattr(r, "headers") else {}; return j

def words(svc: str, text: str, link: str) -> str:
    """The caption with the LoopVib link at its end, never cut in the link."""
    room = LONGEST[svc] - len(link) - 2; t = text.strip(); t = t if len(t) <= room else t[:max(room - 1, 0)].rstrip() + "…"
    return f"{t}\n\n{link}".strip()


# ---------------------------------------------------------------- linking
def exchange(svc: str, cfg: dict, secret: str, code: str, back: str) -> dict:
    """The code of the sign-in for tokens. Long ones where the service has them."""
    v = part(cfg.get("graph") or "v24.0"); o = OAUTH[svc]; j = ask("POST", o["token"].format(v=v), data={"client_id": cfg["clientId"], "client_secret": secret, "code": code, "redirect_uri": back, "grant_type": "authorization_code"})
    if not j.get("access_token"): raise Refused("The sign-in was not finished")
    if svc in ("facebook", "instagram"):
        l = ask("GET", f"{GRAPH}/{v}/oauth/access_token", params={"grant_type": "fb_exchange_token", "client_id": cfg["clientId"], "client_secret": secret, "fb_exchange_token": j["access_token"]})
        return {"token": l.get("access_token") or j["access_token"], "until": int(time.time()) + int(l.get("expires_in") or 5_000_000)}
    if svc == "threads":
        l = ask("GET", f"{THREADS}/access_token", params={"grant_type": "th_exchange_token", "client_secret": secret, "access_token": j["access_token"]})
        return {"token": l.get("access_token") or j["access_token"], "until": int(time.time()) + int(l.get("expires_in") or 5_000_000)}
    return {"token": j["access_token"], "refresh": j.get("refresh_token"), "until": int(time.time()) + int(j.get("expires_in") or 3600)}

def fresh(svc: str, cfg: dict, secret: str, tok: dict) -> dict:
    """A new token when the old one is about to end; the same one otherwise."""
    left = int(tok.get("until") or 0) - int(time.time())
    if svc == "youtube" and left < 120:
        if not tok.get("refresh"): raise Refused("The link has ended. Link the app again", relink=True)
        j = ask("POST", OAUTH["youtube"]["token"], data={"client_id": cfg["clientId"], "client_secret": secret, "refresh_token": tok["refresh"], "grant_type": "refresh_token"})
        return {**tok, "token": j["access_token"], "until": int(time.time()) + int(j.get("expires_in") or 3600)}
    if svc == "threads" and left < 7 * 86400:
        j = ask("GET", f"{THREADS}/refresh_access_token", params={"grant_type": "th_refresh_token", "access_token": tok["token"]})
        return {**tok, "token": j["access_token"], "until": int(time.time()) + int(j.get("expires_in") or 5_000_000)}
    return tok

def places(svc: str, cfg: dict, tok: dict) -> list[dict]:
    """Where this link can post: [{id, name, token?, page?}]. A personal Facebook profile and a personal Instagram account can't be posted to: their owners don't allow it."""
    v = part(cfg.get("graph") or "v24.0")
    if svc in ("facebook", "instagram"):
        j = ask("GET", f"{GRAPH}/{v}/me/accounts", params={"fields": "id,name,access_token,instagram_business_account{id,username}", "limit": 50, "access_token": tok["token"]}); out = []
        for p in j.get("data") or []:
            ig = p.get("instagram_business_account")
            if svc == "facebook": out.append({"id": p["id"], "name": p.get("name") or p["id"], "token": p.get("access_token"), "page": p["id"]})
            elif ig: out.append({"id": ig["id"], "name": "@" + (ig.get("username") or ig["id"]), "token": p.get("access_token"), "page": p["id"]})
        return out
    if svc == "threads":
        j = ask("GET", f"{THREADS}/v1.0/me", params={"fields": "id,username", "access_token": tok["token"]}); return [{"id": j["id"], "name": "@" + (j.get("username") or j["id"])}]
    j = ask("GET", f"{GOOGLE}/youtube/v3/channels", params={"part": "snippet", "mine": "true"}, headers={"Authorization": f"Bearer {tok['token']}"})
    return [{"id": c["id"], "name": c["snippet"]["title"]} for c in j.get("items") or []]

def telegram_channel(bot: str, channel: str, code: str) -> dict:
    """The person's own channel: our bot is an admin of it that may post, and the code stands in its description, which only its owner can write."""
    c = ask("GET", f"{TG}/bot{part(bot)}/getChat", params={"chat_id": channel})["result"]
    if c.get("type") != "channel": raise Refused("This is not a channel")
    if code not in (c.get("description") or ""): raise Refused("The code is not in the channel's description yet")
    me = ask("GET", f"{TG}/bot{part(bot)}/getMe")["result"]; m = ask("GET", f"{TG}/bot{part(bot)}/getChatMember", params={"chat_id": c["id"], "user_id": me["id"]})["result"]
    if m.get("status") != "administrator" or not m.get("can_post_messages"): raise Refused("Make our bot an admin of the channel that may post")
    return {"id": str(c["id"]), "name": c.get("title") or channel, "user": c.get("username")}


# ---------------------------------------------------------------- posting. Each gives {id, url}
def _ready(url: str, params: dict, field: str, tries: int, pause: float) -> None:
    for _ in range(tries):
        s = ask("GET", url, params=params).get(field)
        if s == "FINISHED": return
        if s in ("ERROR", "EXPIRED"): raise Refused("The other app could not read the video")
        time.sleep(pause)
    raise Refused("The other app is still working on the video", again=True)

def send(svc: str, cfg: dict, tok: dict, to: dict, text: str, link: str, pic: str | None, video: str | None, path: str | None = None, title: str = "", tries: int = 20, pause: float = 5.0) -> dict:
    """pic and video are addresses anybody can open: the outside apps fetch them there themselves."""
    v = part(cfg.get("graph") or "v24.0"); w = words(svc, text, link)
    if svc == "telegram":
        how, body = ("sendVideo", {"video": video, "caption": w}) if video else ("sendPhoto", {"photo": pic, "caption": w}) if pic else ("sendMessage", {"text": w})
        r = ask("POST", f"{TG}/bot{part(tok['token'])}/{how}", json={"chat_id": to["id"], **body})["result"]; return {"id": str(r["message_id"]), "url": f"https://t.me/{to['user']}/{r['message_id']}" if to.get("user") else None}
    if svc == "facebook":
        t = {"access_token": to["token"]}
        if video: r = ask("POST", f"{GRAPH}/{v}/{part(to['id'])}/videos", data={"file_url": video, "description": w, **t}); i = r["id"]
        elif pic: r = ask("POST", f"{GRAPH}/{v}/{part(to['id'])}/photos", data={"url": pic, "caption": w, **t}); i = r.get("post_id") or r["id"]
        else: i = ask("POST", f"{GRAPH}/{v}/{part(to['id'])}/feed", data={"message": text.strip() or link, "link": link, **t})["id"]
        return {"id": i, "url": f"https://www.facebook.com/{i}"}
    if svc == "instagram":
        if not (pic or video): raise Refused("Instagram takes only a photo or a video")
        t = {"access_token": to["token"]}; c = ask("POST", f"{GRAPH}/{v}/{part(to['id'])}/media", data={**({"media_type": "REELS", "video_url": video} if video else {"image_url": pic}), "caption": w, **t})["id"]
        _ready(f"{GRAPH}/{v}/{part(c)}", {"fields": "status_code", **t}, "status_code", tries, pause)
        i = ask("POST", f"{GRAPH}/{v}/{part(to['id'])}/media_publish", data={"creation_id": c, **t})["id"]; return {"id": i, "url": ask("GET", f"{GRAPH}/{v}/{part(i)}", params={"fields": "permalink", **t}).get("permalink")}
    if svc == "threads":
        t = {"access_token": tok["token"]}; kind = {"media_type": "VIDEO", "video_url": video} if video else {"media_type": "IMAGE", "image_url": pic} if pic else {"media_type": "TEXT"}
        c = ask("POST", f"{THREADS}/v1.0/{part(to['id'])}/threads", data={**kind, "text": w, **t})["id"]
        if video or pic: _ready(f"{THREADS}/v1.0/{part(c)}", {"fields": "status", **t}, "status", tries, pause)
        i = ask("POST", f"{THREADS}/v1.0/{part(to['id'])}/threads_publish", data={"creation_id": c, **t})["id"]; return {"id": i, "url": ask("GET", f"{THREADS}/v1.0/{part(i)}", params={"fields": "permalink", **t}).get("permalink")}
    if not path: raise Refused("YouTube takes only a video")
    h = {"Authorization": f"Bearer {tok['token']}"}; size = os.path.getsize(path)
    j = ask("POST", f"{GOOGLE}/upload/youtube/v3/videos", params={"uploadType": "resumable", "part": "snippet,status"}, headers={**h, "X-Upload-Content-Length": str(size), "X-Upload-Content-Type": "video/*"},
            json={"snippet": {"title": (title or "LoopVib").replace("<", "").replace(">", "")[:100], "description": w.replace("<", "").replace(">", "")}, "status": {"privacyStatus": "public", "selfDeclaredMadeForKids": False}})
    up = {k.lower(): x for k, x in j["_headers"].items()}.get("location") or ""
    if not up.startswith(GOOGLE + "/"): raise Refused("YouTube did not open the upload", again=True)
    with open(path, "rb") as f: i = ask("PUT", up, content=f, headers={**h, "Content-Length": str(size)}, timeout=httpx.Timeout(600.0))["id"]
    return {"id": i, "url": f"https://youtu.be/{i}"}


# ---------------------------------------------------------------- reading and answering
def _iso(s) -> int:
    from datetime import datetime
    try: return int(datetime.fromisoformat(str(s).replace("Z", "+00:00").replace("+0000", "+00:00")).timestamp() * 1000)
    except ValueError: return 0

def comments(svc: str, cfg: dict, tok: dict, to: dict, rid: str) -> list[dict]:
    """Under one post that LoopVib put there: [{id, by, text, at}]."""
    v = part(cfg.get("graph") or "v24.0")
    if svc == "facebook": d = ask("GET", f"{GRAPH}/{v}/{part(rid)}/comments", params={"fields": "id,from{name},message,created_time", "limit": 25, "order": "reverse_chronological", "access_token": to["token"]}); return [{"id": x["id"], "by": (x.get("from") or {}).get("name") or "Somebody", "text": x.get("message") or "", "at": _iso(x.get("created_time"))} for x in d.get("data") or []]
    if svc == "instagram": d = ask("GET", f"{GRAPH}/{v}/{part(rid)}/comments", params={"fields": "id,username,text,timestamp", "limit": 25, "access_token": to["token"]}); return [{"id": x["id"], "by": "@" + (x.get("username") or "somebody"), "text": x.get("text") or "", "at": _iso(x.get("timestamp"))} for x in d.get("data") or []]
    if svc == "threads": d = ask("GET", f"{THREADS}/v1.0/{part(rid)}/replies", params={"fields": "id,username,text,timestamp", "access_token": tok["token"]}); return [{"id": x["id"], "by": "@" + (x.get("username") or "somebody"), "text": x.get("text") or "", "at": _iso(x.get("timestamp"))} for x in d.get("data") or []]
    if svc == "youtube":
        d = ask("GET", f"{GOOGLE}/youtube/v3/commentThreads", params={"part": "snippet", "videoId": rid, "maxResults": 25, "order": "time", "textFormat": "plainText"}, headers={"Authorization": f"Bearer {tok['token']}"})
        return [{"id": x["id"], "by": s.get("authorDisplayName") or "Somebody", "text": s.get("textDisplay") or "", "at": _iso(s.get("publishedAt"))} for x in d.get("items") or [] for s in [x["snippet"]["topLevelComment"]["snippet"]]]
    return []

def messages(svc: str, cfg: dict, to: dict) -> list[dict]:
    """The newest message of each chat of the page or business account, only when the other person wrote it: [{id (whom to answer), by, text, at}]."""
    if svc not in ("facebook", "instagram"): return []
    v = part(cfg.get("graph") or "v24.0")
    d = ask("GET", f"{GRAPH}/{v}/{part(to['page'])}/conversations", params={"platform": "messenger" if svc == "facebook" else "instagram", "fields": "messages.limit(1){from,message,created_time}", "limit": 25, "access_token": to["token"]}); out = []
    for c in d.get("data") or []:
        for m in (c.get("messages") or {}).get("data") or []:
            f = m.get("from") or {}
            if f.get("id") and f["id"] not in (to["id"], to["page"]) and m.get("message"): out.append({"id": f["id"], "by": f.get("name") or "@" + str(f.get("username") or "somebody"), "text": m["message"], "at": _iso(m.get("created_time"))})
    return out

def reply(svc: str, cfg: dict, tok: dict, to: dict, kind: str, rid: str, text: str) -> None:
    v = part(cfg.get("graph") or "v24.0")
    if kind == "message":
        if svc not in ("facebook", "instagram"): raise Refused("This app gives no private messages to other apps")
        ask("POST", f"{GRAPH}/{v}/{part(to['page'])}/messages", params={"access_token": to["token"]}, json={"recipient": {"id": rid}, "messaging_type": "RESPONSE", "message": {"text": text[:1000]}}); return
    if svc == "facebook": ask("POST", f"{GRAPH}/{v}/{part(rid)}/comments", data={"message": text, "access_token": to["token"]})
    elif svc == "instagram": ask("POST", f"{GRAPH}/{v}/{part(rid)}/replies", data={"message": text, "access_token": to["token"]})
    elif svc == "threads":
        c = ask("POST", f"{THREADS}/v1.0/{part(to['id'])}/threads", data={"media_type": "TEXT", "text": text[:500], "reply_to_id": rid, "access_token": tok["token"]})["id"]; ask("POST", f"{THREADS}/v1.0/{part(to['id'])}/threads_publish", data={"creation_id": c, "access_token": tok["token"]})
    elif svc == "youtube": ask("POST", f"{GOOGLE}/youtube/v3/comments", params={"part": "snippet"}, headers={"Authorization": f"Bearer {tok['token']}"}, json={"snippet": {"parentId": rid, "textOriginal": text}})
    else: raise Refused("Answer this one in the app itself")

def stop(svc: str, cfg: dict, tok: dict) -> None:
    """Unlinked: the service is told too. Whatever it says, our copy goes."""
    try:
        if svc == "youtube": ask("POST", "https://oauth2.googleapis.com/revoke", data={"token": tok.get("refresh") or tok["token"]})
        elif svc in ("facebook", "instagram"): ask("DELETE", f"{GRAPH}/{part(cfg.get('graph') or 'v24.0')}/me/permissions", params={"access_token": tok["token"]})
    except Refused: pass
