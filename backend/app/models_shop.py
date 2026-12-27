"""The shop's tables (owner yes 16 Dec 2026, page "The shop"; release 23, every switch OFF). One migration: c9e1a3b5d7f2. Names and shapes: .coord/SHOP_API.md.

A shop product IS a catalogue product: shop_items.product_id = store_products.id, the row the chat shop, post tags and reviews already use. Name, words, price and
"can be bought" stay there; here is only what the shop adds. Paise, whole numbers; None = not set, never 0. The buyer's address and codes are encrypted (crypto_store).
Orders, bills, wallet lines, fee rules and settlements are money records: added to or ended, never edited or deleted."""
from sqlalchemy import BigInteger, Boolean, CheckConstraint, Float, ForeignKey, Index, Integer, JSON, String, Text, UniqueConstraint, text
from sqlalchemy.orm import Mapped, mapped_column
from .db import Base
from .models import _trgm, nid, now_ms

STORE = ("draft", "waiting", "open", "refused", "paused", "blocked", "closed")
ITEM = ("draft", "waiting", "live", "hidden", "refused", "blocked")
PART = ("placed", "accepted", "packed", "picked_up", "delivered", "refused", "cancelled", "came_back")
OVER = ("delivered", "refused", "cancelled")
ORDER_WAYS, SERVICES = ("loopvib", "outside", "store"), ("quick", "standard", "courier", "collect")
PAY = ("none", "waiting", "paid", "failed", "back_part", "back_all")
ROLES = ("manager", "products", "orders", "accounts", "help", "stock")

def _id(p: str): return mapped_column(String(40), primary_key=True, default=lambda: nid(p))
def line_id(n: int) -> str:
    """An order line's id: sol_ + its place in the cart (two hex digits) + random. Every list sorts lines by id, so the buyer's and the store's page show them as they were put into the cart (fault 28 Dec; no position column, no migration)."""
    import uuid; return f"sol_{min(n, 255):02x}{uuid.uuid4().hex[:10]}"
def _user(**k): return mapped_column(ForeignKey("users.id"), index=True, **k)
def _store(**k): return mapped_column(ForeignKey("shop_stores.id"), index=True, **k)
def _at(**k): return mapped_column(BigInteger, default=now_ms, **k)
def _when(**k): return mapped_column(BigInteger, nullable=True, **k)
def _paise(): return mapped_column(BigInteger, nullable=True)
def _list(): return mapped_column(JSON, default=list)
def _dict(): return mapped_column(JSON, default=dict)
def _words(n: int): return mapped_column(String(n), default="")


# ---------------------------------------------------------------- stores
class ShopStore(Base):
    __tablename__ = "shop_stores"
    id: Mapped[str] = _id("sst"); owner_id: Mapped[str] = _user()
    advertiser_id: Mapped[str | None] = mapped_column(String(40), nullable=True, index=True)      # the checked business behind it
    parent_id: Mapped[str | None] = mapped_column(String(40), nullable=True, index=True); brand_id: Mapped[str | None] = mapped_column(String(40), nullable=True)
    name: Mapped[str] = mapped_column(String(80)); kind: Mapped[str] = _words(40); about: Mapped[str] = _words(600)
    logo: Mapped[str | None] = mapped_column(String(200), nullable=True); banner: Mapped[str | None] = mapped_column(String(200), nullable=True)
    state: Mapped[str] = mapped_column(String(10), default="draft", index=True); reason: Mapped[str] = _words(300)
    address: Mapped[str] = _words(300); pin: Mapped[str] = _words(6); town: Mapped[str] = _words(80); district: Mapped[str] = _words(90); state_code: Mapped[str] = _words(4)
    lat: Mapped[float | None] = mapped_column(Float, nullable=True); lng: Mapped[float | None] = mapped_column(Float, nullable=True)
    hours: Mapped[dict] = _dict(); paused_until: Mapped[int | None] = _when()
    services: Mapped[list] = _list(); order_ways: Mapped[list] = _list()
    site_url: Mapped[str | None] = mapped_column(String(300), nullable=True); app_url: Mapped[str | None] = mapped_column(String(300), nullable=True)
    quick_km: Mapped[int | None] = mapped_column(Integer, nullable=True); self_delivery: Mapped[bool] = mapped_column(Boolean, default=False)
    settings: Mapped[dict] = _dict(); version: Mapped[int] = mapped_column(Integer, default=1)
    sent_at: Mapped[int | None] = _when(); decided_at: Mapped[int | None] = _when(); at: Mapped[int] = _at()
    __table_args__ = (Index("ix_shop_stores_open_place", "lat", "lng", postgresql_where=text("state = 'open'")), Index("ix_shop_stores_where", "state_code", "district"))

