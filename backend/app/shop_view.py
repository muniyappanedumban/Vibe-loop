"""A product as a buyer sees it: price, stock, and how it can come. Quick is said only when it is true: open now, in stock, near enough, and somebody can bring it."""
import re
from datetime import datetime
from sqlalchemy import func, select
from sqlalchemy.orm import Session
from . import models as M, models_shop as S, shop_admin as SA, shop_base as B, shop_stock as K
from .leaving import away_sql
from .shop_money import half_up

I, ST = S.ShopItem, S.ShopStore

def drivers(db: Session, s: S.ShopStore) -> bool:
    """Somebody who could bring it now (vibeloop6's shop_drivers; without it nobody)."""
    try: from .shop_drivers import free_drivers
    except ImportError: return False
    return bool(free_drivers(db, s.lat, s.lng, s.pin, "food" if s.kind == "food" else "stores", store_id=s.id))

def visible(u: M.User):
    """The conditions of every list a buyer reads. Join shop_stores and users to it."""
    return (I.state == "live", M.Product.active.is_(True), ST.state.in_(("open", "paused")), M.User.suspended.is_(False), M.User.settings["deletedAt"].as_string().is_(None), away_sql(ST.owner_id, u.id),
            ST.settings["hygiene"]["hidden"].as_string().is_distinct_from("true"), ST.settings["hygiene"]["blocked"].as_string().is_distinct_from("true"))   # vl7 shop_hygiene.hidden
def base(): return select(I, M.Product, ST).join(M.Product, M.Product.id == I.product_id).join(ST, ST.id == I.store_id).join(M.User, M.User.id == ST.owner_id)

