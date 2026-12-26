"""Handy answers that work by themselves inside the server (owner's yes, 26 Dec 2026; vibeloop4; every one OFF). The rest of them works on the phone (mobile/src/handy/live).
  GET /handy/chain/{post}        everybody who passed a post on before this person, first to last (make-credit-chain)
  GET /handy/with/{person}       what a friend said yes to, and when they wake up if they are asleep now (handy.SHARED)
Each part here asks handy.having() first: with the switches off nothing is read and nothing changes. The callers are one line each:
  feed()      routes_ranking.home      one subject never twice in a row, and no account fills a page: the ranking's own limits, made tighter
  voice()     routes_feed.list_comments   somebody who rarely writes gets one turn at the top
  via()       reposts.repost           a post passed on remembers the posts it went through
  attention() main.react_post          a stranger who reacts to many old posts: the author is asked quietly, the stranger is told nothing
  brake()     routes_chat.forward      a message that goes round quickly has to slow down
  first_payment()  chat_upi.request_now    was this person ever paid before, and how long a hurried payment waits
  evening(), hush(), evening_due()     push.py and its jobs: the buzz budget, one buzz for a burst, kinds that shall not ring
  slip(), glance(), seat(), bought()   routes_advertisers: a tap by mistake and a glance cost nothing, a seat for small shops, no ad for what was bought
KV: buzzwait/<person> {kinds: {kind: how many}, since, sent}: what waits for the evening list, and the day the last one went out. Numbers of kinds only: no name, no words."""
import re
from datetime import datetime, timedelta, timezone
from urllib.parse import parse_qs, urlparse
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session
from . import handy as H, models as M, near_base as N
from .db import get_db
from .kvutil import kv_lock
from .security import current_user

router = APIRouter(tags=["handy"])
WAIT, TEN_MIN, EVENING = "buzzwait", 600_000, range(19, 23)