class ShopStaff(Base):
    __tablename__ = "shop_staff"
    store_id: Mapped[str] = mapped_column(ForeignKey("shop_stores.id"), primary_key=True); user_id: Mapped[str] = mapped_column(ForeignKey("users.id"), primary_key=True, index=True)
    role: Mapped[str] = mapped_column(String(12)); at: Mapped[int] = _at()

class ShopKind(Base):
    """The tree of kinds. gst_bps: None until the admin fills it in. asks: what is asked about a product of this kind. needs: papers, "fssai" (needed) or {"paper", "how": needed | optional}.
    checked_by: raji, person or both; None = as the kind above. closed: the law asks for a licence, so nobody sells this before staff open the kind. brand_first: a person sees a paper of the brand before such a product is shown; None = as the kind above."""
    __tablename__ = "shop_kinds"
    id: Mapped[str] = mapped_column(String(60), primary_key=True); parent_id: Mapped[str | None] = mapped_column(String(60), nullable=True, index=True)
    name: Mapped[str] = mapped_column(String(60)); icon: Mapped[str] = _words(30); pos: Mapped[int] = mapped_column(Integer, default=0)
    gst_bps: Mapped[int | None] = mapped_column(Integer, nullable=True); asks: Mapped[list] = _list(); needs: Mapped[list] = _list(); checked_by: Mapped[str | None] = mapped_column(String(8), nullable=True); closed: Mapped[bool] = mapped_column(Boolean, default=False); brand_first: Mapped[bool | None] = mapped_column(Boolean, nullable=True); active: Mapped[bool] = mapped_column(Boolean, default=True)


# ---------------------------------------------------------------- products and stock
class ShopItem(Base):
    __tablename__ = "shop_items"
    product_id: Mapped[str] = mapped_column(ForeignKey("store_products.id"), primary_key=True); store_id: Mapped[str] = _store()
    kind_id: Mapped[str | None] = mapped_column(ForeignKey("shop_kinds.id"), nullable=True, index=True)
    state: Mapped[str] = mapped_column(String(10), default="waiting"); reason: Mapped[str] = _words(300)
    brand: Mapped[str] = _words(60); sku: Mapped[str] = _words(60); barcode: Mapped[str] = _words(20)
    was: Mapped[int | None] = _paise(); gst_bps: Mapped[int | None] = mapped_column(Integer, nullable=True); gst_included: Mapped[bool] = mapped_column(Boolean, default=True)
    hsn: Mapped[str] = _words(10); grams: Mapped[int | None] = mapped_column(Integer, nullable=True); unit: Mapped[str] = _words(30)
    pictures: Mapped[list] = _list(); videos: Mapped[list] = _list(); details: Mapped[list] = _list()
    services: Mapped[list | None] = mapped_column(JSON, nullable=True); order_ways: Mapped[list | None] = mapped_column(JSON, nullable=True)      # None: as the store
    url: Mapped[str | None] = mapped_column(String(600), nullable=True); source_host: Mapped[str] = _words(120); url_seen_at: Mapped[int | None] = _when()
    return_days: Mapped[int | None] = mapped_column(Integer, nullable=True); no_return: Mapped[bool] = mapped_column(Boolean, default=False); age18: Mapped[bool] = mapped_column(Boolean, default=False)
    combo: Mapped[list] = _list(); bulk: Mapped[list] = _list(); most_per_order: Mapped[int | None] = mapped_column(Integer, nullable=True); offered_later: Mapped[bool] = mapped_column(Boolean, default=False)
    find: Mapped[str] = mapped_column(Text, default="")      # small letters: name, brand, kind, code; what the search reads
    sold: Mapped[int] = mapped_column(Integer, default=0); stars_sum: Mapped[int] = mapped_column(Integer, default=0); stars_n: Mapped[int] = mapped_column(Integer, default=0)
    diet: Mapped[str | None] = mapped_column(String(8), nullable=True)      # 27 Dec: veg | egg | nonveg | vegan, as the store says; None: not said
    at: Mapped[int] = _at(); updated_at: Mapped[int] = _at()
    __table_args__ = (Index("ix_shop_items_live_kind", "kind_id", "at", postgresql_where=text("state = 'live'")), Index("ix_shop_items_store_state", "store_id", "state", "at"), Index("ix_shop_items_barcode", "barcode", postgresql_where=text("barcode <> ''")))

_trgm(ShopItem.__table__, "ix_shop_items_find_trgm", "find")      # the shop's search box; the same line is in the migration