WAY_GUARD: list = []      # f(db, store, way, at, ms) -> why this way can't be chosen at this address, or None
class Look:
    """One request of one buyer: switches, stores, stock and taxes are asked once."""
    def __init__(self, db: Session, u: M.User, at: dict | None = None, when: int | None = None):
        """when: the time the order is for (later), so the hours of that time count."""
        self.when = when; self.db, self.u, self.at, self.now = db, u, at or {}, M.now_ms(); self._on: dict = {}; self._ways: dict = {}; self.stock: dict = {}; self.kinds: dict = {}; self._var: dict = {}
        self._may: dict = {}; self._rules: dict = {}; self._asked: set = set(); self.wished: set = set(); self.told: set = set(); self._own: dict | None = None; self.more: dict = {}; self._tax: dict | None = None; self.own: set = set(); self.shut: dict = {}      # shut: the sale price waits behind a room (fair_queue)
    def on(self, part: str, s: S.ShopStore | None = None) -> bool:
        k = (part, s.id if s else None)
        if k not in self._on:
            from .feature_center import may
            if part not in self._may: self._may[part] = may(self.db, self.u, part)      # the person's part is the same for every store: asked once
            if s and not {"IN", s.state_code, s.district, f"store:{s.id}"} <= self._asked: self.places([s])
            self._on[k] = self._may[part] and self.master() and SA.open_at(self.db, part, s.state_code or None if s else None, s.district or None if s else None, s.id if s else None, self._rules if s else None)
        return self._on[k]
    def line(self, s: S.ShopStore) -> bool:
        """Does the waiting room of a sale hold for this person? Also when they put it away for themselves: then they see no line and pay the usual price (27 Dec: before, they got the sale price without a turn)."""
        if self.on("fairQueue", s): return True
        if "line" not in self._may:
            from .feature_center import _own_switches
            self._may["line"] = _own_switches(self.db, self.u)[0].get("fairQueue") is True
        return self._may["line"] and SA.open_at(self.db, "fairQueue", s.state_code or None, s.district or None, s.id, self._rules)
    def master(self) -> bool:
        from .feature_center import may
        if "shop" not in self._may: self._may["shop"] = may(self.db, self.u, "shop")
        return self._may["shop"]
    def places(self, stores) -> None:
        want = {"IN", *(x for s in stores for x in (s.state_code, s.district, f"store:{s.id}"))} - self._asked
        if want: self._rules |= SA._rules(self.db, [w for w in want if w]); self._asked |= want
        from .shop_days import load
        load(self.db, stores)
    def load(self, rows) -> "Look":
        ids = [p.id for _, p, _ in rows]
        if not ids: return self
        self.places([s for _, _, s in rows]); self.stock |= K.rows(self.db, [(i, "") for i in ids])
        from . import shop_more as MR
        self.own = MR.own(self.db)
        if any(self.on(k, s) for s in {s.id: s for _, _, s in rows}.values() for k in (*MR.PARTS, "shopDishTimes")): self.more |= MR.rows(self.db, ids)
        from . import shop_flash as F
        if not hasattr(self, "_flash"): self._flash = {}
        self._fstore = {**getattr(self, "_fstore", {}), **{p.id: s for _, p, s in rows}}
        flashing = any(self.on("shopFlash", s) for s in {s.id: s for _, _, s in rows}.values())
        got = F.rows(self.db, ids) if flashing else {}
        self._flash |= {i: F.shown(got.get(i), self.now) for i in ids}      # one read for the whole page, none when the switch is off
        if flashing and any(self.line(s) for s in {s.id: s for _, _, s in rows}.values()):
            from .fair_queue import closed
            no = closed(self.db, self.u.id, ids); self.shut |= {i: i in no for i in ids}
        self.bids(ids)
        for v in self.db.scalars(select(S.ShopVariant).where(S.ShopVariant.product_id.in_(ids), S.ShopVariant.active.is_(True)).order_by(S.ShopVariant.pos)): self._var.setdefault(v.product_id, []).append(v)
        if miss := {i.kind_id for i, _, _ in rows if i.kind_id} - set(self.kinds): self.kinds |= {k.id: k for k in self.db.scalars(select(S.ShopKind).where(S.ShopKind.id.in_(miss)))}
        if self.on("shopWishes"): self.wished |= set(self.db.scalars(select(S.ShopWish.product_id).where(S.ShopWish.user_id == self.u.id, S.ShopWish.product_id.in_(ids))))
        if self.on("shopBack"): self.told |= set(self.db.scalars(select(S.ShopTell.product_id).where(S.ShopTell.user_id == self.u.id, S.ShopTell.product_id.in_(ids))))
        return self
    def wait(self, i: I, s: S.ShopStore) -> str | None:
        from .shop_more import wait
        return wait(self, i, s) if self.more else None
    def sizes(self, pid: str) -> list[S.ShopVariant]: return self._var.get(pid, [])

    def bps(self, i: I) -> int: return i.gst_bps if i.gst_bps is not None else (k.gst_bps or 0) if (k := self.kinds.get(i.kind_id)) else 0
    def price(self, i: I, p: M.Product, v: S.ShopVariant | None = None, qty: int = 1) -> int | None:
        """One piece with GST inside. None: the store hasn't set it."""
        n = v.price if v and v.price is not None else p.price or None
        if n is None: return None
        if (won := self.bids([p.id]).get(p.id)): return won      # live bids (OFF): the price this person won it for, GST inside
        if (f := self.flash(i, p)) and f["price"] < n: return self.gross(i, f["price"])      # a flash sale beats every other price while it lasts
        if self.on("shopBulk"):
            for b in sorted(i.bulk or [], key=lambda b: b["from"]):
                if qty >= b["from"] and b["price"] < n: n = b["price"]
        return self.gross(i, n)
    def bids(self, ids) -> dict[str, int | None]:
        """Products kept for live bids (shopBids, OFF; shop_bids.held): the price this person won, or None: not for sale to them now. Nothing is read while the switch is off."""
        if not hasattr(self, "_bids"): self._bids: dict = {}; self._bid_asked: set = set()
        if not self.on("shopBids"): return {}
        if miss := set(ids) - self._bid_asked:
            from .shop_bids import held
            self._bid_asked |= miss; self._bids |= held(self.db, self.u.id, miss)
        return self._bids
    def flash(self, i: I, p: M.Product) -> dict | None:
        from . import shop_flash as F
        if not hasattr(self, "_flash"): self._flash: dict = {}
        if p.id not in self._flash:
            if not self.on("shopFlash"): return None      # switched off: not even read
            self._flash[p.id] = F.shown(F.rows(self.db, [p.id]).get(p.id), self.now)
        s = getattr(self, "_fstore", {}).get(p.id)
        if not self._flash[p.id] or not self.on("shopFlash", s := s or self.db.get(S.ShopStore, i.store_id)) or self._shut(p.id, s): return None
        return self._flash[p.id]
    def _shut(self, pid: str, s: S.ShopStore) -> bool:
        """The store let people stand in line for this sale, and it isn't this person's turn (fairQueue, OFF): the usual price."""
        if pid not in self.shut:
            from .fair_queue import closed
            self.shut[pid] = self.line(s) and bool(closed(self.db, self.u.id, [pid]))
        return self.shut[pid]
    def store_stars(self, s: S.ShopStore) -> dict | None:
        """vl6 19 Dec: the store's own stars for buyers, from the same counts as each product's (only shown with reviews on). One read per page."""
        if not self.on("shopReviews", s): return None
        if not hasattr(self, "_sstars"): self._sstars: dict = {}
        if s.id not in self._sstars:
            ids = [s.id] + [x for x in getattr(self, "_fstore", {}) and {v.id for v in self._fstore.values()} if x != s.id]
            got = {r[0]: (r[1], r[2]) for r in self.db.execute(select(I.store_id, func.sum(I.stars_sum), func.sum(I.stars_n)).where(I.store_id.in_(ids)).group_by(I.store_id))}
            for k in ids: self._sstars[k] = got.get(k)
        r = self._sstars.get(s.id); return {"stars": round(r[0] / r[1], 1), "count": int(r[1])} if r and r[1] else None
    def tax_parts(self, i: I) -> tuple[int | None, dict | None]:
        """(the rate of food whose GST LoopVib pays, the rule by price): what finance set for this product, else nothing (tax_rules.shop_rules)."""
        from . import tax_rules as T
        if self._tax is None: self._tax = T.shop_rules(self.db)
        if not self._tax: return None, None
        f = self._tax.get("food"); s = self.db.get(S.ShopStore, i.store_id) if f else None
        return (f["bps"] if s and s.kind in f["kinds"] and s.id not in self.own else None), T.step_of(self.db, self._tax, i.kind_id)
    def ride_bps(self) -> int | None: self._tax = self._tax if self._tax is not None else __import__("app.tax_rules", fromlist=["x"]).shop_rules(self.db); return self._tax.get("delivery")
    def gross(self, i: I, n: int | None) -> int | None:
        if n is None or i.gst_included: return n
        food, step = self.tax_parts(i); up = lambda bps: n + half_up(n * bps, 10_000)      # noqa: E731
        if food is not None: return up(food)
        return up(self.bps(i)) if not step else a if (a := up(step["bps"])) <= step["upTo"] else up(step["aboveBps"])
    def was(self, i: I, p: M.Product, v: S.ShopVariant | None, now: int | None) -> int | None:
        w = self.gross(i, v.was if v and v.was is not None else i.was); return w if w and now is not None and w > now else None

    def parts_of(self, i: I, qty: int = 1, variant: str = "") -> list[tuple[str, str, int]]:
        """What leaves the shelf: the product, or everything inside a combo."""
        return [(c["productId"], c.get("variantId") or "", c["qty"] * qty) for c in i.combo] if i.combo else [(i.product_id, variant or "", qty)]
    def free(self, r: S.ShopStock | None) -> int | None:
        """What this person can buy: the free pieces and those kept for them on their own pay page."""
        if r is None: return None
        if self._own is None: self._own = dict(self.db.execute(select(S.ShopHold.stock_id, func.sum(S.ShopHold.qty)).where(S.ShopHold.user_id == self.u.id, S.ShopHold.state == "held").group_by(S.ShopHold.stock_id)).all())
        return r.on_hand - r.held + self._own.get(r.id, 0)
    def left(self, i: I, variant: str = "", want: int = 1) -> int | None:
        """Pieces that can be bought now; None = not counted. A dish whose ingredients ran out is sold out (shop_pantry, OFF); how many could be made is said only to somebody who wants more than that."""
        if i.product_id in (kept := self.bids([i.product_id])) and kept[i.product_id] is None: return 0
        n = self._left(i, variant)
        if i.product_id in kept: n = 1 if n is None else min(n, 1)      # one piece was won
        from .shop_pantry import room
        return n if (can := room(self, i, self.parts_of(i, 1, variant))) is None or can >= max(1, want) else can if n is None else min(n, can)
    def _left(self, i: I, variant: str = "") -> int | None:
        ps = self.parts_of(i, 1, variant); miss = [(p, v) for p, v, _ in ps if (p, v) not in self.stock]
        if miss:
            got = K.rows(self.db, miss); self.stock |= {k: got.get(k) for k in {*miss, *got}}
        ns = [n // q for p, v, q in ps if (n := self.free(self.stock.get((p, v)))) is not None]
        sizes = self.sizes(i.product_id)
        if not variant and not i.combo and sizes:      # a product with sizes: all of them together
            got = [self.free(self.stock.get((i.product_id, v.id))) for v in sizes]
            return None if None in got else sum(got)
        return min(ns) if ns else None

    def store_ways(self, s: S.ShopStore) -> dict[str, str | None]:
        """service -> why it can't be chosen now, None = it can."""
        if s.id in self._ways: return self._ways[s.id]
        out = {}; o = B.open_now(s, self.when or self.now); hours = o["open"]; shut = None if hours else "The store is closed now" if o["opensAt"] is None else f"The store is closed. It opens {self.clock(o['opensAt'])}"
        from .shop_days import by_way
        from .shop_zones import why_not
        by = by_way(self.db, s)
        for w in s.services or []:
            if not self.on(B.PART_OF[w], s): continue      # an OFF part is not drawn
            why = shut      # a closed store can be seen, not ordered from
            if by: why = None if (y := B.open_now(s, self.when or self.now, w))["open"] else shut if shut and not hours else f"{B.NAMES[w]} is closed now" if y["opensAt"] is None else f"{B.NAMES[w]} opens {self.clock(y['opensAt'])}"      # special days and pickup hours count for each way (OFF)
            if w == "quick" and not why:
                why = why_not(self.db, s, self.at, self.when or self.now) or (None if s.self_delivery or drivers(self.db, s) else "Nobody is free to bring it now")
            for f in WAY_GUARD: why = why or f(self.db, s, w, self.at, self.when or self.now)      # vibeloop15 (city_zone): zones and closed days
            out[w] = why
        self._ways[s.id] = out; return out
    def clock(self, ms: int, short: bool = False) -> str:
        """"today at 9:00 am"; short: "9:00 am" for today, "Monday 9:00 am" for another day."""
        t, n = (datetime.fromtimestamp(x / 1000, B.IST) for x in (ms, self.now)); d = (t.date() - n.date()).days; at = f"{t.hour % 12 or 12}:{t:%M} {'am' if t.hour < 12 else 'pm'}"
        if short: return at if d == 0 else (f"{t:%A} " if d < 7 else f"{t.day} {t:%B} ") + at
        return ("today" if d == 0 else "tomorrow" if d == 1 else f"on {t:%A}" if d < 7 else f"on {t.day} {t:%B}") + " at " + at
    def ways(self, i: I | None, s: S.ShopStore) -> list[dict]:
        have = self.store_ways(s); allowed = i.services if i and i.services is not None else s.services or []
        busy = (s.settings or {}).get("busyMin"); note = {"quick": f"Today, very busy: about {busy} minutes more" if busy else "Today", "standard": self.days(s), "courier": self.days(s), "collect": s.address or None}
        return [{"id": w, "name": B.NAMES[w], "note": note[w], "fee": None, "open": have[w] is None, "why": have[w]} for w in B.PART_OF if w in have and w in allowed]
    def days(self, s: S.ShopStore) -> str | None:
        n = (s.settings or {}).get("days"); return None if not isinstance(n, int) else "Tomorrow" if n == 1 else f"In {n} days"
    def order_ways(self, i: I, s: S.ShopStore) -> list[str]:
        w = i.order_ways if i.order_ways is not None else s.order_ways or []
        return [x for x, part in (("loopvib", "shopOnLoopvib"), ("outside", "shopLinks"), ("store", "shopToStore")) if x in w and (x != "outside" or i.url or s.site_url or s.app_url) and self.on(part, s)]

    def card(self, i: I, p: M.Product, s: S.ShopStore) -> dict:
        ws = self.ways(i, s); ow = self.order_ways(i, s); left = self.left(i); price = self.price(i, p)
        quick = any(w["id"] == "quick" and w["open"] for w in ws) and left != 0 and "loopvib" in ow; way = "quick" if quick else "online" if ow == ["outside"] else "standard"
        return {"id": p.id, "name": p.title, "picture": (i.pictures or [p.preview_url or p.media_url])[0], "price": price, "flash": self.flash(i, p), "was": self.was(i, p, None, price), "store": {"id": s.id, "name": s.name, "checked": True, "ours": s.id in self.own, "stars": self.store_stars(s)}, "wait": self.wait(i, s), "storeOpen": (o := B.open_now(s, self.now))["open"], "opensAt": self.clock(o["opensAt"], True) if o["opensAt"] else None, "tell": p.id in self.told, "km": B.km(self.at.get("lat"), self.at.get("lng"), s.lat, s.lng),
                "way": way, "reach": "Today" if quick else self.days(s) if way == "standard" else None, "stock": left, "stars": round(i.stars_sum / i.stars_n, 1) if i.stars_n and self.on("shopReviews") else None, "reviews": i.stars_n if self.on("shopReviews") else 0,
                "url": i.source_host or None if way == "online" else None, "kind": i.kind_id, "wished": p.id in self.wished,
                **({k: (self.more.get(p.id) or {}).get(k) for k in ("section", "veg")} if self.more and self.on("shopMenu", s) else {"section": None, "veg": None}), **self.made(p.id, s)}
    def made(self, pid: str, s: S.ShopStore) -> dict:
        """hourMenu (OFF): the hours a dish is made in, so a clock can show it at its time. From what is loaded already."""
        h = (self.more.get(pid) or {}).get("hours")
        if not h or not self.on("shopMenu", s): return {}
        if "hourMenu" not in self._may:
            from .feature_center import may
            self._may["hourMenu"] = may(self.db, self.u, "hourMenu")
        return {"madeAt": {"from": h["from"], "to": h["to"]}} if self._may["hourMenu"] else {}
    def full(self, i: I, p: M.Product, s: S.ShopStore) -> dict:
        from .shop_more import seen
        c = {**self.card(i, p, s), **seen(self, i, s)}; combo = []
        if i.combo and self.on("shopCombos", s):
            names = dict(self.db.execute(select(M.Product.id, M.Product.title).where(M.Product.id.in_([x["productId"] for x in i.combo]))).all()); combo = [{"name": names.get(x["productId"], ""), "qty": x["qty"]} for x in i.combo]
        ret = {"allowed": not i.no_return, "days": i.return_days, "text": "No return for this product. Damaged, wrong, missing or spoilt: you can always report it." if i.no_return else f"Return within {i.return_days} days" if i.return_days else "Ask the store about returns"}
        det = [*({"name": n, "value": v} for n, v in (("Brand", i.brand), ("Size of the pack", i.unit), ("Weight", f"{i.grams} g" if i.grams else "")) if v), *(i.details or [])]
        return {**c, "pictures": [*(i.pictures or []), *(i.videos or [])] or ([c["picture"]] if c["picture"] else []), "about": p.desc, "gst": i.gst_included or bool(self.bps(i)),
                "variants": [{"id": v.id, "name": v.name, "price": (n := self.price(i, p, v)), "was": self.was(i, p, v, n), "stock": self.left(i, v.id)} for v in self.sizes(p.id)], "details": det, "ways": self.ways(i, s), "returns": ret,
                "asks": {"chat": True}, "cakeWishes": self.on("shopCake", s) and cake_like(self.db, i, p), "orderWays": self.order_ways(i, s), "combo": combo, "bulk": [{"from": b["from"], "price": self.gross(i, b["price"])} for b in i.bulk or []] if self.on("shopBulk", s) else []}

def cake_like(db: Session, i: S.ShopItem, p: M.Product) -> bool:
    """A cake: its kind (id or name, e.g. "Cakes", "Bakery") or its own name says so. Only such a product shows the cake wishes (shopCake) and takes them in the cart; a Masala dosa never."""
    k = db.get(S.ShopKind, i.kind_id) if i.kind_id else None; kind = f"{k.id} {k.name}".lower() if k else ""
    return "cake" in kind or "bakery" in kind or "patisserie" in kind or bool(re.search(r"\bcakes?\b|\bpastr(y|ies)\b|\bgateaux?\b", (p.title or "").lower()))

def one(db: Session, u: M.User, pid: str) -> tuple | None: return (r := db.execute(base().where(I.product_id == pid, *visible(u))).first()) and tuple(r)
def many(db: Session, u: M.User, ids: list[str]) -> list[tuple]:
    got = {r[0].product_id: tuple(r) for r in db.execute(base().where(I.product_id.in_(ids), *visible(u)))} if ids else {}; return [got[i] for i in ids if i in got]