# ---------------------------------------------------------------- Glow
def feed(db: Session, u: M.User, cfg: dict) -> dict:
    """The ranking's own limits, made tighter for this person. The order of the scores is not touched."""
    h = H.having(db, u, "feed-topic-mixer", "feed-fair-share-cap")
    if not h: return cfg
    cap = max(1, int(cfg["pageSize"]) * h.get("feed-fair-share-cap", 100) // 100)
    return {**cfg, "maxSameCategoryRun": 1 if "feed-topic-mixer" in h else cfg["maxSameCategoryRun"], "maxPerAuthorPerPage": min(cap, cfg["maxPerAuthorPerPage"]), **({"runOverPages": True} if "feed-topic-mixer" in h else {})}

def voice(db: Session, u: M.User, author: str, page: list, sort: str) -> tuple[list, str | None]:
    """(the page, the comment with its turn). Fresh, kind, more than a word, and from somebody with fewer than four comments in all. What the author pinned stays above it."""
    now = M.now_ms(); q = [c for c in page if not c.pinned and not c.held and not c.reply_to and c.by not in (u.id, author) and now - c.at < 2 * N.DAY and len((c.text or "").strip()) >= 12]
    if sort == "new" or len(page) < 3 or not q or not H.shown(db, u, "feed-quiet-voice-lift"): return page, None
    from .comment_mood import mood
    for c in sorted(q, key=lambda c: c.at)[:8]:
        if mood(c.text) != "bad" and len(db.scalars(select(M.Comment.id).where(M.Comment.by == c.by).limit(4)).all()) < 4:
            return [x for x in page if x.pinned] + [c] + [x for x in page if not x.pinned and x is not c], c.id
    return page, None

def via(db: Session, u: M.User, through: M.Post, root: M.Post) -> dict:
    """{"via": [posts]}: the posts it went through before this one, first to last. Posts, not people: when one is taken down or its writer leaves, the name goes with it."""
    if through.id == root.id or not H.shown(db, u, "make-credit-chain"): return {}
    old = (through.canvas or {}).get("via"); return {"via": list(dict.fromkeys([*(old if isinstance(old, list) else []), through.id]))[-10:]}

@router.get("/handy/chain/{pid}")
def chain(pid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """Names this viewer may see, the maker first."""
    from .leaving import blocked_between, gone_for
    from .routes_feed import can_see, viewable_post
    if not H.shown(db, u, "make-credit-chain"): raise HTTPException(404, "Not available")
    p = viewable_post(db, pid[:40], u); cv = p.canvas if isinstance(p.canvas, dict) else {}; ids = [str(cv.get("repostOf") or ""), *[str(x) for x in (cv.get("via") if isinstance(cv.get("via"), list) else [])[:10]]]
    out: list[str] = []
    for i in ids:
        q = db.get(M.Post, i) if i else None; a = db.get(M.User, q.author_id) if q else None
        if q is None or q.hidden or not can_see(db, q, u) or gone_for(u, a) or blocked_between(db, u.id, a.id) or a.id == p.author_id or a.name in out: continue
        out.append(a.name)
    return {"names": out}

def attention(db: Session, by: M.User, p: M.Post) -> bool:
    """The number of reactions and the age of the posts together, as in the answer people can try. Once a week for the same person; friends are never meant."""
    a = db.get(M.User, p.author_id) if p.author_id != by.id else None; n = H.having(db, a, "safe-too-much-attention").get("safe-too-much-attention")
    if not n: return False
    now = M.now_ms(); at = db.scalars(select(M.Post.at).join(M.PostReaction, M.PostReaction.post_id == M.Post.id).where(M.PostReaction.user_id == by.id, M.PostReaction.at > now - TEN_MIN, M.Post.author_id == a.id).limit(200)).all()
    if len(at) < n or len(at) * 2 + min(40, sum(now - t for t in at) / len(at) / N.DAY / 10) <= 60: return False
    if db.get(M.Friend, (a.id, by.id)) or db.get(M.Edge, (a.id, "restrict", by.id)): return False
    for w in db.scalars(select(M.Notice).where(M.Notice.user_id == a.id, M.Notice.kind == "attention", M.Notice.at > now - 7 * N.DAY).limit(50)):
        if (w.params or {}).get("id") == by.id: return False
    db.add(M.Notice(user_id=a.id, module="social", kind="attention", title="Somebody reacts to many of your old posts", body="Is that all right? You can limit this person quietly. They are not told.", route="CreatorProfile", params={"id": by.id, "from": by.id})); return True


# ---------------------------------------------------------------- Hush
def wakes(settings: dict | None, now: int) -> int | None:
    """When the quiet hours of somebody end that run now; None: they are awake, or have none."""
    from .push import in_quiet_hours
    t = datetime.fromtimestamp(now / 1000, timezone.utc)
    if not in_quiet_hours(settings or {}, t): return None
    t = t.replace(minute=t.minute // 15 * 15, second=0, microsecond=0)      # every time zone is a whole number of quarters
    for _ in range(96):
        t += timedelta(minutes=15)
        if not in_quiet_hours(settings or {}, t): return int(t.timestamp() * 1000)
    return None

@router.get("/handy/with/{user_id}")
def with_friend(user_id: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """Only friends, only what they said yes to, and only while I have the answer myself. Their quiet hours are not told, only when this night ends."""
    from .leaving import blocked_between, gone_for
    N.need(db, u, H.MAIN); f = db.get(M.User, user_id[:40])
    if f is None or f.id == u.id or gone_for(u, f) or blocked_between(db, u.id, f.id): raise HTTPException(404, "Not available")
    h = H.having(db, u, *H.SHARED) if db.get(M.Friend, (u.id, f.id)) else {}; theirs = H.having(db, f, *h) if h else {}; ok = [i for i in H.mine(db, f.id)["ok"] if i in theirs]      # a yes counts only while they have the answer themselves: hidden or switched off = nothing is told
    return {"ok": ok, "wakes": wakes(f.settings, M.now_ms()) if "chat-let-them-sleep" in ok else None}


def brake(db: Session, u: M.User, m: M.ChatMsg) -> bool:
    """A message that goes round quickly has to slow down: so many chats an hour for one person, and an eighth of that when it was passed on many times already. Counted from
    this person's own copies of the last hour. True = the brake is on, so the copy is counted too. The words are compared, never kept or read by anybody."""
    same = lambda r: {k: v for k, v in r.items() if k != "silent"} if isinstance(r, dict) else {}      # noqa: E731  a shared post, mood or profile stands here: without it two cards look like one message
    n = H.having(db, u, "group-rumour-brake").get("group-rumour-brake")
    if not n: return False
    now, most = M.now_ms(), max(1, n // 8) if ((m.meta or {}).get("fwd") or 0) >= 5 else n; att = (m.attachment or {}).get("url"); said = {m.text or "", f"Poll: {(m.poll or {}).get('q')}"}
    q = [x for x in db.scalars(select(M.ChatMsg).where(M.ChatMsg.sender == u.id, M.ChatMsg.meta.is_not(None), M.ChatMsg.at > now - N.HOUR).order_by(M.ChatMsg.at).limit(1000)) if (x.meta or {}).get("fwd") and x.text in said and (x.attachment or {}).get("url") == att and same(x.ref) == same(m.ref)]
    if len(q) >= most: wait = max(1, -(-(q[-most].at + N.HOUR - now) // 60_000)); raise HTTPException(429, f"This message goes round very quickly. Is it true? You can pass it on again in {wait} minute{'' if wait == 1 else 's'}.")
    return True


def first_payment(db: Session, u: M.User, v: dict) -> dict:
    """For the one who shall pay, with "Slow-down hold": did they themselves pay this person in this chat before, and how many minutes a hurried first payment waits.
    Only the payer's own steps count (they opened the payment, or said they paid), and only from before that same wait: "settled" is the word of the one who asks for the money."""
    if u.id != v["to"] or v["status"] != "open": return {}
    n = H.having(db, u, "safe-slow-down-hold").get("safe-slow-down-hold")
    if not n: return {}
    ids = [r["upiRequest"]["id"] for r in db.scalars(select(M.ChatMsg.ref).where(M.ChatMsg.conv_id == v["conv"], M.ChatMsg.sender == v["from"], M.ChatMsg.ref.is_not(None)).order_by(M.ChatMsg.at.desc()).limit(300)) if isinstance(r, dict) and isinstance(r.get("upiRequest"), dict)]
    own = [w for x in (db.scalars(select(M.KV).where(M.KV.ns == "upireq", M.KV.key.in_(ids))) if ids else ()) if (y := x.value or {}).get("to") == u.id and y.get("status") != "cancelled" and (y.get("at") or 0) < v["at"] and (w := y.get("opened") or y.get("markedPaid"))]
    return {"known": any(w <= M.now_ms() - n * 60_000 for w in own), "wait": n}

def opened(db: Session, u: M.User, rid: str) -> None:
    """The payer opened the payment of this request: kept with it, and only while "Slow-down hold" is on for them. It never says paid."""
    if not H.having(db, u, "safe-slow-down-hold"): return
    r = kv_lock(db, "upireq", rid)
    if r is not None and r.value and not r.value.get("opened"): r.value = {**r.value, "opened": M.now_ms()}
    db.commit()


# ---------------------------------------------------------------- notices
DIRECT = ("biz_order", "biz_reply", "onetap_request", "live")      # "social" by their switch, but somebody waits for them: an order, an answer, a live they asked for

def evening(db: Session, u: M.User, kind: str, module: str | None = None) -> bool:
    """The buzz budget: when today's buzzes are used up, likes and other news wait for one list in the evening. Messages, mentions in a chat, orders, calls, money and safety always come at once.
    True = it is written down and does not go out now (it stands in the list of notices as always)."""
    from .push import CATEGORY, UNLIMITED, WENT_OUT
    from .session_end import live
    if CATEGORY.get(kind) != "social" or kind in ("digest", "campaign", *DIRECT) or module == "chat": return False
    n = H.having(db, u, "set-buzz-budget").get("set-buzz-budget")
    if not n: return False
    now = M.now_ms(); day0 = (now + 19_800_000) // N.DAY * N.DAY - 19_800_000; phones = max(1, sum(t.provider == "expo" for t in live(db, u)))      # phones still signed in: an old one gives no more buzzes
    sent = db.scalar(select(func.count()).select_from(M.PushSend).where(M.PushSend.user_id == u.id, M.PushSend.at >= day0, M.PushSend.status.in_(WENT_OUT), or_(M.PushSend.kind.in_([k for k, c in CATEGORY.items() if c not in UNLIMITED]), M.PushSend.kind.startswith("c:")))) or 0
    if sent < n * phones: return False
    r = kv_lock(db, WAIT, u.id, {}); v = dict(r.value or {}); kinds = dict(v.get("kinds") or {}); kinds[kind] = kinds.get(kind, 0) + 1; r.value = {**v, "kinds": kinds, "since": v.get("since") or now}; db.commit(); return True

def list_words(kinds: dict) -> tuple[str, str]:
    from .push import LABELS
    q = sorted(((int(n), LABELS.get(k, "Other news")) for k, n in kinds.items() if isinstance(n, int) and n > 0), reverse=True); all_ = sum(n for n, _ in q)
    return f"{all_} {'thing' if all_ == 1 else 'things'} waited for you today", ", ".join(f"{w}: {n}" for n, w in q[:4]) + (f" and {sum(n for n, _ in q[4:])} more" if len(q) > 4 else "")

def evening_due(db: Session) -> int:
    """Between seven and eleven in the evening where the person lives (a list from an earlier day goes out at once then), and once a day: what comes after it waits for the next evening. The normal way of a notice, so a pause or quiet hours still stop it."""
    from . import push
    from .notif_rules import _pages
    now = M.now_ms(); n = 0
    for rows, who in _pages(db, WAIT):
        out = []
        for r in rows:
            u = who.get(r.key); v = r.value if isinstance(r.value, dict) else {}
            if u is None or u.suspended or (u.settings or {}).get("deletedAt") or not (v.get("kinds") or v.get("sent")): db.delete(r); continue
            q = (u.settings or {}).get("quietHours") or {}; off = q.get("tzOffsetMin", 330); off = off if isinstance(off, int) and abs(off) <= 840 else 330
            here = datetime.fromtimestamp(now / 1000, timezone.utc) + timedelta(minutes=off); day = here.date().isoformat()
            if not v.get("kinds"):
                if v["sent"] != day: db.delete(r)
                continue
            if here.hour not in EVENING or v.get("sent") == day: continue
            out.append((u.id, *list_words(v["kinds"]))); r.value = {"kinds": {}, "sent": day}
        db.commit()
        for uid, title, body in out: push.queue(uid, "digest", title, body, {"route": "Notifications", "kind": "evening"})
        n += len(out)
    return n

def hush(db: Session, u: M.User, kind: str, data: dict) -> bool:
    """This notice comes without a sound: a kind the person made quiet, or not the first message of a burst in the same chat. An urgent one always rings."""
    p = (data or {}).get("params"); p = p if isinstance(p, dict) else {}
    if p.get("urgent"): return False
    h = H.having(db, u, H.QUIETER, "chat-one-buzz")
    if H.QUIETER in h and kind in H.mine(db, u.id)["quiet"]: return True
    if "chat-one-buzz" not in h or kind not in ("message", "mention") or not p.get("id"): return False
    from .cache import cache
    k = f"handy:ring:{u.id}:{p['id']}"; was = cache.peek(k); cache.put(k, 1, h["chat-one-buzz"]); return bool(was)      # kept for these seconds only; each message starts them again


# ---------------------------------------------------------------- ads: rules of the place, the same for everybody
def ad_rule(db: Session, i: str) -> int | None:
    """The number of an ad rule while it is on for the whole place, else None."""
    if not H.everywhere(db, i): return None
    return H.number(H.of(H.rules(db), i), i) if i in H.NUM else 1

def slip(db: Session, kind: str, seen: int | None, stay: int | None, edge: bool) -> bool:
    """A tap by mistake: how long the ad was on the screen, how soon the person came back, and whether it was at the edge (the same sum as the answer people can try).
    The phone tells it, and only to say "do not charge this": lying can't cost a business anything."""
    if kind != "click" or seen is None or not ad_rule(db, "ads-slip-of-the-finger"): return False
    return (45 if seen < 500 else 20 if seen < 1000 else 0) + (0 if stay is None else 40 if stay < 2000 else 15 if stay < 5000 else 0) + (15 if edge else 0) >= 60

def glance(db: Session, kind: str, seen: int | None) -> bool:
    """Somebody only scrolled past. An older app does not say how long, and is counted as before."""
    return kind == "impression" and seen is not None and seen < (ad_rule(db, "ads-paid-by-attention") or 0) * 1000

SMALL_DAY, SMALL_ALL = 50_000, 1_000_000      # paise: at most 500 rupees a day and 10,000 in all

def seat(db: Session, seen_today: int, campaigns: list) -> list:
    """Every n-th ad place of a person belongs to a small shop, when one fits here. Among themselves the usual auction decides, so they pay their own small price.
    When none of them wins (shown often enough today, paced), the caller asks all campaigns as always. An ad that costs nothing is no small shop."""
    from . import ads_free as FREE
    small = [c for c in campaigns if not FREE.is_free(c) and (c.daily_cap or c.budget) <= SMALL_DAY and c.budget <= SMALL_ALL]
    if not small or len(small) == len(campaigns) or not (n := ad_rule(db, "ads-small-shop-seat")) or (seen_today + 1) % n: return campaigns
    from .ad_pools import is_house
    return [c for c in small if not is_house(db, c)] or campaigns

_PRODUCT = re.compile(r"/products?/([\w-]{3,40})")
def _named(url: str) -> set[str]:
    """The products an address leads to: /shop/products/ID, or ?s=ShopProduct&id=ID as the app writes it."""
    try: q = parse_qs(urlparse(url).query)
    except ValueError: q = {}
    return set(_PRODUCT.findall(url)) | (set(q.get("id") or []) if (q.get("s") or [""])[0] in ("ShopProduct", "ProductView") else set())


def bought(db: Session, u: M.User, now: int) -> set[str]:
    """What this person bought lately, from the shop and from creators. Empty while the rule is off."""
    if not (days := ad_rule(db, "ads-already-bought-it")): return set()
    from . import models_shop as S
    since = now - days * N.DAY
    shop = select(S.ShopOrderLine.product_id).join(S.ShopOrderPart, S.ShopOrderPart.id == S.ShopOrderLine.part_id).join(S.ShopOrder, S.ShopOrder.id == S.ShopOrderPart.order_id).where(S.ShopOrder.buyer_id == u.id, S.ShopOrder.at > since, S.ShopOrderPart.state.not_in(("refused", "cancelled", "came_back")))
    return set(db.scalars(shop.limit(500))) | set(db.scalars(select(M.Order.ref_id).where(M.Order.user_id == u.id, M.Order.kind == "product", M.Order.status == "paid", M.Order.at > since).limit(500)))

def has_it(db: Session, c, mine: set[str]) -> bool:
    """This ad is for something the person has already."""
    if not mine: return False
    p = db.get(M.Post, c.post_id) if c.post_id else None; ids = set((p.canvas or {}).get("products") or []) if p and isinstance(p.canvas, dict) else set()
    from .routes_ad_creatives import AdCreative as C
    ids |= _named(str((c.creative or {}).get("url") or "")); made = db.execute(select(C.url, C.lead_form).where(C.campaign_id == c.id, C.status == "approved")).all()
    for url, _ in made: ids |= _named(url or "")
    sets = [set(f["productIds"]) for _, f in made if isinstance(f, dict) and f.get("productIds")]      # an ad for one product, or a collection: only when they have everything in it
    return bool(ids & mine) or bool(sets) and all(x <= mine for x in sets)