class ShopVariant(Base):
    __tablename__ = "shop_variants"
    id: Mapped[str] = _id("svr"); product_id: Mapped[str] = mapped_column(ForeignKey("store_products.id"), index=True)
    name: Mapped[str] = mapped_column(String(60)); options: Mapped[dict] = _dict(); sku: Mapped[str] = _words(60); barcode: Mapped[str] = _words(20)
    price: Mapped[int | None] = _paise(); was: Mapped[int | None] = _paise(); picture: Mapped[str | None] = mapped_column(String(200), nullable=True)
    pos: Mapped[int] = mapped_column(Integer, default=0); active: Mapped[bool] = mapped_column(Boolean, default=True)

class ShopPrice(Base):
    """The price over time: one line at every change."""
    __tablename__ = "shop_prices"
    id: Mapped[str] = _id("spr"); product_id: Mapped[str] = mapped_column(ForeignKey("store_products.id")); variant_id: Mapped[str] = _words(40)
    price: Mapped[int] = mapped_column(BigInteger); at: Mapped[int] = _at()
    __table_args__ = (Index("ix_shop_prices_product", "product_id", "variant_id", "at"),)

class ShopStock(Base):
    """One row per store, product and size. No row: not counted. The database itself refuses to hold more than there is."""
    __tablename__ = "shop_stock"
    id: Mapped[str] = _id("ssk"); store_id: Mapped[str] = _store(); product_id: Mapped[str] = mapped_column(ForeignKey("store_products.id")); variant_id: Mapped[str] = _words(40)
    on_hand: Mapped[int] = mapped_column(Integer, default=0); held: Mapped[int] = mapped_column(Integer, default=0); damaged: Mapped[int] = mapped_column(Integer, default=0)
    low_at: Mapped[int | None] = mapped_column(Integer, nullable=True)
    __table_args__ = (UniqueConstraint("product_id", "variant_id", "store_id", name="uq_shop_stock_one"), CheckConstraint("held >= 0 AND on_hand >= held AND damaged >= 0", name="ck_shop_stock_enough"))

class ShopStockMove(Base):
    __tablename__ = "shop_stock_moves"
    id: Mapped[str] = _id("ssm"); stock_id: Mapped[str] = mapped_column(ForeignKey("shop_stock.id")); key: Mapped[str] = mapped_column(String(120), unique=True)
    kind: Mapped[str] = mapped_column(String(10)); qty: Mapped[int] = mapped_column(Integer); ref: Mapped[str] = _words(60); by_id: Mapped[str] = _words(40); note: Mapped[str] = _words(200); at: Mapped[int] = _at()
    __table_args__ = (Index("ix_shop_stock_moves_stock", "stock_id", "at"),)

class ShopHold(Base):
    __tablename__ = "shop_holds"
    id: Mapped[str] = _id("shd"); key: Mapped[str] = mapped_column(String(80)); stock_id: Mapped[str] = mapped_column(ForeignKey("shop_stock.id")); user_id: Mapped[str] = _user()
    qty: Mapped[int] = mapped_column(Integer); until: Mapped[int] = mapped_column(BigInteger); state: Mapped[str] = mapped_column(String(6), default="held")
    __table_args__ = (UniqueConstraint("key", "stock_id", name="uq_shop_holds_once"), Index("ix_shop_holds_until", "until", postgresql_where=text("state = 'held'")))


# ---------------------------------------------------------------- cart, address
class ShopCart(Base):
    __tablename__ = "shop_carts"
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id"), primary_key=True); address_id: Mapped[str | None] = mapped_column(String(40), nullable=True)
    ways: Mapped[dict] = _dict(); offer: Mapped[str | None] = mapped_column(String(40), nullable=True); use_points: Mapped[bool] = mapped_column(Boolean, default=False)
    call_on_arrival: Mapped[bool] = mapped_column(Boolean, default=False); at: Mapped[int] = _at()

class ShopCartLine(Base):
    __tablename__ = "shop_cart_lines"
    id: Mapped[str] = _id("scl"); user_id: Mapped[str] = mapped_column(ForeignKey("users.id")); product_id: Mapped[str] = mapped_column(ForeignKey("store_products.id")); variant_id: Mapped[str] = _words(40)
    qty: Mapped[int] = mapped_column(Integer); price_seen: Mapped[int | None] = _paise(); at: Mapped[int] = _at()
    __table_args__ = (UniqueConstraint("user_id", "product_id", "variant_id", name="uq_shop_cart_line"),)

class ShopAddress(Base):
    __tablename__ = "shop_addresses"
    id: Mapped[str] = _id("sad"); user_id: Mapped[str] = _user(); label: Mapped[str] = _words(30); body: Mapped[str] = mapped_column(Text)      # encrypted: name, phone, address
    pin: Mapped[str] = _words(6); town: Mapped[str] = _words(80); district: Mapped[str] = _words(90); state_code: Mapped[str] = _words(4)
    lat: Mapped[float | None] = mapped_column(Float, nullable=True); lng: Mapped[float | None] = mapped_column(Float, nullable=True); at: Mapped[int] = _at()


# ---------------------------------------------------------------- orders
class ShopOrder(Base):
    __tablename__ = "shop_orders"
    id: Mapped[str] = _id("sor"); number: Mapped[str] = mapped_column(String(20), unique=True); buyer_id: Mapped[str] = mapped_column(ForeignKey("users.id")); key: Mapped[str] = mapped_column(String(80))
    way: Mapped[str] = mapped_column(String(8), default="loopvib"); total: Mapped[int | None] = _paise(); costs: Mapped[list] = _list()
    pay_way: Mapped[str] = _words(12); pay_state: Mapped[str] = mapped_column(String(10), default="none"); pay_order_id: Mapped[str | None] = mapped_column(String(40), nullable=True, index=True)
    address: Mapped[str | None] = mapped_column(Text, nullable=True); place: Mapped[dict] = _dict(); call_on_arrival: Mapped[bool] = mapped_column(Boolean, default=False)
    later_at: Mapped[int | None] = _when(); repeat_id: Mapped[str | None] = mapped_column(String(40), nullable=True); url: Mapped[str | None] = mapped_column(String(600), nullable=True); at: Mapped[int] = _at()
    zone_id: Mapped[str | None] = mapped_column(String(60), nullable=True)      # 27 Dec: the drawn zone of the address when it was placed
    __table_args__ = (UniqueConstraint("buyer_id", "key", name="uq_shop_orders_once"), Index("ix_shop_orders_buyer", "buyer_id", "at"))

class ShopOrderPart(Base):
    __tablename__ = "shop_order_parts"
    id: Mapped[str] = _id("sop"); order_id: Mapped[str] = mapped_column(ForeignKey("shop_orders.id"), index=True); store_id: Mapped[str] = mapped_column(ForeignKey("shop_stores.id")); seller_id: Mapped[str] = _user()
    state: Mapped[str] = mapped_column(String(10), default="placed"); state_at: Mapped[int] = _at(); service: Mapped[str] = mapped_column(String(10)); reach: Mapped[str] = _words(60)
    total: Mapped[int | None] = _paise(); quote: Mapped[dict] = _dict(); steps: Mapped[list] = _list(); answer_by: Mapped[int | None] = _when(); report_days: Mapped[int | None] = mapped_column(Integer, nullable=True)      # as it was when the order was placed
    collect_code: Mapped[str | None] = mapped_column(Text, nullable=True); door_code: Mapped[str | None] = mapped_column(Text, nullable=True); code_tries: Mapped[int] = mapped_column(Integer, default=0)
    bill_no: Mapped[str | None] = mapped_column(String(40), nullable=True); at: Mapped[int] = _at()
    __table_args__ = (UniqueConstraint("order_id", "store_id", name="uq_shop_part_once"), Index("ix_shop_parts_store", "store_id", "state", "at"), Index("ix_shop_parts_answer", "answer_by", postgresql_where=text("state = 'placed'")))

class ShopOrderLine(Base):
    __tablename__ = "shop_order_lines"      # id from line_id(): sorting by id keeps the cart's order
    id: Mapped[str] = _id("sol"); part_id: Mapped[str] = mapped_column(ForeignKey("shop_order_parts.id"), index=True); product_id: Mapped[str] = mapped_column(String(40), index=True); variant_id: Mapped[str] = _words(40)
    name: Mapped[str] = mapped_column(String(120)); variant: Mapped[str] = _words(60); picture: Mapped[str | None] = mapped_column(String(200), nullable=True)
    qty: Mapped[int] = mapped_column(Integer); price: Mapped[int] = mapped_column(BigInteger); was: Mapped[int | None] = _paise(); gst_bps: Mapped[int | None] = mapped_column(Integer, nullable=True)
    no_return: Mapped[bool] = mapped_column(Boolean, default=False); combo: Mapped[list] = _list(); review_id: Mapped[str | None] = mapped_column(String(40), nullable=True)

class ShopProof(Base):
    __tablename__ = "shop_proofs"
    id: Mapped[str] = _id("spf"); part_id: Mapped[str] = mapped_column(ForeignKey("shop_order_parts.id"), index=True); by_id: Mapped[str | None] = _user(nullable=True); step: Mapped[str] = mapped_column(String(10))
    media_url: Mapped[str] = mapped_column(String(200)); at: Mapped[int] = _at(); gone_at: Mapped[int | None] = _when()

class ShopProblem(Base):
    __tablename__ = "shop_problems"
    __table_args__ = (Index("ix_shop_problems_state", "state"),)
    id: Mapped[str] = _id("spb"); part_id: Mapped[str] = mapped_column(ForeignKey("shop_order_parts.id"), index=True); line_id: Mapped[str | None] = mapped_column(String(40), nullable=True); buyer_id: Mapped[str] = _user()
    what: Mapped[str] = mapped_column(String(10)); text: Mapped[str] = _words(1000); media: Mapped[list] = _list(); want: Mapped[str] = mapped_column(String(6)); state: Mapped[str] = mapped_column(String(14), default="open")
    ticket_id: Mapped[str | None] = mapped_column(String(40), nullable=True); answer: Mapped[str] = _words(1000); at: Mapped[int] = _at()

class ShopRepeat(Base):
    __tablename__ = "shop_repeats"
    id: Mapped[str] = _id("srp"); user_id: Mapped[str] = _user(); lines: Mapped[list] = _list(); every: Mapped[str] = mapped_column(String(5)); days: Mapped[list] = _list(); minute: Mapped[int] = mapped_column(Integer, default=420)
    address_id: Mapped[str | None] = mapped_column(String(40), nullable=True); service: Mapped[str] = mapped_column(String(10), default="standard"); next_at: Mapped[int | None] = _when(); state: Mapped[str] = mapped_column(String(6), default="on"); at: Mapped[int] = _at()
    __table_args__ = (Index("ix_shop_repeats_next", "next_at", postgresql_where=text("state = 'on'")),)


# ---------------------------------------------------------------- money (rules: shop_money.py)
class ShopFeeRule(Base):
    """Ended (until_at), never edited: an old order keeps the rule it was made with."""
    __tablename__ = "shop_fee_rules"
    id: Mapped[str] = _id("sfr"); kind: Mapped[str] = mapped_column(String(16), index=True); rule: Mapped[dict] = _dict(); from_at: Mapped[int] = _at(); until_at: Mapped[int | None] = _when()
    by_id: Mapped[str] = mapped_column(String(40)); ended_by: Mapped[str | None] = mapped_column(String(40), nullable=True); at: Mapped[int] = _at()

class ShopPlan(Base):
    __tablename__ = "shop_plans"
    id: Mapped[str] = _id("spl"); side: Mapped[str] = mapped_column(String(8)); name: Mapped[str] = mapped_column(String(60)); days: Mapped[int] = mapped_column(Integer); price: Mapped[int | None] = _paise()
    trial_days: Mapped[int] = mapped_column(Integer, default=0); what: Mapped[dict] = _dict(); active: Mapped[bool] = mapped_column(Boolean, default=False); pos: Mapped[int] = mapped_column(Integer, default=0)

class ShopPlanUse(Base):
    __tablename__ = "shop_plan_uses"
    id: Mapped[str] = _id("spu"); owner_id: Mapped[str] = mapped_column(ForeignKey("users.id")); store_id: Mapped[str | None] = mapped_column(String(40), nullable=True, index=True); plan_id: Mapped[str] = mapped_column(ForeignKey("shop_plans.id"))
    state: Mapped[str] = mapped_column(String(8)); from_at: Mapped[int] = mapped_column(BigInteger); until_at: Mapped[int] = mapped_column(BigInteger, index=True); key: Mapped[str] = mapped_column(String(80)); pay_order_id: Mapped[str | None] = mapped_column(String(40), nullable=True); at: Mapped[int] = _at()
    __table_args__ = (UniqueConstraint("owner_id", "key", name="uq_shop_plan_use_once"),)

class ShopWalletLine(Base):
    __tablename__ = "shop_wallet_lines"
    id: Mapped[str] = _id("swl"); owner_id: Mapped[str] = mapped_column(ForeignKey("users.id")); side: Mapped[str] = mapped_column(String(8)); kind: Mapped[str] = mapped_column(String(16)); amount: Mapped[int] = mapped_column(BigInteger)
    key: Mapped[str] = mapped_column(String(120)); why: Mapped[str] = _words(300); by: Mapped[str] = _words(40); ref: Mapped[str | None] = mapped_column(String(60), nullable=True); at: Mapped[int] = _at()
    __table_args__ = (UniqueConstraint("owner_id", "key", name="uq_shop_wallet_once"), Index("ix_shop_wallet_owner", "owner_id", "at"))

class ShopCase(Base):
    """A warning or a penalty that is asked for: the person answers first, then a person of the staff decides."""
    __tablename__ = "shop_cases"
    id: Mapped[str] = _id("scs"); about: Mapped[str] = mapped_column(String(8)); about_id: Mapped[str] = mapped_column(String(40), index=True); person_id: Mapped[str] = _user(); reason: Mapped[str] = mapped_column(String(600))
    proof: Mapped[list] = _list(); penalty: Mapped[int | None] = _paise(); answer: Mapped[str] = _words(2000); answer_by: Mapped[int | None] = _when(); state: Mapped[str] = mapped_column(String(8), default="open", index=True)
    decided_by: Mapped[str | None] = mapped_column(String(40), nullable=True); decided_at: Mapped[int | None] = _when(); steps: Mapped[list] = _list(); at: Mapped[int] = _at()
    agent_id: Mapped[str | None] = mapped_column(String(40), nullable=True); notes: Mapped[list | None] = mapped_column(JSON, nullable=True)      # 27 Dec: who of the staff has it, and what only staff read

class ShopOffer(Base):
    __tablename__ = "shop_offers"
    id: Mapped[str] = _id("sof"); store_id: Mapped[str | None] = _store(nullable=True); code: Mapped[str | None] = mapped_column(String(24), nullable=True, unique=True); name: Mapped[str] = mapped_column(String(60)); text: Mapped[str] = _words(300)
    rule: Mapped[dict] = _dict(); from_at: Mapped[int] = _at(); until_at: Mapped[int | None] = _when(); most_uses: Mapped[int | None] = mapped_column(Integer, nullable=True); used: Mapped[int] = mapped_column(Integer, default=0)
    state: Mapped[str] = mapped_column(String(8), default="waiting"); at: Mapped[int] = _at()

class ShopPointLine(Base):
    __tablename__ = "shop_point_lines"
    id: Mapped[str] = _id("spt"); user_id: Mapped[str] = mapped_column(ForeignKey("users.id")); name: Mapped[str] = mapped_column(String(80)); points: Mapped[int] = mapped_column(Integer); key: Mapped[str] = mapped_column(String(120)); ends_at: Mapped[int | None] = _when(); at: Mapped[int] = _at()
    __table_args__ = (UniqueConstraint("user_id", "key", name="uq_shop_points_once"),)

class ShopSettlement(Base):
    __tablename__ = "shop_settlements"
    id: Mapped[str] = _id("sse"); part_id: Mapped[str] = mapped_column(ForeignKey("shop_order_parts.id"), unique=True); store_id: Mapped[str] = _store(); sums: Mapped[dict] = _dict(); amount: Mapped[int] = mapped_column(BigInteger)
    state: Mapped[str] = mapped_column(String(8), default="waiting", index=True); ref: Mapped[str] = _words(80); at: Mapped[int] = _at()

class ShopCashLine(Base):
    __tablename__ = "shop_cash_lines"
    id: Mapped[str] = _id("sca"); store_id: Mapped[str] = mapped_column(ForeignKey("shop_stores.id")); kind: Mapped[str] = mapped_column(String(10)); amount: Mapped[int] = mapped_column(BigInteger); key: Mapped[str] = mapped_column(String(80))
    note: Mapped[str] = _words(200); by_id: Mapped[str] = mapped_column(String(40)); at: Mapped[int] = _at()
    __table_args__ = (UniqueConstraint("store_id", "key", name="uq_shop_cash_once"), Index("ix_shop_cash_store", "store_id", "at"))


# ---------------------------------------------------------------- wishes, reviews, bookings, printing
class ShopWish(Base):
    __tablename__ = "shop_wishes"
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id"), primary_key=True); product_id: Mapped[str] = mapped_column(ForeignKey("store_products.id"), primary_key=True); at: Mapped[int] = _at()

class ShopReviewMore(Base):
    """What the shop adds to a row of reviews: which bought line proves it, its kind, photos and videos, the store's answer."""
    __tablename__ = "shop_review_more"
    review_id: Mapped[str] = mapped_column(ForeignKey("reviews.id", ondelete="CASCADE"), primary_key=True); line_id: Mapped[str | None] = mapped_column(String(40), nullable=True, unique=True); kind: Mapped[str] = mapped_column(String(5), default="short")
    media: Mapped[list] = _list(); gifted: Mapped[bool] = mapped_column(Boolean, default=False); answer: Mapped[dict | None] = mapped_column(JSON, nullable=True)

class ShopBooking(Base):
    __tablename__ = "shop_bookings"
    id: Mapped[str] = _id("sbk"); store_id: Mapped[str] = mapped_column(ForeignKey("shop_stores.id")); user_id: Mapped[str | None] = mapped_column(ForeignKey("users.id"), nullable=True)      # None: the customer left, the store keeps its day
    product_id: Mapped[str | None] = mapped_column(String(40), nullable=True); staff_id: Mapped[str | None] = mapped_column(String(40), nullable=True); what: Mapped[str] = _words(120)
    from_at: Mapped[int] = mapped_column(BigInteger); until_at: Mapped[int | None] = _when(); people: Mapped[int] = mapped_column(Integer, default=1); code: Mapped[str | None] = mapped_column(Text, nullable=True)
    state: Mapped[str] = mapped_column(String(10), default="asked"); state_at: Mapped[int] = _at(); why: Mapped[str | None] = mapped_column(String(300), nullable=True); note: Mapped[str] = _words(300); data: Mapped[dict] = _dict(); key: Mapped[str] = mapped_column(String(80)); at: Mapped[int] = _at()
    __table_args__ = (UniqueConstraint("user_id", "key", name="uq_shop_booking_once"), Index("ix_shop_bookings_when", "store_id", "from_at"), Index("ix_shop_bookings_clock", "state", "from_at"))

class ShopPrint(Base):
    """Something to print, copy or scan (vibeloop7). The files are deleted after collecting or a refusal; gone_at says when."""
    __tablename__ = "shop_prints"
    id: Mapped[str] = _id("sxp"); part_id: Mapped[str | None] = mapped_column(String(40), nullable=True, index=True); store_id: Mapped[str] = _store(); user_id: Mapped[str | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    key: Mapped[str] = mapped_column(String(80)); job: Mapped[str] = mapped_column(String(8)); files: Mapped[list] = _list(); lines: Mapped[list] = _list(); total: Mapped[int | None] = _paise()
    paper: Mapped[str] = _words(20); binding: Mapped[str | None] = mapped_column(String(20), nullable=True); cover: Mapped[bool] = mapped_column(Boolean, default=False); note: Mapped[str] = _words(300)
    code: Mapped[str | None] = mapped_column(Text, nullable=True); state: Mapped[str] = mapped_column(String(10), default="asked"); state_at: Mapped[int] = _at(); why: Mapped[str | None] = mapped_column(String(300), nullable=True)
    ticket_hash: Mapped[str | None] = mapped_column(String(80), nullable=True); ticket_until: Mapped[int | None] = _when(); opened: Mapped[int] = mapped_column(Integer, default=0); data: Mapped[dict] = _dict(); gone_at: Mapped[int | None] = _when(); at: Mapped[int] = _at()
    __table_args__ = (UniqueConstraint("user_id", "key", name="uq_shop_print_once"), Index("ix_shop_prints_kept_at", "at", postgresql_where=text("gone_at IS NULL")))

class ShopTell(Base):
    """"Tell me when it is back": one row per person and thing. It goes when the notification is sent, or after the admin's days. product_id '' = the store itself."""
    __tablename__ = "shop_tells"
    id: Mapped[str] = _id("stl"); user_id: Mapped[str] = mapped_column(ForeignKey("users.id")); store_id: Mapped[str] = _store(); product_id: Mapped[str] = _words(40); variant_id: Mapped[str] = _words(40); until: Mapped[int] = mapped_column(BigInteger, index=True); at: Mapped[int] = _at()
    __table_args__ = (UniqueConstraint("user_id", "store_id", "product_id", "variant_id", name="uq_shop_tell_once"),)

class ShopBanner(Base):
    """A booked place for a banner (vibeloop3). What is shown is a normal Promotion row; seen and tapped are promotion_events. A money record: kept, and emptied when the person leaves."""
    __tablename__ = "shop_banners"
    id: Mapped[str] = _id("sbn"); slot_id: Mapped[str] = mapped_column(String(40)); kind_id: Mapped[str | None] = mapped_column(String(40), nullable=True); words: Mapped[list] = _list(); area: Mapped[str] = mapped_column(String(90), default="IN")
    store_id: Mapped[str | None] = mapped_column(ForeignKey("shop_stores.id"), nullable=True); person_id: Mapped[str] = _user(); from_at: Mapped[int] = mapped_column(BigInteger); until_at: Mapped[int] = mapped_column(BigInteger); unit: Mapped[str] = mapped_column(String(6))
    creative: Mapped[dict] = _dict(); change: Mapped[dict | None] = mapped_column(JSON, nullable=True); quote: Mapped[dict] = _dict(); price: Mapped[int | None] = _paise(); in_plan: Mapped[bool] = mapped_column(Boolean, default=False)
    pay_state: Mapped[str] = mapped_column(String(10), default="none"); pay_order_id: Mapped[str | None] = mapped_column(String(40), nullable=True); paid_at: Mapped[int | None] = _when(); state: Mapped[str] = mapped_column(String(10), default="draft"); reason: Mapped[str] = _words(300)
    key: Mapped[str] = mapped_column(String(80)); promotion_id: Mapped[str | None] = mapped_column(String(40), nullable=True); decided_by: Mapped[str | None] = mapped_column(String(40), nullable=True); decided_at: Mapped[int | None] = _when(); at: Mapped[int] = _at()
    __table_args__ = (UniqueConstraint("person_id", "key", name="uq_shop_banner_once"), Index("ix_shop_banners_slot", "slot_id", "until_at", postgresql_where=text("state IN ('waiting', 'approved')")), Index("ix_shop_banners_store", "store_id", "at"))

class ShopOwnLink(Base):
    """One person and one of the owner's own apps (own_apps.py): wanted or hidden, "tell me when it comes here", joined or not. The token is sealed, has few rights and is the other app's to end."""
    __tablename__ = "shop_own_links"
    id: Mapped[str] = _id("sow"); user_id: Mapped[str] = mapped_column(ForeignKey("users.id")); app: Mapped[str] = mapped_column(String(40)); wanted: Mapped[bool] = mapped_column(Boolean, default=True); tell: Mapped[bool] = mapped_column(Boolean, default=False)
    state: Mapped[str] = mapped_column(String(8), default="no"); ask_enc: Mapped[str | None] = mapped_column(Text, nullable=True); ask_until: Mapped[int | None] = _when(); token_enc: Mapped[str | None] = mapped_column(Text, nullable=True)
    person_hash: Mapped[str | None] = mapped_column(String(64), nullable=True); roles: Mapped[list] = _list(); store_id: Mapped[str | None] = mapped_column(ForeignKey("shop_stores.id"), nullable=True); joined_at: Mapped[int | None] = _when(); at: Mapped[int] = _at()
    __table_args__ = (UniqueConstraint("user_id", "app", name="uq_shop_own_link_once"), UniqueConstraint("app", "person_hash", name="uq_shop_own_link_person"), Index("ix_shop_own_links_tell", "app", "id", postgresql_where=text("tell")))

class ShopOwnJob(Base):
    """An order for a store, or a ride or parcel for a driver, that another of our apps holds. That app decides who has it; `version` is its own count, an older message changes nothing. The words are sealed and emptied after the days of the admin."""
    __tablename__ = "shop_own_jobs"
    id: Mapped[str] = _id("soj"); link_id: Mapped[str] = mapped_column(ForeignKey("shop_own_links.id", ondelete="CASCADE")); user_id: Mapped[str] = mapped_column(ForeignKey("users.id")); store_id: Mapped[str | None] = mapped_column(String(40), nullable=True)
    app: Mapped[str] = mapped_column(String(40)); ref: Mapped[str] = mapped_column(String(80)); side: Mapped[str] = mapped_column(String(8)); kind: Mapped[str] = mapped_column(String(8)); state: Mapped[str] = mapped_column(String(10), default="new"); asking: Mapped[str] = _words(10)
    version: Mapped[int] = mapped_column(Integer, default=0); total: Mapped[int | None] = _paise(); body: Mapped[str | None] = mapped_column(Text, nullable=True); answer_by: Mapped[int | None] = _when(); at: Mapped[int] = _at(); updated_at: Mapped[int] = _at()
    __table_args__ = (UniqueConstraint("link_id", "side", "ref", name="uq_shop_own_job_once"), Index("ix_shop_own_jobs_store", "store_id", "state", "at"), Index("ix_shop_own_jobs_person", "user_id", "side", "state", "at"))

class ShopPriceWatch(Base):
    """Gap part 11 priceHistory (features.priceHistory, OFF): a person's price alert; the history itself is ShopPrice. Tell me once when this costs `below` or less. Goes when told."""
    __tablename__ = "shop_price_watch"
    id: Mapped[str] = _id("spw"); user_id: Mapped[str] = _user(); product_id: Mapped[str] = mapped_column(ForeignKey("store_products.id"), index=True)
    below: Mapped[int] = mapped_column(Integer); at: Mapped[int] = mapped_column(BigInteger, default=now_ms)
    __table_args__ = (UniqueConstraint("user_id", "product_id", name="uq_shop_price_watch"),)
